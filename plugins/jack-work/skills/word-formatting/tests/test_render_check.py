"""Seam: the rendered result. Rules are only trusted once a real renderer agrees, so render_check.py measures the
first-line indent in the PDF that LibreOffice produces. Skipped when LibreOffice or pymupdf is not installed."""
from __future__ import annotations

import json
import shutil

import pytest

from conftest import para, run_script, table

pytest.importorskip("pymupdf")
pytestmark = pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice (soffice) is not installed")

LONG = "按测算，2026年12月至2027年12月共13个月，经营现金流入预计10,573.5万元，经营现金流出预计11,542.3万元，累计净流出968.7万元，" * 2


def measure(path) -> dict:
    res = run_script("render_check.py", path, "--body-pt", "16", "--json")
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_the_480_twip_indent_measures_one_and_a_half_characters_in_the_render(tmp_docx):
    got = measure(tmp_docx(para(LONG) + para(LONG)))

    assert got["indent_histogram"] == {"1.5": 2}
    assert got["pages"] == 1 and got["orientation"] == ["portrait"]


def test_after_the_fix_the_same_document_measures_two_characters(tmp_docx, tmp_path):
    src = tmp_docx(para(LONG) + para(LONG))
    out = tmp_path / "fixed.docx"

    run_script("fix_docx.py", src, "-o", out)

    assert measure(out)["indent_histogram"] == {"2.0": 2}


def test_unsplit_cells_make_a_table_shorter_than_with_the_body_line_spacing_leaking_in(tmp_docx, tmp_path):
    rows = [["月份", "流入", "净额"]] + [[f"2026.{i:02d}", "10.0", "-1.0"] for i in range(1, 13)]
    src = tmp_docx(para("正文。") + table(rows))
    out = tmp_path / "fixed.docx"

    run_script("fix_docx.py", src, "-o", out)

    assert measure(out)["text_bottom_pt"] < measure(src)["text_bottom_pt"] - 100      # the table sits much higher
