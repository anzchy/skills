#!/usr/bin/env python3
"""Render a .docx with LibreOffice and measure what a reader would see.

    python render_check.py report.docx [--body-pt 16] [--json] [--keep DIR]

Reports: page count, each page's orientation, the real first-line indent of body paragraphs in characters
(indent / font size, for text of --body-pt), how many paragraph first lines that measurement could see, and where the
text ends on the last page. Needs `soffice` and pymupdf. Exit code 2 for any input or renderer problem.

The render always happens in a fresh temporary directory with its own LibreOffice profile, so an old PDF or a
running LibreOffice can never be mistaken for the result. With --keep the PDF is copied into DIR afterwards.

LibreOffice is a check, not the target: Word and WPS can lay a page out differently. Use this to catch the
traps that are visible in any renderer (a 1.5-character "two character" indent, bloated table rows).
The indent measurement uses the leftmost body-size line on each page as the margin, so it cannot see a page where
every paragraph is a single indented line: `first_lines_measured` tells you how much it did see.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

RENDER_TIMEOUT_S = 180


def fail(message: str):
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(2)


def require_docx(docx: Path) -> None:
    if not docx.is_file():
        fail(f"no such file: {docx}")
    try:
        with zipfile.ZipFile(docx) as z:
            if "word/document.xml" not in z.namelist():
                fail(f"{docx} is a zip but not a Word document (no word/document.xml)")
    except zipfile.BadZipFile:
        fail(f"{docx} is not a valid .docx (zip) file")


def render_pdf(docx: Path, work: Path) -> Path:
    if shutil.which("soffice") is None:
        fail("LibreOffice (soffice) is not installed or not on PATH; cannot render")
    env = dict(os.environ)
    fonts = Path(__file__).resolve().parent / "fonts.conf"
    if sys.platform == "darwin":                                   # macOS headless LibreOffice drops CJK glyphs without it
        env["FONTCONFIG_FILE"] = str(fonts)
    cmd = ["soffice", f"-env:UserInstallation=file://{work}/profile", "--headless", "--convert-to", "pdf",
           "--outdir", str(work), str(docx)]
    try:
        subprocess.run(cmd, env=env, check=True, capture_output=True, timeout=RENDER_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        fail(f"LibreOffice did not finish within {RENDER_TIMEOUT_S}s")
    except subprocess.CalledProcessError as exc:
        fail("LibreOffice failed: " + (exc.stderr or b"").decode("utf-8", "replace").strip()[:200])
    pdf = work / (docx.stem + ".pdf")
    if not pdf.exists():
        fail(f"LibreOffice produced no PDF for {docx}")
    return pdf


def measure(pdf: Path, body_pt: float) -> dict:
    import pymupdf
    doc = pymupdf.open(pdf)
    hist: collections.Counter = collections.Counter()
    bottom = 0.0
    for pno, page in enumerate(doc):
        lines = []
        for block in page.get_text("dict")["blocks"]:
            if block["type"] != 0:
                continue
            for line in block["lines"]:
                span = line["spans"][0]
                if pno == len(doc) - 1:
                    bottom = max(bottom, line["bbox"][3])
                if abs(span["size"] - body_pt) < 0.6 and len(span["text"].strip()) > 3:
                    lines.append((line["bbox"][0], span["size"]))
        if not lines:
            continue
        left = min(x for x, _ in lines)
        for x, size in lines:
            if left + 3 < x < left + 60:                                # the first line of a paragraph
                hist[f"{(x - left) / size:.1f}"] += 1
    return {"pages": len(doc),
            "orientation": ["landscape" if p.rect.width > p.rect.height else "portrait" for p in doc],
            "indent_histogram": dict(hist), "first_lines_measured": sum(hist.values()),
            "text_bottom_pt": round(bottom, 1)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("docx")
    ap.add_argument("--body-pt", type=float, default=16.0, help="font size of the body text to measure (default 16, 三号)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--keep", help="directory to copy the rendered PDF into (it is rendered elsewhere first)")
    args = ap.parse_args(argv)
    docx = Path(args.docx).resolve()
    require_docx(docx)
    with tempfile.TemporaryDirectory() as tmp:
        pdf = render_pdf(docx, Path(tmp))
        result = measure(pdf, args.body_pt)
        if args.keep:
            keep = Path(args.keep).resolve()
            keep.mkdir(parents=True, exist_ok=True)
            shutil.copy(pdf, keep / pdf.name)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"pages: {result['pages']}  orientation: {', '.join(result['orientation'])}")
        print("first-line indent (characters -> paragraphs):", result["indent_histogram"] or "none measured",
              f"({result['first_lines_measured']} paragraph first lines seen)")
        print(f"text ends at {result['text_bottom_pt']}pt on the last page")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
