"""Shared helpers for word-formatting tests.

Documents are assembled from raw WordprocessingML so each test states exactly the formatting it cares about
(and no real business document is ever stored in the repo). The scripts are exercised the way a user runs them:
as command-line programs.
"""
from __future__ import annotations

import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
SCRIPTS = SKILL / "scripts"

W_NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"')

CONTENT_TYPES = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                 '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                 '<Default Extension="xml" ContentType="application/xml"/>'
                 '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                 '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
                 '</Types>')
ROOT_RELS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
             '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
             '</Relationships>')
DOC_RELS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            '</Relationships>')

# Normal is 11pt (sz 22) on purpose: the body size is written on the runs, as in real 公文 drafts.
STYLES = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          f'<w:styles {W_NS}>'
          '<w:docDefaults><w:rPrDefault><w:rPr><w:sz w:val="21"/></w:rPr></w:rPrDefault><w:pPrDefault/></w:docDefaults>'
          '<w:style w:type="paragraph" w:default="1" w:styleId="a"><w:name w:val="Normal"/><w:rPr><w:sz w:val="22"/></w:rPr></w:style>'
          '<w:style w:type="paragraph" w:styleId="1"><w:name w:val="heading 1"/><w:pPr><w:keepNext/><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:sz w:val="32"/></w:rPr></w:style>'
          '<w:style w:type="paragraph" w:styleId="TOC1"><w:name w:val="toc 1"/></w:style>'
          '</w:styles>')

# A4 with the GB/T 9704 margins: top 37, bottom 35, left 28, right 26 mm.
SECT_A4 = ('<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
           '<w:pgMar w:top="2097" w:right="1474" w:bottom="1984" w:left="1587" w:header="851" w:footer="992" w:gutter="0"/></w:sectPr>')
TEXT_WIDTH = 11906 - 1587 - 1474   # 8845 twips


def run(text: str, sz: int | None = 32, font: str | None = "仿宋_GB2312", bold: bool = False) -> str:
    rpr = ""
    if font:
        rpr += f'<w:rFonts w:ascii="{font}" w:eastAsia="{font}" w:hAnsi="{font}"/>'
    if bold:
        rpr += "<w:b/>"
    if sz:
        rpr += f'<w:sz w:val="{sz}"/>'
    return f'<w:r><w:rPr>{rpr}</w:rPr><w:t xml:space="preserve">{text}</w:t></w:r>'


def para(text: str = "", *, sz: int | None = 32, font: str | None = "仿宋_GB2312", first_line: int | None = 480,
         first_line_chars: int | None = None, jc: str | None = "both", line: int | None = 572, rule: str = "exact",
         before: int = 0, after: int = 0, style: str | None = None, keep_next: bool = False, bold: bool = False,
         runs: str | None = None) -> str:
    ppr = ""
    if style:
        ppr += f'<w:pStyle w:val="{style}"/>'
    if keep_next:
        ppr += "<w:keepNext/>"
    if line is not None:
        ppr += f'<w:spacing w:before="{before}" w:after="{after}" w:line="{line}" w:lineRule="{rule}"/>'
    ind = ""
    if first_line is not None:
        ind += f' w:firstLine="{first_line}"'
    if first_line_chars is not None:
        ind += f' w:firstLineChars="{first_line_chars}"'
    if ind:
        ppr += f"<w:ind{ind}/>"
    if jc:
        ppr += f'<w:jc w:val="{jc}"/>'
    body = runs if runs is not None else (run(text, sz, font, bold) if text else "")
    return f"<w:p><w:pPr>{ppr}</w:pPr>{body}</w:p>"


def cell(text: str, *, sz: int = 21, font: str = "仿宋_GB2312", jc: str | None = None, line: int | None = 572,
         rule: str = "exact", bold: bool = False, width: int = 1474) -> str:
    return (f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>'
            + para(text, sz=sz, font=font, first_line=None, jc=jc, line=line, rule=rule, bold=bold) + "</w:tc>")


def table(rows: list[list[str]], *, widths: list[int] | None = None, repeat_header: bool = False,
          cant_split: bool = False, line: int | None = 572, rule: str = "exact", sz: int = 21,
          tbl_w: int = TEXT_WIDTH) -> str:
    """The first row is a bold, centred header row; `repeat_header` adds w:tblHeader to it, `cant_split` to every row."""
    n = len(rows[0])
    widths = widths or [tbl_w // n] * n
    out = [f'<w:tbl><w:tblPr><w:tblW w:w="{tbl_w}" w:type="dxa"/></w:tblPr><w:tblGrid>'
           + "".join(f'<w:gridCol w:w="{w}"/>' for w in widths) + "</w:tblGrid>"]
    for i, r in enumerate(rows):
        trpr = ""
        if cant_split:
            trpr += "<w:cantSplit/>"
        if i == 0 and repeat_header:
            trpr += "<w:tblHeader/>"
        out.append("<w:tr>" + (f"<w:trPr>{trpr}</w:trPr>" if trpr else "")
                   + "".join(cell(t, jc="center" if i == 0 else None, line=line, rule=rule, sz=sz, bold=(i == 0), width=widths[j])
                             for j, t in enumerate(r)) + "</w:tr>")
    out.append("</w:tbl>")
    return "".join(out)


def figure(*, first_line: int | None = None, line: int | None = None, rule: str = "auto") -> str:
    ppr = ""
    if line is not None:
        ppr += f'<w:spacing w:line="{line}" w:lineRule="{rule}"/>'
    if first_line is not None:
        ppr += f'<w:ind w:firstLine="{first_line}"/>'
    ppr += '<w:jc w:val="center"/>'
    drawing = ('<w:r><w:drawing><wp:inline><wp:extent cx="3600000" cy="2000000"/><wp:docPr id="1" name="chart"/>'
               '</wp:inline></w:drawing></w:r>')
    return f"<w:p><w:pPr>{ppr}</w:pPr>{drawing}</w:p>"


def build_docx(path: Path, body: str, *, sect: str = SECT_A4, extra_parts: dict[str, str] | None = None) -> Path:
    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                f'<w:document {W_NS}><w:body>{body}{sect}</w:body></w:document>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("_rels/.rels", ROOT_RELS)
        z.writestr("word/_rels/document.xml.rels", DOC_RELS)
        z.writestr("word/document.xml", document)
        z.writestr("word/styles.xml", STYLES)
        for name, data in (extra_parts or {}).items():
            z.writestr(name, data)
    return path


# ECMA-376 child sequences, typed in independently of the implementation so the schema checks below cannot
# agree with a mistake in the code by construction.
PPR_SEQUENCE = ("pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers pBdr shd tabs "
                "suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE autoSpaceDN bidi "
                "adjustRightInd snapToGrid spacing ind contextualSpacing mirrorIndents suppressOverlap jc textDirection "
                "textAlignment textboxTightWrap outlineLvl divId cnfStyle rPr sectPr pPrChange").split()
TRPR_SEQUENCE = ("cnfStyle divId gridBefore gridAfter wBefore wAfter cantSplit trHeight tblHeader tblCellSpacing jc "
                 "hidden ins del trPrChange").split()


def schema_violations(path: Path) -> list[str]:
    """Order and uniqueness of the children of every w:pPr and w:trPr, and of the row content, in word/document.xml."""
    from lxml import etree
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    root = etree.fromstring(part(path).encode("utf-8"))
    bad = []
    for tag, seq in (("pPr", PPR_SEQUENCE), ("trPr", TRPR_SEQUENCE)):
        for el in root.iter(w + tag):
            names = [etree.QName(c).localname for c in el if isinstance(c.tag, str)]
            idx = [seq.index(n) if n in seq else None for n in names]
            known = [i for i in idx if i is not None]
            if known != sorted(known):
                bad.append(f"{tag} out of order: {names}")
            if len(set(names)) != len(names):
                bad.append(f"{tag} has a duplicated child: {names}")
    for tr in root.iter(w + "tr"):
        kids = [etree.QName(c).localname for c in tr if isinstance(c.tag, str)]
        if "trPr" in kids and kids.index("trPr") > (1 if kids[:1] == ["tblPrEx"] else 0):
            bad.append(f"trPr is not the first row property element: {kids}")
    return bad


def run_script(name: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPTS / name), *map(str, args)], capture_output=True, text=True)


def audit(path: Path, *extra: str) -> dict:
    res = run_script("audit_docx.py", path, "--json", *extra)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def finding(report: dict, fid: str) -> dict | None:
    return next((f for f in report["findings"] if f["id"] == fid), None)


@pytest.fixture
def tmp_docx(tmp_path):
    count = [0]

    def make(body: str, **kw) -> Path:
        count[0] += 1                                  # a test may build several documents: never reuse a name
        return build_docx(tmp_path / f"in{count[0]}.docx", body, **kw)
    return make


def part(path: Path, name: str = "word/document.xml") -> str:
    with zipfile.ZipFile(path) as z:
        return z.read(name).decode("utf-8")
