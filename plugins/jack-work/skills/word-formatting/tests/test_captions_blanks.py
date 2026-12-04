"""Seam: 表题/图题 consistency and binding, and blank spacer paragraphs."""
from __future__ import annotations

from conftest import audit, figure, finding, para, part, run_script, table

ROWS = [["月份", "经营流入"], ["2031.03", "0.0"]]
OK = dict(line=240, rule="auto", repeat_header=True, cant_split=True)


def caption(text, sz=21):
    return para(text, sz=sz, first_line=None, jc="center", line=None)


def test_captions_of_the_same_kind_in_different_sizes_are_reported(tmp_docx):
    body = (caption("表1  现金流测算口径", sz=32) + table(ROWS, **OK)
            + caption("表2  逐月经营现金流", sz=21) + table(ROWS, **OK)
            + caption("表3  两阶段对比", sz=21) + table(ROWS, **OK))

    f = finding(audit(tmp_docx(body)), "caption-style")

    assert f is not None and f["severity"] == "warn" and f["fixable"] is False
    assert sorted(f["sizes_pt"]["表"]) == [10.5, 16.0]


def test_captions_in_one_size_are_fine(tmp_docx):
    body = caption("表1  口径") + table(ROWS, **OK) + figure() + caption("图1  逐月经营现金流")

    assert finding(audit(tmp_docx(body)), "caption-style") is None


def test_a_table_caption_must_stay_with_its_table_across_a_page_break(tmp_docx, tmp_path):
    src = tmp_docx(caption("表1  口径") + table(ROWS, **OK))
    out = tmp_path / "out.docx"

    f = finding(audit(src), "caption-keepnext")
    run_script("fix_docx.py", src, "-o", out)

    assert f is not None and f["fixable"] is True
    assert part(out).count("<w:keepNext/>") == 1
    assert finding(audit(out), "caption-keepnext") is None


def test_a_figure_must_stay_with_the_caption_below_it(tmp_docx, tmp_path):
    src = tmp_docx(figure() + caption("图1  逐月经营现金流"))
    out = tmp_path / "out.docx"

    f = finding(audit(src), "caption-keepnext")
    run_script("fix_docx.py", src, "-o", out)

    assert f is not None
    assert "<w:keepNext/>" in part(out) and finding(audit(out), "caption-keepnext") is None


def test_keepNext_is_placed_in_schema_order_inside_pPr(tmp_docx, tmp_path):
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", tmp_docx(caption("表1  口径") + table(ROWS, **OK)), "-o", out)

    xml = part(out).replace(" />", "/>")
    assert "<w:pPr><w:keepNext/><w:jc" in xml or "<w:pPr><w:keepNext/>" in xml


def test_a_table_caption_below_its_table_and_a_figure_caption_above_are_flagged_as_unconventional(tmp_docx):
    body = table(ROWS, **OK) + caption("表1  口径") + caption("图1  走势") + figure()

    f = finding(audit(tmp_docx(body)), "caption-position")

    assert f is not None and f["severity"] == "info" and f["fixable"] is False and f["count"] == 2


def test_two_or_more_blank_paragraphs_in_a_row_are_reported_not_removed(tmp_docx, tmp_path):
    blank = para("", line=None, first_line=None)
    src = tmp_docx(para("上文。") + blank + blank + blank + para("下文。"))
    out = tmp_path / "out.docx"

    f = finding(audit(src), "blank-paragraphs")
    run_script("fix_docx.py", src, "-o", out)

    assert f is not None and f["fixable"] is False and f["count"] == 3
    assert part(out).count("<w:p>") == part(src).count("<w:p>")        # nothing removed behind your back


def test_paragraphs_that_only_hold_a_bookmark_a_field_or_a_page_break_are_not_spacers(tmp_docx):
    bookmark = '<w:p><w:bookmarkStart w:id="1" w:name="a"/><w:bookmarkEnd w:id="1"/></w:p>'
    field = '<w:p><w:r><w:fldChar w:fldCharType="begin"/></w:r></w:p>'
    page_break = '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'
    body = para("上文。") + bookmark + bookmark + field + page_break + page_break + para("下文。")

    assert finding(audit(tmp_docx(body)), "blank-paragraphs") is None


def test_a_blank_paragraph_that_carries_a_section_break_is_not_a_spacer(tmp_docx):
    section_break = ('<w:p><w:pPr><w:sectPr><w:pgSz w:w="11906" w:h="16838"/></w:sectPr></w:pPr></w:p>')
    body = para("上文。") + section_break + section_break + para("下文。")

    assert finding(audit(tmp_docx(body)), "blank-paragraphs") is None
