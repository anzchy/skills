#!/usr/bin/env python3
"""Build a jc-basic-report source HTML into one self-contained HTML file.

    python3 scripts/build.py report.src.html -o report.html
"""
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import re
import sys
from pathlib import Path
from urllib.parse import unquote

SKILL = Path(__file__).resolve().parent.parent
ASSETS = SKILL / "assets"
VENDOR = ASSETS / "vendor"
sys.path.insert(0, str(SKILL / "scripts"))
from chart import palette_css, palette_declarations, render_chart  # noqa: E402  (kami chart generator, MIT)
from settings import SettingsError, load_settings, settings_block  # noqa: E402
from verify_resources import check_evidence, has_resources_appendix  # noqa: E402  (offline only; no network in build)
from podcasts import render_podcasts  # noqa: E402
from track_check import check_track  # noqa: E402  (offline structure check of the track-positioning tables)

CHART_MARKER = re.compile(r"<!--CHART:([\w-]+)-->")
PLACEHOLDER = re.compile(r"\{\{[^{}]*\}\}")
# Real gaps only: the legend sample in the template uses class="gap legend" and is not counted.
GAP = re.compile(r'<span class="gap">\[DATA NEEDED(?::\s*([^\]]*))?\]</span>')


def embed_charts(html: str, charts_dir: Path) -> str:
    def repl(m: re.Match) -> str:
        spec = json.loads((charts_dir / f"{m.group(1)}.json").read_text(encoding="utf-8"))
        return render_chart(spec)
    return CHART_MARKER.sub(repl, html)


IMG_SRC = re.compile(r'(<img\b[^>]*?\ssrc=")([^"]+)(")', re.I)


def embed_images(html: str, base: Path) -> str:
    """Inline every local <img> as a data URI so the built report is one self-contained file."""
    def repl(m: re.Match) -> str:
        url = m.group(2)
        if re.match(r"(data|https?):", url, re.I):
            return m.group(0)
        path = base / unquote(url)
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        return f"{m.group(1)}data:{mime};base64,{data}{m.group(3)}"
    return IMG_SRC.sub(repl, html)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def styles() -> str:
    return ("<style>\n" + read(ASSETS / "report.css") + read(ASSETS / "ui.css") + read(ASSETS / "theme.css")
            + read(ASSETS / "paginator.css") + read(ASSETS / "chrome.css") + "</style>\n"
            "<style>/* @recogito/text-annotator 4.3.7 · BSD-3-Clause · (c) Pelagios Network */\n"
            + read(VENDOR / "recogito-text-annotator-4.3.7.css") + "</style>")


def theme_script() -> str:
    """Theme boot script: runs in <head> so the chosen Theme applies before the first paint."""
    js = read(ASSETS / "theme.js")
    assert "</script" not in js
    return f"<script>/* jc-basic-report theme */\n{js}</script>\n"


def theme_tokens(name: str) -> str:
    """The page tokens of one Theme as theme.css declares them for the screen. Beige is the
    base :root of report.css + theme.css, so it has no override block and returns ""."""
    css = re.sub(r"/\*.*?\*/", "", read(ASSETS / "theme.css"), flags=re.S)
    m = re.search(r'html\[data-theme="%s"\]\s*\{([^{}]*)\}' % re.escape(name), css)
    return " ".join(m.group(1).split()) if m else ""


def print_palette_css(settings: dict) -> str:
    """Print and PDF use the Print palette from Settings, whatever Theme is on screen: its page
    tokens and its chart palette, applied to :root under @media print (the screen Theme blocks
    are screen-only, so nothing else competes)."""
    name = settings["print"]["palette"]
    decls = " ".join(d for d in (theme_tokens(name), palette_declarations(settings["themes"][name]["chart"])) if d)
    return f"  /* Print palette: {name} */\n  @media print {{ :root {{ {decls} }} }}\n"


def chart_palettes(settings: dict) -> str:
    """Settings themes.*.chart as --chart-* CSS variables, plus the Print palette; after the
    theme styles so they win."""
    return ("<style>/* chart palettes and Print palette from Settings */\n" + palette_css(settings)
            + print_palette_css(settings) + "</style>\n")


def scripts() -> str:
    parts = [
        ("/* jc-basic-report Paginator (runs before tocbot / recogito) */", read(ASSETS / "paginator.js")),
        ("/* jc-basic-report Page chrome (after the Paginator) */", read(ASSETS / "chrome.js")),
        ("/*! tocbot 4.36.8 · MIT · (c) Tim Scanlin */", read(VENDOR / "tocbot-4.36.8.min.js")),
        ("/*! @recogito/text-annotator 4.3.7 · BSD-3-Clause · (c) Pelagios Network */\n"
         "if(!window.process){window.process={env:{NODE_ENV:\"production\"}};}",
         read(VENDOR / "recogito-text-annotator-4.3.7.umd.js")),
        ("/* jc-basic-report reading tools */", read(ASSETS / "ui.js")),
    ]
    for _, js in parts:
        assert "</script" not in js
    return "\n".join(f"<script>{head}\n{js}</script>" for head, js in parts)


def evidence_errors(base: Path, html: str) -> list[str]:
    """附录 C 与 evidence.json 必须同时存在且结构合格。

    没有附录 C 的旧报告一律放行：源文件旁恰好有别的工具留下的 evidence.json 也不受影响。
    识别附录 C 与校验用同一个 HTML 解析器，所以引号、属性顺序、空白怎么写都绕不过门禁。
    """
    if not has_resources_appendix(html):
        return []
    ev = base / "evidence.json"
    if not ev.exists():
        return ["报告含附录 C（<h2 id=\"sr\">），但源文件旁没有 evidence.json（用 scripts/verify_resources.py verify 生成）"]
    try:
        data = json.loads(ev.read_text(encoding="utf-8"))
    except ValueError as e:
        return [f"evidence.json 不是合法 JSON：{e}"]
    return check_evidence(data, html)


def build(src: Path, out: Path, draft: bool = False) -> int:
    html = src.read_text(encoding="utf-8")
    try:
        html = render_podcasts(src.parent, html)
    except (OSError, ValueError) as e:
        print(f"ERROR: 播客来源检查失败 {e}", file=sys.stderr)
        return 1
    unfilled = sorted(set(PLACEHOLDER.findall(html)))
    if unfilled and not draft:
        print(f"ERROR: {len(unfilled)} 个占位符未填写（用 --draft 可强制生成预览）：", file=sys.stderr)
        for p in unfilled:
            print("  " + p, file=sys.stderr)
        return 1
    try:
        settings = load_settings(src.parent)
    except SettingsError as e:
        print(f"ERROR: Settings 校验失败（{len(e.reasons)} 处）：", file=sys.stderr)
        for r in e.reasons:
            print("  " + r, file=sys.stderr)
        return 1
    if not draft:
        errs = evidence_errors(src.parent, html)
        if errs:
            print(f"ERROR: 附录 C 证据清单检查失败（{len(errs)} 处）：", file=sys.stderr)
            for e in errs:
                print("  " + e, file=sys.stderr)
            return 1
        # 赛道定位部分：只有带 data-kind 的结构化表格才检查，旧报告不受影响
        terrs = check_track(html)
        if terrs:
            print(f"ERROR: 赛道定位部分检查失败（{len(terrs)} 处）：", file=sys.stderr)
            for e in terrs:
                print("  " + e, file=sys.stderr)
            return 1
    html = embed_images(html, src.parent)
    html = html.replace("<!--JC:CSS-->", settings_block(settings) + theme_script() + styles()
                        + chart_palettes(settings))
    html = html.replace("<!--JC:SCRIPTS-->", scripts())
    html = embed_charts(html, src.parent / "charts")
    out.write_text(html, encoding="utf-8")
    gaps = [g.strip() or "（未写明）" for g in GAP.findall(html)]
    print(f"OK: wrote {out}")
    print(f"GAP {len(gaps)}")
    for g in gaps:
        print("  - " + g)
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("src", type=Path)
    ap.add_argument("-o", "--out", type=Path, required=True)
    ap.add_argument("--draft", action="store_true", help="允许未填写的占位符，跳过附录 C 与赛道结构检查；播客来源仍须通过检查，仅用于预览")
    args = ap.parse_args(argv)
    return build(args.src, args.out, draft=args.draft)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
