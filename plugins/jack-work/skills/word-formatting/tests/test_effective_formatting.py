"""Seam: formatting that comes from styles, character styles and document defaults, not only from the paragraph.

Real Word files carry most formatting in styles. A repair is only a repair if the EFFECTIVE result is right, so each
test checks the audit's verdict after the fix and that a second pass has nothing left to do.
"""
from __future__ import annotations

import json
import zipfile

from conftest import STYLES, W_NS, build_docx, audit, finding, para, part, run, run_script, schema_violations, table

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def with_styles(path, extra_styles: str = "", doc_defaults: str | None = None, default_style_attrs: str | None = None):
    """Swap in a styles.xml with extra styles / a different docDefaults / a different default-style flag."""
    styles = STYLES
    if extra_styles:
        styles = styles.replace("</w:styles>", extra_styles + "</w:styles>")
    if doc_defaults is not None:
        original = ('<w:docDefaults><w:rPrDefault><w:rPr><w:sz w:val="21"/></w:rPr></w:rPrDefault>'
                    '<w:pPrDefault/></w:docDefaults>')
        assert original in styles
        styles = styles.replace(original, doc_defaults)
    if default_style_attrs is not None:
        styles = styles.replace('w:default="1"', default_style_attrs)
    with zipfile.ZipFile(path) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    parts["word/styles.xml"] = styles.encode("utf-8")
    with zipfile.ZipFile(path, "w") as z:
        for n, b in parts.items():
            z.writestr(n, b)
    return path


def fix(src, tmp_path, *flags):
    out = tmp_path / "out.docx"
    res = run_script("fix_docx.py", src, "-o", out, *flags)
    assert res.returncode == 0, res.stderr
    assert schema_violations(out) == []
    return out


def second_pass_is_empty(out, tmp_path) -> bool:
    again = tmp_path / "again.docx"
    run_script("fix_docx.py", out, "-o", again)
    return [c for c in json.loads((tmp_path / "again.docx.changes.json").read_text("utf-8")) if c["fix"] != "skipped"] == []


# ------------------------------------------------------------------ inherited character indent
def test_an_indent_in_characters_inherited_from_a_style_is_neutralised(tmp_docx, tmp_path):
    body_style = ('<w:style w:type="paragraph" w:styleId="B1"><w:name w:val="Body1"/>'
                  '<w:pPr><w:ind w:firstLineChars="150"/></w:pPr></w:style>')
    src = with_styles(tmp_docx(para("按测算，共13个月，经营现金流入预计。", style="B1", first_line=None)), body_style)

    before = finding(audit(src), "body-indent")
    out = fix(src, tmp_path)

    assert before is not None and before["measured_chars"] == [1.5]
    assert 'w:firstLine="640"' in part(out) and 'w:firstLineChars="0"' in part(out)     # the style's 150 is overridden
    assert finding(audit(out), "body-indent") is None
    assert second_pass_is_empty(out, tmp_path)


def test_an_indent_inherited_from_a_style_is_removed_from_table_cells_by_writing_zero(tmp_docx, tmp_path):
    cell_style = ('<w:style w:type="paragraph" w:styleId="C1"><w:name w:val="Cell1"/>'
                  '<w:pPr><w:ind w:firstLine="420"/></w:pPr></w:style>')
    cell = ('<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="4000"/></w:tblGrid><w:tr><w:tc><w:tcPr/>'
            '<w:p><w:pPr><w:pStyle w:val="C1"/><w:spacing w:line="240" w:lineRule="auto"/></w:pPr>'
            '<w:r><w:rPr><w:sz w:val="21"/></w:rPr><w:t>单元格</w:t></w:r></w:p></w:tc></w:tr></w:tbl>')
    src = with_styles(tmp_docx(cell), cell_style)

    out = fix(src, tmp_path)

    assert finding(audit(out), "table-cell-indent") is None and second_pass_is_empty(out, tmp_path)
    assert 'w:firstLine="0"' in part(out)


# ------------------------------------------------------------------ font size from a character style
def test_the_font_size_comes_from_a_character_style_when_the_run_has_none(tmp_docx, tmp_path):
    big = ('<w:style w:type="character" w:styleId="Big"><w:name w:val="Big"/><w:rPr><w:sz w:val="32"/></w:rPr></w:style>')
    runs = '<w:r><w:rPr><w:rStyle w:val="Big"/></w:rPr><w:t xml:space="preserve">按测算，共13个月，经营现金流入预计。</w:t></w:r>'
    src = with_styles(tmp_docx(para(runs=runs, first_line=480)), big)

    out = fix(src, tmp_path)

    assert 'w:firstLine="640"' in part(out), "2 characters of 16pt, not of the 10.5pt fallback"


def test_a_default_style_flagged_true_instead_of_1_is_still_the_default(tmp_docx, tmp_path):
    src = with_styles(tmp_docx(para(runs="<w:r><w:t>按测算，共13个月。</w:t></w:r>", first_line=480)),
                      default_style_attrs='w:default="true"')

    out = fix(src, tmp_path)

    assert 'w:firstLine="440"' in part(out), "Normal is 11pt (sz 22): two characters = 440 twips"


# ------------------------------------------------------------------ line spacing inherited per attribute
def test_lineRule_inherited_from_a_style_while_line_is_direct_still_counts_as_exact(tmp_docx, tmp_path):
    fixed_rule = ('<w:style w:type="paragraph" w:styleId="E1"><w:name w:val="Exact1"/>'
                  '<w:pPr><w:spacing w:lineRule="exact"/></w:pPr></w:style>')
    cell = ('<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="4000"/></w:tblGrid><w:tr><w:tc><w:tcPr/>'
            '<w:p><w:pPr><w:pStyle w:val="E1"/><w:spacing w:line="572"/></w:pPr>'
            '<w:r><w:rPr><w:sz w:val="21"/></w:rPr><w:t>单元格</w:t></w:r></w:p></w:tc></w:tr></w:tbl>')
    src = with_styles(tmp_docx(cell), fixed_rule)

    before = finding(audit(src), "table-cell-spacing")
    out = fix(src, tmp_path)

    assert before is not None and before["locations"][0]["line_pt"] == 28.6
    assert finding(audit(out), "table-cell-spacing") is None and second_pass_is_empty(out, tmp_path)


def test_exact_spacing_set_in_the_document_defaults_leaks_into_cells(tmp_docx, tmp_path):
    defaults = ('<w:docDefaults><w:rPrDefault><w:rPr><w:sz w:val="21"/></w:rPr></w:rPrDefault>'
                '<w:pPrDefault><w:pPr><w:spacing w:line="572" w:lineRule="exact"/></w:pPr></w:pPrDefault></w:docDefaults>')
    cell = ('<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="4000"/></w:tblGrid><w:tr><w:tc><w:tcPr/>'
            '<w:p><w:r><w:rPr><w:sz w:val="21"/></w:rPr><w:t>单元格</w:t></w:r></w:p></w:tc></w:tr></w:tbl>')
    src = with_styles(tmp_docx(cell), doc_defaults=defaults)

    assert finding(audit(src), "table-cell-spacing") is not None
    out = fix(src, tmp_path)
    assert finding(audit(out), "table-cell-spacing") is None
