"""Seam: the XML the fixer writes must be schema-valid for the inputs real Word files contain, and it must leave
alone what it cannot safely change (pending revisions, wrapped rows).

Every output below is also checked by `schema_violations`, an independent copy of the ECMA-376 child order.
"""
from __future__ import annotations

import json
import re

import pytest

from conftest import (SECT_A4, W_NS, audit, build_docx, finding, figure, para, part, run, run_script,
                      schema_violations, table)

REV = '<w:pPrChange w:id="5" w:author="someone" w:date="2026-01-01T00:00:00Z"><w:pPr/></w:pPrChange>'


def fixed(tmp_docx, tmp_path, body, *flags, **kw):
    out = tmp_path / "out.docx"
    res = run_script("fix_docx.py", tmp_docx(body, **kw), "-o", out, *flags)
    assert res.returncode == 0, res.stderr
    assert schema_violations(out) == [], schema_violations(out)
    return out


def caption(text="表1  口径", ppr_extra=""):
    return f'<w:p><w:pPr>{ppr_extra}<w:jc w:val="center"/></w:pPr><w:r><w:t>{text}</w:t></w:r></w:p>'


ROWS = [["月份", "流入"], ["2031.03", "0.0"]]
OK = dict(line=240, rule="auto")


# ----------------------------------------------------------------- on/off properties that are present but off
def test_a_keepNext_that_is_explicitly_off_is_switched_on_not_duplicated(tmp_docx, tmp_path):
    out = fixed(tmp_docx, tmp_path, caption(ppr_extra='<w:keepNext w:val="0"/>') + table(ROWS, **OK))

    ppr = re.search(r"<w:pPr>.*?</w:pPr>", part(out)).group(0)
    assert ppr.count("keepNext") == 1 and 'w:val="0"' not in ppr
    assert finding(audit(out), "caption-keepnext") is None


def test_rows_with_cantSplit_and_tblHeader_explicitly_off_are_switched_on(tmp_docx, tmp_path):
    body = ('<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="4000"/></w:tblGrid><w:tr>'
            '<w:trPr><w:cantSplit w:val="0"/><w:tblHeader w:val="false"/></w:trPr>'
            '<w:tc><w:tcPr/><w:p><w:pPr><w:spacing w:line="240" w:lineRule="auto"/></w:pPr>'
            '<w:r><w:rPr><w:b/><w:sz w:val="21"/></w:rPr><w:t>表头</w:t></w:r></w:p></w:tc></w:tr>'
            '<w:tr><w:tc><w:tcPr/><w:p><w:r><w:t>x</w:t></w:r></w:p></w:tc></w:tr></w:tbl>')

    out = fixed(tmp_docx, tmp_path, body)

    report = audit(out)
    assert finding(report, "table-row-split") is None and finding(report, "table-header-row") is None
    assert 'w:val="0"' not in part(out) and 'w:val="false"' not in part(out)


# ----------------------------------------------------------------- insertion order
def test_a_new_ind_goes_before_textboxTightWrap_and_the_other_late_elements(tmp_docx, tmp_path):
    # No jc here: the pPr ENDS with textboxTightWrap, which is where a naive "before jc/rPr/..." insertion goes wrong.
    odd = ('<w:p><w:pPr><w:spacing w:line="572" w:lineRule="exact"/><w:textboxTightWrap w:val="none"/></w:pPr>'
           + run("漏了缩进的正文。") + "</w:p>")
    indented = para("缩进一。") + para("缩进二。") + para("缩进三。")

    out = fixed(tmp_docx, tmp_path, indented + odd, "--indent-missing")

    assert part(out).count('firstLine="640"') == 4


@pytest.mark.parametrize("late", ["<w:textboxTightWrap w:val=\"none\"/>", "<w:divId w:val=\"1\"/>",
                                  "<w:cnfStyle w:val=\"100000000000\"/>"])
def test_ind_and_spacing_are_inserted_before_each_late_pPr_element(tmp_docx, tmp_path, late):
    cell = ('<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="4000"/></w:tblGrid><w:tr><w:tc><w:tcPr/>'
            f'<w:p><w:pPr><w:spacing w:line="572" w:lineRule="exact"/><w:ind w:firstLine="420"/><w:jc w:val="right"/>{late}</w:pPr>'
            '<w:r><w:rPr><w:sz w:val="21"/></w:rPr><w:t>单元格</w:t></w:r></w:p></w:tc></w:tr></w:tbl>')

    fixed(tmp_docx, tmp_path, cell)


def test_trPr_is_created_before_range_markers_at_the_start_of_a_row(tmp_docx, tmp_path):
    row = ('<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="4000"/></w:tblGrid><w:tr>'
           '<w:bookmarkStart w:id="9" w:name="b"/><w:tc><w:tcPr/><w:p><w:r><w:t>x</w:t></w:r></w:p></w:tc>'
           '<w:bookmarkEnd w:id="9"/></w:tr></w:tbl>')

    out = fixed(tmp_docx, tmp_path, row)

    tr = re.search(r"<w:tr>.*?</w:tr>", part(out), re.S).group(0)
    assert re.findall(r"<w:(trPr|bookmarkStart|tc|bookmarkEnd)\b", tr)[0] == "trPr"


def test_trPr_goes_after_tblPrEx_when_the_row_has_one(tmp_docx, tmp_path):
    row = ('<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="4000"/></w:tblGrid><w:tr><w:tblPrEx><w:tblW w:w="0" w:type="auto"/></w:tblPrEx>'
           '<w:tc><w:tcPr/><w:p><w:r><w:t>x</w:t></w:r></w:p></w:tc></w:tr></w:tbl>')

    out = fixed(tmp_docx, tmp_path, row)

    assert re.findall(r"<w:(tblPrEx|trPr|tc)\b", part(out))[:2] == ["tblPrEx", "trPr"]


# ----------------------------------------------------------------- existing revisions are not touched
@pytest.mark.parametrize("track", [False, True])
def test_a_paragraph_with_a_pending_formatting_revision_is_left_alone(tmp_docx, tmp_path, track):
    body = (f'<w:p><w:pPr><w:ind w:firstLine="480"/>{REV}</w:pPr>'
            '<w:r><w:rPr><w:sz w:val="32"/></w:rPr><w:t>已有修订的正文。</w:t></w:r></w:p>')

    out = fixed(tmp_docx, tmp_path, body, *(["--track"] if track else []))

    assert part(out).count("<w:pPrChange") == 1 and 'w:firstLine="480"' in part(out)
    log = json.loads((tmp_path / "out.docx.changes.json").read_text("utf-8"))
    assert any(c["fix"] == "skipped" and "revision" in c["reason"] for c in log)


def test_a_row_with_a_pending_row_revision_or_a_tracked_insertion_is_left_alone(tmp_docx, tmp_path):
    def row(trpr):
        return (f'<w:tr><w:trPr>{trpr}</w:trPr><w:tc><w:tcPr/><w:p><w:r><w:t>x</w:t></w:r></w:p></w:tc></w:tr>')
    changed = '<w:trPrChange w:id="7" w:author="a" w:date="2026-01-01T00:00:00Z"><w:trPr/></w:trPrChange>'
    inserted = '<w:ins w:id="8" w:author="a" w:date="2026-01-01T00:00:00Z"/>'
    body = f'<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="4000"/></w:tblGrid>{row(changed)}{row(inserted)}</w:tbl>'

    out = fixed(tmp_docx, tmp_path, body, "--track")

    xml = part(out)
    assert xml.count("<w:trPrChange") == 1 and "cantSplit" not in xml


def test_a_paragraph_inside_a_tracked_insertion_or_with_a_tracked_paragraph_mark_is_left_alone(tmp_docx, tmp_path):
    wrapped = ('<w:ins w:id="3" w:author="a" w:date="2026-01-01T00:00:00Z"><w:p><w:pPr><w:ind w:firstLine="480"/></w:pPr>'
               '<w:r><w:rPr><w:sz w:val="32"/></w:rPr><w:t>修订里的正文。</w:t></w:r></w:p></w:ins>')
    marked = ('<w:p><w:pPr><w:ind w:firstLine="480"/><w:rPr><w:ins w:id="4" w:author="a" w:date="2026-01-01T00:00:00Z"/></w:rPr></w:pPr>'
              '<w:r><w:rPr><w:sz w:val="32"/></w:rPr><w:t>段落标记是修订。</w:t></w:r></w:p>')

    out = fixed(tmp_docx, tmp_path, wrapped + marked)

    assert part(out).count('w:firstLine="480"') == 2


def test_a_row_whose_cell_is_wrapped_in_a_content_control_is_skipped_without_crashing(tmp_docx, tmp_path):
    body = ('<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="4000"/></w:tblGrid><w:tr><w:sdt><w:sdtContent><w:tc><w:tcPr/>'
            + para("x", sz=21, first_line=None, line=572, rule="exact") + "</w:tc></w:sdtContent></w:sdt></w:tr></w:tbl>")

    out = fixed(tmp_docx, tmp_path, body)

    assert 'w:line="572"' in part(out)                        # inside a content control: not touched


# ----------------------------------------------------------------- revision ids
def test_revision_ids_avoid_every_id_in_every_part_and_accept_signed_integers(tmp_docx, tmp_path):
    body = ('<w:p><w:bookmarkStart w:id="+1" w:name="b"/><w:pPr><w:ind w:firstLine="480"/></w:pPr>'
            '<w:r><w:rPr><w:sz w:val="32"/></w:rPr><w:t>正文。</w:t></w:r><w:bookmarkEnd w:id="+1"/></w:p>')
    header = f'<w:hdr {W_NS}><w:p><w:bookmarkStart w:id="50" w:name="h"/><w:bookmarkEnd w:id="50"/></w:p></w:hdr>'

    out = fixed(tmp_docx, tmp_path, body, "--track", extra_parts={"word/header1.xml": header})

    new_ids = [int(i) for i in re.findall(r'<w:pPrChange w:id="(\d+)"', part(out))]
    assert new_ids and all(i > 50 for i in new_ids), new_ids
