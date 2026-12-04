"""Seam: --text must only compact real date/quantity phrases, and only in text a person wrote:
never in field results, content controls, the table of contents or tracked changes.

Also: caption detection must not mistake an ordinary sentence for a caption.
"""
from __future__ import annotations

import re

import pytest

from conftest import audit, figure, finding, para, part, run, run_script, table


def text_of(path) -> str:
    return "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", part(path)))


def fix_text(tmp_docx, tmp_path, body):
    out = tmp_path / "out.docx"
    res = run_script("fix_docx.py", tmp_docx(body), "-o", out, "--text")
    assert res.returncode == 0, res.stderr
    return out


# ------------------------------------------------------------------ what must NOT be changed
@pytest.mark.parametrize("sentence", [
    "共 12 月报",              # 月报 is a word, not the unit 月
    "A 3 元素",                # 元素 is a word
    "转至 3 号窗口",           # 至 here is not a date range connector
    "每日 3 次服药",           # 日 without a number before it
    "附件 3 的说明",           # a reference number
])
def test_phrases_that_only_look_like_quantities_are_left_alone(tmp_docx, tmp_path, sentence):
    out = fix_text(tmp_docx, tmp_path, para(sentence))

    assert text_of(out) == sentence
    assert finding(audit(tmp_docx(para(sentence))), "text-unit-spaces") is None


@pytest.mark.parametrize("before,after", [
    ("2031年 3 月至 2032 年 3 月，预计投入 2800 万元的资金。", "2031年3月至2032年3月，预计投入2800万元的资金。"),
    ("增长 12 %，约 6 月份开始。", "增长12%，约6月份开始。"),
    ("截至 12 月底，累计 3 个月。", "截至12月底，累计3个月。"),
])
def test_real_date_and_quantity_phrases_are_compacted(tmp_docx, tmp_path, before, after):
    assert text_of(fix_text(tmp_docx, tmp_path, para(before))) == after


FIELD = ('<w:p><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> SEQ n </w:instrText></w:r>'
         '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>投入 2800 万元</w:t></w:r>'
         '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>')
SIMPLE = '<w:p><w:fldSimple w:instr=" REF x "><w:r><w:t>投入 2800 万元</w:t></w:r></w:fldSimple></w:p>'
SDT = '<w:p><w:sdt><w:sdtContent><w:r><w:t>投入 2800 万元</w:t></w:r></w:sdtContent></w:sdt></w:p>'


@pytest.mark.parametrize("protected", [FIELD, SIMPLE, SDT], ids=["field result", "simple field", "content control"])
def test_field_results_and_content_controls_are_never_rewritten(tmp_docx, tmp_path, protected):
    out = fix_text(tmp_docx, tmp_path, protected + para("正文：投入 2800 万元。"))

    assert text_of(out).count("投入 2800 万元") == 1               # the protected one is intact...
    assert "正文：投入2800万元。" in text_of(out)                    # ...the ordinary paragraph is compacted


def test_a_multi_paragraph_field_such_as_a_table_of_contents_is_protected(tmp_docx, tmp_path):
    toc = ('<w:p><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> TOC \\o "1-3" </w:instrText></w:r>'
           '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>第 3 年计划</w:t></w:r></w:p>'
           '<w:p><w:r><w:t>2031年 3 月预算</w:t></w:r></w:p>'
           '<w:p><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>')

    out = fix_text(tmp_docx, tmp_path, toc + para("正文：2031年 3 月。"))

    assert "2031年 3 月预算" in text_of(out) and "正文：2031年3月。" in text_of(out)


def test_paragraphs_in_the_toc_style_are_never_rewritten(tmp_docx, tmp_path):
    toc = para("一、2031年 3 月概述1", style="TOC1", first_line=None, jc=None, line=None)

    out = fix_text(tmp_docx, tmp_path, toc)

    assert "2031年 3 月概述1" in text_of(out)


# ------------------------------------------------------------------ the audit counts what the fixer can do
def test_the_audit_ignores_text_the_fixer_will_never_touch(tmp_docx):
    toc = para("2031年 3 月概述1", style="TOC1", first_line=None, jc=None, line=None)

    assert finding(audit(tmp_docx(toc + FIELD + SDT)), "text-unit-spaces") is None


def test_a_tab_between_text_pieces_is_a_separator_not_a_missing_space(tmp_docx):
    body = para(runs=run("2031年") + "<w:r><w:tab/></w:r>" + run(" 3 月"))

    f = finding(audit(tmp_docx(body)), "text-unit-spaces")

    assert f["count"] == 1 and f["needs_manual"] == 0 and f["fixable_in_run"] == 1


def test_counts_add_up_after_several_passes_of_compacting(tmp_docx):
    f = finding(audit(tmp_docx(para("2031年 3 月至 2032 年 3 月"))), "text-unit-spaces")

    assert f["count"] == f["fixable_in_run"] + f["needs_manual"] and f["needs_manual"] == 0


# ------------------------------------------------------------------ captions
def caption(text):
    return para(text, sz=21, first_line=None, jc="center", line=None)


def test_a_sentence_that_merely_starts_with_a_table_reference_is_not_a_caption(tmp_docx):
    rows = [["月份", "流入"], ["a", "b"]]
    body = caption("表1显示收益持续增长，请参阅。") + table(rows, line=240, rule="auto")

    assert finding(audit(tmp_docx(body)), "caption-keepnext") is None


@pytest.mark.parametrize("text,is_table", [("表2-1  收入明细", True), ("图 3  走势", False), ("表10  汇总（单位：万元）", True)])
def test_real_captions_are_still_recognised(tmp_docx, text, is_table):
    obj = table([["月份", "流入"], ["a", "b"]], line=240, rule="auto") if is_table else figure()

    assert finding(audit(tmp_docx(caption(text) + obj)), "caption-keepnext") is not None
