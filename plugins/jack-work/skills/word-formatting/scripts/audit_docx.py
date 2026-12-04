#!/usr/bin/env python3
"""Read-only audit of a Chinese .docx against the typesetting rules in references/rules.md.

    python audit_docx.py report.docx            # human-readable
    python audit_docx.py report.docx --json     # machine-readable findings

Never modifies the file. Exit code is 0 when the audit ran, whatever it found.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wf_common import (UNIT_SPACE_RE, DocxError, Package, editable_text_nodes, q, snippet,  # noqa: E402
                       unit_space_count)

CHAR_TOLERANCE = 0.05


def finding(fid, severity, message, locations, fixable, **extra):
    return {"id": fid, "severity": severity, "message": message, "count": len(locations),
            "locations": locations[:12], "fixable": fixable, **extra}


def check_body_indent(pkg: Package) -> list[dict]:
    bad, measured = [], set()
    for p in pkg.body_paragraphs():
        chars = pkg.indent_in_chars(p)
        if chars is None or abs(chars - 2.0) <= CHAR_TOLERANCE:
            continue
        measured.add(round(chars, 2))
        bad.append({"para": pkg.index_of(p), "text": snippet(pkg.text(p)), "chars": round(chars, 2),
                    "size_pt": pkg.size_half_points(p) / 2})
    if not bad:
        return []
    return [finding("body-indent", "error",
                    "首行缩进不是 2 个字符。按每段实际字号，2 字 = 字号×2（16pt 三号 = 640 twips，14pt 四号 = 560 twips）；"
                    "firstLine=480 只是 12pt 字号下的 2 字，套在 16pt 上只有 1.5 字。",
                    bad, True, measured_chars=sorted(measured))]


def check_table_cell_spacing(pkg: Package) -> list[dict]:
    spacing, indent = [], []
    for p in pkg.paragraphs_with_role("cell"):
        loc = {"para": pkg.index_of(p), "text": snippet(pkg.text(p)), "size_pt": pkg.size_half_points(p) / 2}
        if pkg.leaks_body_spacing(p):
            spacing.append({**loc, "line_pt": pkg.spacing(p)["line"] / 20})
        if pkg.indent(p)["first_line"] or pkg.indent(p)["chars"]:
            indent.append(loc)
    out = []
    if spacing:
        out.append(finding("table-cell-spacing", "error",
                           "表格单元格沿用了正文的固定行距（如 28.6pt），而单元格字号只有 10.5pt 左右，行被撑得很高。"
                           "单元格段落应为单倍行距（line=240 auto）、段前段后 0，让行高随内容。", spacing, True))
    if indent:
        out.append(finding("table-cell-indent", "warn", "表格单元格里的段落带首行缩进，数字和短词会被推偏。", indent, True))
    return out


def check_figure_paragraph(pkg: Package) -> list[dict]:
    bad = [{"para": pkg.index_of(p), "spacing": pkg.spacing(p), "indent": pkg.indent(p)}
           for p in pkg.paragraphs_with_role("figure") if pkg.figure_needs_fix(p)]
    if not bad:
        return []
    return [finding("figure-paragraph", "error",
                    "图片所在段落有首行缩进或固定/过大的行距：固定行距会把图片裁成一条（clip），缩进会让图偏离居中。"
                    "图片段落应为单倍行距、无缩进、居中。", bad, True)]


def tloc(pkg: Package, tbl) -> dict:
    first = next(tbl.iter(q("p")), None)
    return {"table": pkg.tables().index(tbl) + 1, "first_cell": snippet(pkg.text(first)) if first is not None else ""}


def check_table_header_row(pkg: Package) -> list[dict]:
    bad = [{**tloc(pkg, t), "header_like": pkg.first_row_looks_like_header(t)}
           for t in pkg.tables() if len(pkg.rows(t)) >= 2 and not pkg.row_has(pkg.rows(t)[0], "tblHeader")]
    if not bad:
        return []
    return [finding("table-header-row", "warn",
                    "表头行没有设为「在各页顶端重复标题行」（w:tblHeader）：表格跨页后，下一页看不到表头。",
                    bad, any(b["header_like"] for b in bad))]


def check_table_row_split(pkg: Package) -> list[dict]:
    bad = [{**tloc(pkg, t), "rows": sum(1 for r in pkg.rows(t) if not pkg.row_has(r, "cantSplit"))}
           for t in pkg.tables() if any(not pkg.row_has(r, "cantSplit") for r in pkg.rows(t))]
    if not bad:
        return []
    total = sum(b["rows"] for b in bad)
    f = finding("table-row-split", "warn",
                "表格行允许在页间被拆开（缺 w:cantSplit），一行内容会被切成两页。短行应禁止拆分；超过一页高的长行除外。", bad, True)
    f["count"] = total
    return [f]


def check_table_font_size(pkg: Package) -> list[dict]:
    bad = []
    for p in pkg.paragraphs_with_role("cell"):
        if pkg.size_half_points(p) < 18:
            bad.append({"para": pkg.index_of(p), "text": snippet(pkg.text(p)), "size_pt": pkg.size_half_points(p) / 2})
    if not bad:
        return []
    return [finding("table-font-size", "error", "表格文字小于 9pt（小五号），打印后难以辨认；表格字号一般不低于 10.5pt（五号）。", bad, False)]


def check_table_width(pkg: Package) -> list[dict]:
    bad = []
    for t in pkg.tables():
        width, kind = pkg.table_width_twips(t)
        if kind != "dxa":
            continue
        text_w = pkg.section_of(t)["text_width"]
        if abs(width - text_w) / text_w > 0.03:
            bad.append({**tloc(pkg, t), "table_twips": width, "text_area_twips": text_w})
    if not bad:
        return []
    return [finding("table-width", "warn", "表格宽度与所在页面的版心宽度不一致：偏宽会出版心，偏窄则与正文不齐。", bad, False)]


def check_table_equal_columns(pkg: Package) -> list[dict]:
    bad = []
    for t in pkg.tables():
        grid = pkg.grid(t)
        if len(grid) < 2 or max(grid) - min(grid) > 0.02 * max(grid):
            continue
        longest = [0] * len(grid)
        for tr in pkg.rows(t):
            for j, tc in enumerate(tr.findall(q("tc"))):
                if j < len(grid):
                    longest[j] = max(longest[j], len("".join(x.text or "" for x in tc.iter(q("t")))))
        if min(longest) and max(longest) / min(longest) >= 3:
            bad.append({**tloc(pkg, t), "longest_text_per_column": longest})
    if not bad:
        return []
    return [finding("table-equal-columns", "info", "各列等宽但内容长短悬殊：宽列挤成多行、窄列留白。建议按内容分配列宽（总宽等于版心）。", bad, False)]


def check_table_wide(pkg: Package) -> list[dict]:
    bad = [{**tloc(pkg, t), "columns": len(pkg.grid(t))} for t in pkg.tables()
           if len(pkg.grid(t)) >= 10 and not pkg.section_of(t)["landscape"]]
    if not bad:
        return []
    return [finding("table-wide", "warn", "列数很多的表放在纵向页面上会把字挤得过小：建议把它单独放进横向分节（landscape），"
                    "并与其他表格保持同一套字体和边框样式。", bad, False)]


def check_caption_style(pkg: Package) -> list[dict]:
    sizes: dict[str, set] = {"表": set(), "图": set()}
    for p in pkg.paragraphs_with_role("caption"):
        sizes[pkg.caption_kind(p)].add(pkg.size_half_points(p) / 2)
    if not any(len(v) > 1 for v in sizes.values()):
        return []
    inconsistent = {k: sorted(v) for k, v in sizes.items() if len(v) > 1}
    return [finding("caption-style", "warn", "同一类题注（表题或图题）字号不统一：应统一为一个字号。",
                    [{"kind": k, "sizes_pt": v} for k, v in inconsistent.items()], False,
                    sizes_pt={k: sorted(v) for k, v in sizes.items() if v})]


def check_caption_keepnext(pkg: Package) -> list[dict]:
    bad = [{"para": pkg.index_of(p), "text": snippet(pkg.text(p)) or "(picture)"} for p in pkg.keepnext_targets()
           if not pkg.keeps_with_next(p)]
    if not bad:
        return []
    return [finding("caption-keepnext", "warn", "题注与它的表/图没有「与下段同页」：翻页时题注会被留在上一页，和表/图分开。", bad, True)]


def check_caption_position(pkg: Package) -> list[dict]:
    bad = []
    for cap, prev, nxt in pkg.caption_neighbours():
        kind = pkg.caption_kind(cap)
        if kind == "表" and pkg.is_table(prev) and not pkg.is_table(nxt):
            bad.append({"para": pkg.index_of(cap), "text": snippet(pkg.text(cap)), "issue": "表题在表下方"})
        if kind == "图" and pkg.is_figure(nxt):
            bad.append({"para": pkg.index_of(cap), "text": snippet(pkg.text(cap)), "issue": "图题在图上方"})
    if not bad:
        return []
    return [finding("caption-position", "info", "题注位置不是常见约定「表题在表上、图题在图下」（GB/T 7713.3）。"
                    "公文标准对此没有硬性规定，只要全文统一即可，所以仅提示。", bad, False)]


def check_blank_paragraphs(pkg: Package) -> list[dict]:
    runs, current = [], []
    for b in pkg.blocks():
        if pkg.is_spacer(b):
            current.append(b)
        else:
            if len(current) >= 2:
                runs.append(current)
            current = []
    if len(current) >= 2:
        runs.append(current)
    if not runs:
        return []
    locs = [{"para": pkg.index_of(p), "run_of": len(r)} for r in runs for p in r]
    return [finding("blank-paragraphs", "warn", "用连续空段落撑出间距：应改用段前/段后间距。空段落可能承载分节符或书签，所以只报告、不自动删除。",
                    locs, False)]


def check_body_no_indent(pkg: Package) -> list[dict]:
    body = pkg.body_paragraphs()
    missing = [p for p in body if pkg.indent_in_chars(p) is None]
    if not missing or (len(body) - len(missing)) / len(body) < 0.6:      # a block-paragraph document is a style choice
        return []
    return [finding("body-no-indent", "warn",
                    "多数正文段落有首行缩进，但这些段落没有：应与其余正文一致（空两个字）。用 --indent-missing 可一并补上。",
                    [{"para": pkg.index_of(p), "text": snippet(pkg.text(p))} for p in missing], True)]


MM = 56.6929   # twips per millimetre


def check_page_geometry(pkg: Package, profile: str = "gb9704") -> list[dict]:
    if profile != "gb9704":
        return []
    want = {"top": 37, "bottom": 35, "left": 28, "right": 26}
    bad = []
    for i, sect in enumerate(pkg.document.iter(q("sectPr")), 1):
        size, mar = sect.find(q("pgSz")), sect.find(q("pgMar"))
        if size is None or mar is None:
            continue
        w, h = int(size.get(q("w"))), int(size.get(q("h")))
        a4 = sorted((w, h)) == [11906, 16838] or all(abs(a - b) <= 40 for a, b in zip(sorted((w, h)), (11906, 16838)))
        landscape = w > h
        got = {k: round(int(mar.get(q(k), 0)) / MM, 1) for k in want}
        margins_ok = landscape or all(abs(got[k] - want[k]) <= 1.5 for k in want)
        if not a4 or not margins_ok:
            bad.append({"section": i, "size_twips": [w, h], "margins_mm": got})
    if not bad:
        return []
    return [finding("page-geometry", "info",
                    "页面不是 A4，或页边距不符合 GB/T 9704-2012 的上 37 / 下 35 / 左 28 / 右 26 mm（横向分节只核对纸张）。"
                    "不是公文时可用 --profile generic 跳过这一项。", bad, False)]


# ----------------------------------------------------------------------------- text typography
CJK_DIGIT_RE = re.compile(r"(?<=[一-鿿]) +(?=\d)|(?<=\d) +(?=[一-鿿])")
GROUPED_RE = re.compile(r"(?<![\d,.])\d{1,3}(?:,\d{3})+(?:\.\d+)?")
PLAIN_RE = re.compile(r"(?<![\d,.])(\d{4,})(?![\d,])(?:\.\d+)?")
RANGE_HYPHEN_RE = re.compile(r"[年月日] *[-–−－] *\d")
ASCII_PUNCT_RE = re.compile(r"(?<=[一-鿿])[,;:()!?]|[,;:()!?](?=[一-鿿])")


def prose_paragraphs(pkg: Package, skip=("toc",)):
    return [p for p in pkg.paragraphs() if pkg.role(p) not in skip and pkg.text(p).strip()]


def text_finding(pkg, fid, severity, message, regex, fixable, *, skip_roles=("toc",), exclude=None):
    locs = []
    for p in prose_paragraphs(pkg, skip_roles):
        text = pkg.text(p)
        spans = [m.span() for m in exclude.finditer(text)] if exclude is not None else []
        for m in regex.finditer(text):
            if any(s <= m.start() < e or s < m.end() <= e for s, e in spans):
                continue
            lo = max(0, m.start() - 6)
            locs.append({"para": pkg.index_of(p), "text": text[lo:m.end() + 6]})
    return [finding(fid, severity, message, locs, fixable)] if locs else []


def check_text_unit_spaces(pkg):
    """Counts exactly what --text can see: text a person wrote (not fields, content controls, tracked changes or the
    table of contents). A tab or a protected piece between two runs separates them, so it never forms a phrase."""
    editable = {t for _, t in editable_text_nodes(pkg)}
    locs, total = [], 0
    for p in pkg.paragraphs():
        if pkg.role(p) == "toc":
            continue
        pieces = []
        for el in p.iter():
            if el.tag == q("t"):
                pieces.append((el.text or "") if el in editable else "\x00")
            elif el.tag in (q("tab"), q("br"), q("cr")) and el.getparent() is not None and el.getparent().tag == q("r"):
                pieces.append("\t")
        text = "".join(pieces)
        n = unit_space_count(text)
        if n:
            total += n
            locs.append({"para": pkg.index_of(p), "spaces": n, "text": snippet(text.replace("\x00", ""), 40)})
    if not locs:
        return []
    in_run = sum(unit_space_count(t.text) for t in editable)
    f = finding("text-unit-spaces", "warn",
                "日期、数量短语里的数字与单位之间有多余空格（如“2031年 3 月”“2800 万元”）：公文按紧凑写法去掉。"
                "用 --text 可自动去掉同一文本片段内的空格；跨 run 的需手工改。", locs, in_run > 0)
    f.update(count=total, fixable_in_run=in_run, needs_manual=max(total - in_run, 0))
    return [f]


def check_text_cjk_digit_spaces(pkg):
    return text_finding(pkg, "text-cjk-digit-spaces", "info",
                        "汉字与数字之间有空格：中文排版一般不留。但可能是编号或刻意写法，所以只提示不自动改。",
                        CJK_DIGIT_RE, False, skip_roles=("toc", "caption"), exclude=UNIT_SPACE_RE)


def check_text_thousands(pkg):
    text = "\n".join(pkg.text(p) for p in prose_paragraphs(pkg))
    plain = [m.group(1) for m in PLAIN_RE.finditer(text) if not (len(m.group(1)) == 4 and m.group(1)[:2] in ("19", "20"))]
    if not GROUPED_RE.search(text) or not plain:
        return []
    return [finding("text-thousands", "info",
                    "全文数字的千分位写法不一致：有带千分位逗号的，也有没带的（GB/T 15835 允许两种，但同一文档应统一）。",
                    [{"example": n} for n in plain[:8]], False)]


def check_text_range_hyphen(pkg):
    return text_finding(pkg, "text-range-hyphen", "warn",
                        "用短横线表示起止范围（如“2031年3月-2032年3月”）：改用“至”或“—”“～”。需按文体选择，所以不自动改。",
                        RANGE_HYPHEN_RE, False)


def check_text_ascii_punct(pkg):
    return text_finding(pkg, "text-ascii-punct", "warn",
                        "汉字旁出现半角标点（, ; : ( ) 等）：中文行文应使用全角标点。英文、网址、公式内的半角标点不要改。",
                        ASCII_PUNCT_RE, False)


CHECKS = [check_body_indent, check_body_no_indent, check_table_cell_spacing, check_figure_paragraph,
          check_table_header_row, check_table_row_split, check_table_font_size, check_table_width,
          check_table_equal_columns, check_table_wide, check_caption_style, check_caption_keepnext,
          check_caption_position, check_blank_paragraphs, check_text_unit_spaces, check_text_cjk_digit_spaces,
          check_text_thousands, check_text_range_hyphen, check_text_ascii_punct]


def run_audit(path, profile: str = "gb9704") -> dict:
    pkg = Package.open(path)
    findings = [f for check in CHECKS for f in check(pkg)] + check_page_geometry(pkg, profile)
    return {"file": str(path), "profile": profile, "findings": findings}


def render(report: dict) -> str:
    if not report["findings"]:
        return "No findings."
    lines = []
    for f in report["findings"]:
        lines.append(f"[{f['severity']}] {f['id']} ×{f['count']}{' (fixable)' if f['fixable'] else ''}: {f['message']}")
        for loc in f["locations"][:5]:
            lines.append("    - " + ", ".join(f"{k}={v}" for k, v in loc.items()))
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("docx")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--profile", choices=["gb9704", "generic"], default="gb9704",
                    help="gb9704 (default) also checks A4 and the 37/35/28/26 mm 公文 margins; generic skips the page check")
    args = ap.parse_args(argv)
    try:
        report = run_audit(args.docx, args.profile)
    except DocxError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else render(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
