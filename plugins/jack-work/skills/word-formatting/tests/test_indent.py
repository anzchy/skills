"""Seam: first-line indent of body text, as the audit reports it and the fixer repairs it.

The trap this guards: <w:ind w:firstLine="480"/> is 24pt. On 16pt (三号) text that is 1.5 characters, not 2.
"""
from __future__ import annotations

from conftest import audit, finding, para, part, run_script


def body_with_indent(first_line: int, n: int = 3) -> str:
    return "".join(para("按测算，2026年12月至2027年12月共13个月，经营现金流入预计10,573.5万元。", first_line=first_line) for _ in range(n))


def test_a_480_twip_indent_on_16pt_text_is_reported_as_one_and_a_half_characters(tmp_docx):
    report = audit(tmp_docx(body_with_indent(480)))

    f = finding(report, "body-indent")

    assert f is not None and f["severity"] == "error" and f["count"] == 3
    assert f["measured_chars"] == [1.5]
    assert "2" in f["message"] and "640" in f["message"]
    assert f["fixable"] is True


def test_a_640_twip_indent_on_16pt_text_is_two_characters_and_is_not_reported(tmp_docx):
    report = audit(tmp_docx(body_with_indent(640)))

    assert finding(report, "body-indent") is None


def test_the_indent_follows_the_font_size_not_a_fixed_number(tmp_docx):
    # 14pt (四号) text needs 560 twips for two characters; 640 would be 2.29 characters.
    body = para("按测算，共13个月。", sz=28, first_line=640)

    f = finding(audit(tmp_docx(body)), "body-indent")

    assert f is not None and f["measured_chars"] == [2.29]


def test_the_fixer_writes_two_characters_of_the_actual_font_size(tmp_docx, tmp_path):
    src = tmp_docx(body_with_indent(480) + para("四号字正文。", sz=28, first_line=480))
    out = tmp_path / "out.docx"

    res = run_script("fix_docx.py", src, "-o", out)

    assert res.returncode == 0, res.stderr
    xml = part(out)
    assert xml.count('w:firstLine="640"') == 3 and xml.count('w:firstLine="560"') == 1
    assert 'w:firstLine="480"' not in xml
    assert audit(out)["findings"] == [] or finding(audit(out), "body-indent") is None


def test_a_firstLineChars_that_would_override_the_twip_value_is_replaced_too(tmp_docx, tmp_path):
    src = tmp_docx(para("正文。", first_line=480, first_line_chars=150))
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", src, "-o", out)

    xml = part(out)
    assert 'w:firstLine="640"' in xml and "firstLineChars" not in xml
