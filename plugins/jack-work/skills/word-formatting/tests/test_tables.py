"""Seam: table structure — repeating header, rows that must not split, text size, width and column balance."""
from __future__ import annotations

from conftest import TEXT_WIDTH, audit, finding, para, part, run_script, table

ROWS = [["月份", "经营流入", "当月净额"], ["2026.12", "0.0", "-62.7"], ["合计", "10,573.5", "-968.7"]]
OK = dict(line=240, rule="auto")


def test_a_header_row_that_does_not_repeat_on_the_next_page_is_reported_and_fixable(tmp_docx, tmp_path):
    src = tmp_docx(table(ROWS, **OK))

    f = finding(audit(src), "table-header-row")
    out = tmp_path / "out.docx"
    run_script("fix_docx.py", src, "-o", out)

    assert f is not None and f["fixable"] is True
    assert part(out).count("<w:tblHeader/>") == 1
    assert finding(audit(out), "table-header-row") is None


def test_a_table_that_already_repeats_its_header_is_fine(tmp_docx):
    assert finding(audit(tmp_docx(table(ROWS, repeat_header=True, **OK))), "table-header-row") is None


def test_rows_that_may_split_across_pages_are_reported_and_fixed(tmp_docx, tmp_path):
    src = tmp_docx(table(ROWS, repeat_header=True, **OK))
    out = tmp_path / "out.docx"

    f = finding(audit(src), "table-row-split")
    run_script("fix_docx.py", src, "-o", out)

    assert f is not None and f["count"] == 3 and f["fixable"] is True
    assert part(out).count("<w:cantSplit/>") == 3
    assert finding(audit(out), "table-row-split") is None


def test_the_header_marker_goes_after_cantSplit_in_the_row_properties(tmp_docx, tmp_path):
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", tmp_docx(table(ROWS, **OK)), "-o", out)

    assert "<w:trPr><w:cantSplit/><w:tblHeader/></w:trPr>" in part(out).replace(" />", "/>")


def test_table_text_smaller_than_9pt_is_reported_but_10_5pt_is_fine(tmp_docx):
    assert finding(audit(tmp_docx(table(ROWS, sz=16, **OK))), "table-font-size")["severity"] == "error"
    assert finding(audit(tmp_docx(table(ROWS, sz=21, **OK))), "table-font-size") is None


def test_a_table_wider_or_narrower_than_the_text_area_is_reported(tmp_docx):
    wide = tmp_docx(table(ROWS, tbl_w=TEXT_WIDTH + 1500, **OK))

    f = finding(audit(wide), "table-width")

    assert f is not None and f["severity"] == "warn" and f["fixable"] is False


def test_a_table_as_wide_as_the_text_area_is_fine(tmp_docx):
    assert finding(audit(tmp_docx(table(ROWS, **OK))), "table-width") is None


def test_equal_width_columns_for_very_unequal_content_are_flagged_for_review(tmp_docx):
    rows = [["项目", "口径"], ["销售", "按当期收现测算；净利润为权责发生制口径，与净现金流不可混用。"], ["采购", "按付款节点计入"]]

    f = finding(audit(tmp_docx(table(rows, **OK))), "table-equal-columns")

    assert f is not None and f["severity"] == "info" and f["fixable"] is False


def test_a_table_with_many_columns_in_a_portrait_section_is_flagged(tmp_docx):
    rows = [[f"列{i}" for i in range(12)], [str(i) for i in range(12)]]

    f = finding(audit(tmp_docx(table(rows, **OK))), "table-wide")

    assert f is not None and "横向" in f["message"]


def test_the_same_wide_table_in_a_landscape_section_is_fine(tmp_docx):
    rows = [[f"列{i}" for i in range(12)], [str(i) for i in range(12)]]
    landscape = ('<w:sectPr><w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/>'
                 '<w:pgMar w:top="1474" w:right="1984" w:bottom="1587" w:left="1246" w:header="851" w:footer="992"/></w:sectPr>')
    body = (table(rows, tbl_w=16838 - 1984 - 1246, **OK)
            + f"<w:p><w:pPr>{landscape}</w:pPr></w:p>" + para("后面的正文。"))

    report = audit(tmp_docx(body))

    assert finding(report, "table-wide") is None and finding(report, "table-width") is None
