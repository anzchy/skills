#!/usr/bin/env python3
"""Render a .docx with LibreOffice and measure what a reader would see.

    python render_check.py report.docx [--body-pt 16] [--json] [--keep DIR]

Reports: page count, each page's orientation, the real first-line indent of body paragraphs in characters
(indent / font size, for text of --body-pt), and where the text ends on the last page. Needs `soffice` and pymupdf.

LibreOffice is a check, not the target: Word and WPS can lay a page out differently. Use this to catch the
traps that are visible in any renderer (a 1.5-character "two character" indent, bloated table rows).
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
from pathlib import Path


def render_pdf(docx: Path, outdir: Path) -> Path:
    if shutil.which("soffice") is None:
        sys.exit("LibreOffice (soffice) is not installed; cannot render")
    env = dict(os.environ, FONTCONFIG_FILE=str(Path(__file__).resolve().parent / "fonts.conf"))   # CJK glyphs on macOS
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(outdir), str(docx)],
                   env=env, check=True, capture_output=True)
    pdf = outdir / (docx.stem + ".pdf")
    if not pdf.exists():
        sys.exit(f"LibreOffice produced no PDF for {docx}")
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
            "indent_histogram": dict(hist), "text_bottom_pt": round(bottom, 1)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("docx")
    ap.add_argument("--body-pt", type=float, default=16.0, help="font size of the body text to measure (default 16, 三号)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--keep", help="directory to keep the rendered PDF in (default: a temporary one)")
    args = ap.parse_args(argv)
    docx = Path(args.docx).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        outdir = Path(args.keep).resolve() if args.keep else Path(tmp)
        outdir.mkdir(parents=True, exist_ok=True)
        result = measure(render_pdf(docx, outdir), args.body_pt)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"pages: {result['pages']}  orientation: {', '.join(result['orientation'])}")
        print("first-line indent (characters -> paragraphs):", result["indent_histogram"] or "none measured")
        print(f"text ends at {result['text_bottom_pt']}pt on the last page")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
