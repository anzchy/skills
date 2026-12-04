"""Seam: what the fixer must never do to your file.

Report first; write a copy; keep everything it was not asked to touch exactly as it was.
"""
from __future__ import annotations

import hashlib
import json
import zipfile

from conftest import SECT_A4, STYLES, W_NS, build_docx, figure, para, part, run_script, table

FOOTER = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          f'<w:ftr {W_NS}><w:p><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> PAGE </w:instrText></w:r>'
          '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>')
def _caption(text):
    return para(text, sz=21, first_line=None, jc="center", line=None)


MESSY = (para("按测算，共13个月。") + _caption("表1  口径") + table([["月份", "流入"], ["2031.03", "0.0"]])
         + figure(first_line=482, line=720) + _caption("图1  逐月经营现金流"))


def sha(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def entries(path) -> dict:
    with zipfile.ZipFile(path) as z:
        return {i.filename: z.read(i.filename) for i in z.infolist()}


def test_the_input_file_is_never_modified(tmp_docx, tmp_path):
    src = tmp_docx(MESSY)
    before = sha(src)

    run_script("fix_docx.py", src, "-o", tmp_path / "out.docx")

    assert sha(src) == before


def test_writing_over_the_input_is_refused(tmp_docx):
    src = tmp_docx(MESSY)
    before = sha(src)

    res = run_script("fix_docx.py", src, "-o", src)

    assert res.returncode == 2 and "overwrite" in res.stderr and sha(src) == before


def test_every_package_part_except_the_document_is_copied_byte_for_byte(tmp_docx, tmp_path):
    src = tmp_docx(MESSY, extra_parts={"word/footer1.xml": FOOTER, "customXml/item1.xml": "<x/>"})
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", src, "-o", out)

    a, b = entries(src), entries(out)
    assert list(a) == list(b), "same parts, same order"
    assert all(a[n] == b[n] for n in a if n != "word/document.xml")
    assert a["word/document.xml"] != b["word/document.xml"]


def test_a_second_pass_changes_nothing(tmp_docx, tmp_path):
    once, twice = tmp_path / "once.docx", tmp_path / "twice.docx"

    run_script("fix_docx.py", tmp_docx(MESSY), "-o", once)
    run_script("fix_docx.py", once, "-o", twice)

    assert json.loads((tmp_path / "twice.docx.changes.json").read_text("utf-8")) == []
    assert part(once) == part(twice)


def test_every_change_is_logged_with_where_and_what(tmp_docx, tmp_path):
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", tmp_docx(MESSY), "-o", out)

    log = json.loads((tmp_path / "out.docx.changes.json").read_text("utf-8"))
    assert {c["fix"] for c in log} >= {"indent", "table-spacing", "figure-paragraph", "table-row-split", "caption-keepnext"}
    assert all({"fix", "old", "new"} <= set(c) for c in log)
    assert all("para" in c or {"table", "row"} <= set(c) for c in log), "every entry says WHERE: a paragraph or a table row"


def test_toc_entries_section_breaks_and_fields_are_left_alone(tmp_docx, tmp_path):
    toc = para("一、概述1", style="TOC1", first_line=480, jc=None, line=None)
    section = f"<w:p><w:pPr>{SECT_A4}</w:pPr></w:p>"
    field = ('<w:p><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> TOC \\o "1-3" </w:instrText></w:r>'
             '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>')
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", tmp_docx(toc + section + field), "-o", out)

    xml = part(out)
    assert 'w:firstLine="480"' in xml                         # the TOC line keeps its own formatting
    assert xml.count("<w:sectPr>") + xml.count("<w:sectPr ") == 2
    assert 'TOC \\o "1-3"' in xml


def test_namespace_prefixes_and_mc_ignorable_survive_rewriting(tmp_path):
    # Word calls a file corrupt when mc:Ignorable names a prefix that is no longer declared.
    ns = (W_NS + ' xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
          ' xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" mc:Ignorable="w14"')
    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                f'<w:document {ns}><w:body>{para("按测算，共13个月。")}{SECT_A4}</w:body></w:document>')
    src = tmp_path / "in.docx"
    build_docx(src, "")                          # then swap in a document part that declares w14
    entries_ = entries(src)
    entries_["word/document.xml"] = document.encode("utf-8")
    with zipfile.ZipFile(src, "w") as z:
        for name, data in entries_.items():
            z.writestr(name, data)
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", src, "-o", out)

    xml = part(out)
    assert 'mc:Ignorable="w14"' in xml and "xmlns:w14=" in xml and "ns0:" not in xml
    assert 'w:firstLine="640"' in xml


def test_an_unknown_fix_name_is_rejected(tmp_docx, tmp_path):
    res = run_script("fix_docx.py", tmp_docx(MESSY), "-o", tmp_path / "out.docx", "--only", "nonsense")

    assert res.returncode == 2 and "unknown" in res.stderr
