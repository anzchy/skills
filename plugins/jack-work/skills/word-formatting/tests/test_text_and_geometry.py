"""Seam: text typography, page geometry, and body paragraphs that lost their indent."""
from __future__ import annotations

from conftest import SECT_A4, audit, finding, para, part, run, run_script, table


def text_of(path) -> str:
    import re
    return "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", part(path)))


# ---------------------------------------------------------------- spaces around numbers
def test_spaces_inside_date_and_amount_phrases_are_reported_as_fixable(tmp_docx):
    body = para("2026年 12 月至 2027 年 12 月，预计投入 6500 万元。")

    f = finding(audit(tmp_docx(body)), "text-unit-spaces")

    assert f is not None and f["fixable"] is True and f["count"] >= 3


def test_a_phrase_split_across_runs_is_counted_as_manual_not_as_fixable(tmp_docx, tmp_path):
    # "2026年" and " 12 月" are two Word text pieces: the fixer sees one piece at a time, so it can only
    # repair the space inside " 12 月"; the one between 年 and 12 needs a human.
    body = para(runs=run("2026年") + run(" 12 月"))

    f = finding(audit(tmp_docx(body)), "text-unit-spaces")
    out = tmp_path / "out.docx"
    run_script("fix_docx.py", tmp_docx(body), "-o", out, "--text")

    assert f["fixable_in_run"] == 1 and f["needs_manual"] == 1 and f["count"] == 2
    assert text_of(out) == "2026年 12月"
    again = finding(audit(out), "text-unit-spaces")
    assert again["fixable_in_run"] == 0 and again["fixable"] is False and again["needs_manual"] == 1


def test_the_text_fix_is_opt_in(tmp_docx, tmp_path):
    src = tmp_docx(para("预计投入 6500 万元。"))
    default, with_text = tmp_path / "a.docx", tmp_path / "b.docx"

    run_script("fix_docx.py", src, "-o", default)
    run_script("fix_docx.py", src, "-o", with_text, "--text")

    assert "6500 万元" in text_of(default)                       # layout fixes never rewrite your words
    assert "6500万元" in text_of(with_text)


def test_the_text_fix_removes_only_the_space_and_nothing_else(tmp_docx, tmp_path):
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", tmp_docx(para("2026年 12 月至 2027 年 12 月，预计投入 6500 万元。")), "-o", out, "--text")

    assert text_of(out) == "2026年12月至2027年12月，预计投入6500万元。"
    assert finding(audit(out), "text-unit-spaces") is None


def test_tracked_insertions_and_field_results_are_never_rewritten(tmp_docx, tmp_path):
    tracked = '<w:p><w:ins w:id="1" w:author="a"><w:r><w:t>投入 6500 万元</w:t></w:r></w:ins></w:p>'
    field = ('<w:p><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> PAGE 1 年 </w:instrText></w:r>'
             '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>')
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", tmp_docx(tracked + field), "-o", out, "--text")

    xml = part(out)
    assert "投入 6500 万元" in xml and "PAGE 1 年" in xml


def test_a_space_between_chinese_and_a_digit_elsewhere_is_only_flagged(tmp_docx):
    report = audit(tmp_docx(para("见附件 3 的说明。")))

    f = finding(report, "text-cjk-digit-spaces")

    assert f is not None and f["severity"] == "info" and f["fixable"] is False


def test_the_two_spaces_after_a_caption_number_are_a_convention_not_a_finding(tmp_docx):
    body = para("表1  现金流测算口径", sz=21, first_line=None, jc="center", line=None) + table([["项目", "口径"], ["a", "b"]], line=240, rule="auto")

    assert finding(audit(tmp_docx(body)), "text-cjk-digit-spaces") is None


def test_inconsistent_thousands_separators_are_reported_only_when_both_styles_appear(tmp_docx):
    mixed = tmp_docx(para("预计流入10,573.5万元，投入 6500万元，累计 11542.3万元。"))
    consistent = tmp_docx(para("预计流入10,573.5万元，投入6,500万元。"))

    assert finding(audit(mixed), "text-thousands") is not None
    assert finding(audit(consistent), "text-thousands") is None


def test_a_year_alone_is_not_a_missing_thousands_separator(tmp_docx):
    assert finding(audit(tmp_docx(para("2026年的经营现金流入10,573.5万元。"))), "text-thousands") is None


def test_a_hyphen_used_as_a_date_range_is_flagged(tmp_docx):
    f = finding(audit(tmp_docx(para("测算区间为2026年12月-2027年12月。"))), "text-range-hyphen")

    assert f is not None and f["fixable"] is False


def test_ascii_punctuation_next_to_chinese_is_flagged(tmp_docx):
    f = finding(audit(tmp_docx(para("现金流入,现金流出;当月净额(万元)。"))), "text-ascii-punct")

    assert f is not None and f["count"] >= 3


# ---------------------------------------------------------------------------- geometry
def test_gb9704_margins_are_the_default_profile_and_the_standard_page_passes(tmp_docx):
    assert finding(audit(tmp_docx(para("正文。"))), "page-geometry") is None


def test_other_margins_are_reported_under_gb9704_but_not_under_the_generic_profile(tmp_docx):
    word_default = ('<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                    '<w:pgMar w:top="1440" w:right="1800" w:bottom="1440" w:left="1800" w:header="851" w:footer="992"/></w:sectPr>')
    src = tmp_docx(para("正文。"), sect=word_default)

    f = finding(audit(src), "page-geometry")

    assert f is not None and f["severity"] == "info" and "37" in f["message"] and "28" in f["message"]
    assert finding(audit(src, "--profile", "generic"), "page-geometry") is None


# ------------------------------------------------------------------- missing indent
def test_a_body_paragraph_without_indent_among_indented_ones_is_reported(tmp_docx):
    body = para("缩进段一。") * 1 + para("缩进段二。") + para("缩进段三。") + para("忘了缩进。", first_line=None)

    f = finding(audit(tmp_docx(body)), "body-no-indent")

    assert f is not None and f["count"] == 1 and f["fixable"] is True


def test_a_document_that_has_no_indent_anywhere_is_not_told_to_add_one(tmp_docx):
    body = para("块状段落一。", first_line=None) + para("块状段落二。", first_line=None)

    assert finding(audit(tmp_docx(body)), "body-no-indent") is None


def test_adding_the_missing_indent_is_opt_in(tmp_docx, tmp_path):
    src = tmp_docx(para("甲。") + para("乙。") + para("丙。") + para("忘了缩进。", first_line=None))
    default, opted = tmp_path / "a.docx", tmp_path / "b.docx"

    run_script("fix_docx.py", src, "-o", default)
    run_script("fix_docx.py", src, "-o", opted, "--indent-missing")

    assert part(default).count("firstLine=") == 3 and part(default).count('w:firstLine="640"') == 3   # the 4th stays unindented
    assert part(opted).count("firstLine=") == 4 and part(opted).count('w:firstLine="640"') == 4
