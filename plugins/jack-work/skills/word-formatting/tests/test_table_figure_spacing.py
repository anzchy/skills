"""Seam: paragraph spacing inside table cells and around pictures.

The traps: the body's fixed 28.6pt line spacing leaks into 10.5pt table text (bloated rows), and a chart's
paragraph inherits a first-line indent and triple spacing (chart shifted right and padded).
"""
from __future__ import annotations

from conftest import audit, figure, finding, para, part, run_script, table

ROWS = [["月份", "经营流入", "当月净额"], ["2026.12", "0.0", "-62.7"], ["合计", "10,573.5", "-968.7"]]


def test_body_line_spacing_leaking_into_table_cells_is_reported(tmp_docx):
    report = audit(tmp_docx(para("正文。") + table(ROWS, line=572, rule="exact")))

    f = finding(report, "table-cell-spacing")

    assert f is not None and f["severity"] == "error" and f["fixable"] is True
    assert f["count"] == 9                      # every cell paragraph of the 3x3 table


def test_single_spaced_cells_are_fine(tmp_docx):
    report = audit(tmp_docx(para("正文。") + table(ROWS, line=240, rule="auto")))

    assert finding(report, "table-cell-spacing") is None


def test_the_fixer_makes_cells_single_spaced_and_leaves_body_text_alone(tmp_docx, tmp_path):
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", tmp_docx(para("正文。") + table(ROWS, line=572, rule="exact")), "-o", out)

    xml = part(out)
    assert xml.count('w:line="240" w:lineRule="auto"') == 9
    assert xml.count('w:line="572" w:lineRule="exact"') == 1            # the body paragraph keeps its 28.6pt
    assert finding(audit(out), "table-cell-spacing") is None


def test_a_cell_indent_is_removed_by_the_fixer(tmp_docx, tmp_path):
    body = ('<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="4000"/></w:tblGrid><w:tr><w:tc><w:tcPr/>'
            + para("单元格里的字", sz=21, first_line=420, line=240, rule="auto") + "</w:tc></w:tr></w:tbl>")
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", tmp_docx(body), "-o", out)

    assert "firstLine" not in part(out)


def test_a_picture_paragraph_with_an_indent_and_triple_spacing_is_reported_and_fixed(tmp_docx, tmp_path):
    src = tmp_docx(para("正文。") + figure(first_line=482, line=720, rule="auto"))

    f = finding(audit(src), "figure-paragraph")
    out = tmp_path / "out.docx"
    run_script("fix_docx.py", src, "-o", out)

    assert f is not None and f["severity"] == "error" and f["fixable"] is True
    xml = part(out)
    assert 'w:firstLine="482"' not in xml and 'w:line="720"' not in xml
    assert finding(audit(out), "figure-paragraph") is None


def test_a_picture_paragraph_with_exact_spacing_would_clip_the_picture(tmp_docx):
    f = finding(audit(tmp_docx(figure(line=572, rule="exact"))), "figure-paragraph")

    assert f is not None and "clip" in f["message"].lower() or "裁" in f["message"]
