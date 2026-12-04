"""Shared reading helpers for the word-formatting audit and fixer.

Works on the raw WordprocessingML with lxml (never ElementTree: it renames namespace prefixes and drops the ones
`mc:Ignorable` depends on, which makes Word call the file corrupt). Nothing here writes to the input file.
"""
from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W, "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"}


MAX_MEMBERS = 10_000                    # a real .docx has dozens
MAX_UNCOMPRESSED = 256 * 1024 * 1024    # a real .docx inflates to a few MB of XML plus its pictures


class DocxError(Exception):
    """Anything wrong with the input file or output destination: reported as one line, exit code 2."""


def parse_xml(data: bytes, name: str):
    """Parse a package part without ever resolving entities or touching the network. Word never writes a DTD, so
    any DOCTYPE is rejected outright."""
    if re.search(rb"<!DOCTYPE|<!ENTITY", data, re.I):             # `<` is always escaped in real text, so this is safe
        raise DocxError(f"{name}: a DTD/DOCTYPE is not allowed in a Word document (refusing)")
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False,
                             remove_comments=False)
    try:
        return etree.fromstring(data, parser)
    except etree.XMLSyntaxError as exc:
        raise DocxError(f"{name} is not well-formed XML: {exc}")


def q(tag: str) -> str:
    return "{%s}%s" % (W, tag)


def wval(el, attr: str = "val"):
    return el.get(q(attr)) if el is not None else None


CAPTION_RE = re.compile(r"^\s*([表图])\s*\d+")

# A space inside a date or quantity phrase, which is the only kind the fixer may remove:
#   number | unit        "12 月", "2800 万元"
#   年/月/日/至 | number  "2031年 3", "3月至 2032"
#   Chinese | number+unit "投入 2800万元"   (a bare "附件 3" is NOT matched: it may be a reference, so it is only flagged)
#
# Every alternative needs a NUMBER next to the unit, and a unit must end a word: "12 月报", "3 元素" are words, not
# quantities, and "转至 3 号" / "每日 3 次" are not date ranges. A unit may be followed by a non-Chinese character
# or by a short connector (至 到 底 初 末 起 前 后 内 份 的). The gaps in "2032 年 3 月" are removed one pass at a time,
# so use compact_units() (it repeats until nothing changes) rather than a single sub().
UNIT = r"(?:年|月|日|个月|万元|亿元|元|万股|万|亿|%|％)"
UNIT_END = r"(?:(?![一-鿿])|(?=[至到底初末起前后内份的]))"
UNIT_SPACE_RE = re.compile(rf"(?<=\d) +(?={UNIT}{UNIT_END})"                       # 12 月   6500 万元
                           rf"|(?<=\d[年月日]) +(?=\d)"                              # 2031年 3
                           rf"|(?<=\d[年月日]至) +(?=\d)"                            # 3月至 2032
                           rf"|(?<=[一-鿿]) +(?=\d[\d,.]* *{UNIT}{UNIT_END})")       # 投入 2800万元


def compact_units(text: str) -> str:
    for _ in range(6):
        new = UNIT_SPACE_RE.sub("", text)
        if new == text:
            break
        text = new
    return text


def unit_space_count(text: str) -> int:
    return len(text) - len(compact_units(text))


class _Structure:
    """Table, section and caption helpers (mixed into Package below)."""

    def body(self):
        return self.document.find("w:body", NS)

    def blocks(self):
        """Top-level paragraphs and tables, in order."""
        return [c for c in self.body() if c.tag in (q("p"), q("tbl"))]

    def tables(self):
        return [t for t in self.document.iter(q("tbl")) if not any(a.tag == q("tc") for a in t.iterancestors())]

    def caption_kind(self, p) -> str | None:
        """'表' or '图' for a short numbered caption line outside tables, else None."""
        if p.tag != q("p") or self.in_table(p):
            return None
        text = self.text(p).strip()
        m = CAPTION_RE.match(text)
        if not m or len(text) > 80 or text[-1] in "。；！？.;!?":      # a sentence that ends is prose, not a caption
            return None
        return m.group(1)

    def keeps_with_next(self, p) -> bool:
        for el in [p.find("w:pPr/w:keepNext", NS)] + [s.find("w:pPr/w:keepNext", NS) for s in self.style_chain(self.style_id(p))]:
            if el is not None:
                return wval(el) not in ("0", "false", "off")
        return False

    def is_spacer(self, p) -> bool:
        """An empty body paragraph used only for vertical space: no text, picture, section break, bookmark or field."""
        if p.tag != q("p") or self.in_table(p) or self.text(p).strip():
            return False
        if self.has_drawing(p) or p.find("w:pPr/w:sectPr", NS) is not None:
            return False
        # `is None`, never truthiness: an lxml element with no children is "falsy", so any(iter(...)) misses a
        # childless <w:bookmarkStart/> and calls the paragraph a spacer.
        carriers = ("bookmarkStart", "bookmarkEnd", "fldChar", "instrText", "fldSimple", "br", "sym", "object",
                    "commentRangeStart", "commentRangeEnd", "commentReference", "footnoteReference", "endnoteReference",
                    "permStart", "permEnd")
        return next(p.iter(*[q(t) for t in carriers]), None) is None

    def section_of(self, el) -> dict:
        """Page size and margins (twips) of the section the element sits in: the next sectPr in document order."""
        top = el
        while top.getparent() is not None and top.getparent() is not self.body():
            top = top.getparent()
        sect = None
        for sib in top.itersiblings():
            ppr_sect = sib.find("w:pPr/w:sectPr", NS) if sib.tag == q("p") else None
            if ppr_sect is not None:
                sect = ppr_sect
                break
        if sect is None:
            sect = self.body().find("w:sectPr", NS)
        sz, mar = sect.find("w:pgSz", NS), sect.find("w:pgMar", NS)
        w, h = int(sz.get(q("w"))), int(sz.get(q("h")))
        left, right = int(mar.get(q("left"), 0)), int(mar.get(q("right"), 0))
        return {"w": w, "h": h, "landscape": sz.get(q("orient")) == "landscape" or w > h,
                "text_width": w - left - right, "sect": sect}

    # ----- captions
    def is_table(self, el) -> bool:
        return el is not None and el.tag == q("tbl")

    def is_figure(self, el) -> bool:
        return el is not None and el.tag == q("p") and self.role(el) == "figure"

    def caption_neighbours(self):
        """(caption, previous top-level block, next top-level block) for every numbered caption."""
        blocks = self.blocks()
        for i, b in enumerate(blocks):
            if b.tag == q("p") and self.role(b) == "caption":
                yield b, (blocks[i - 1] if i else None), (blocks[i + 1] if i + 1 < len(blocks) else None)

    def keepnext_targets(self):
        """Paragraphs that must carry keepNext so a caption cannot be separated from its table or figure:
        a table caption above its table, a figure caption above its figure, or the figure above its caption."""
        for cap, prev, nxt in self.caption_neighbours():
            kind = self.caption_kind(cap)
            if kind == "表" and self.is_table(nxt):
                yield cap
            elif kind == "图" and self.is_figure(nxt):
                yield cap
            elif kind == "图" and self.is_figure(prev):
                yield prev

    # ----- tables
    def rows(self, tbl):
        return tbl.findall("w:tr", NS)

    def grid(self, tbl) -> list[int]:
        return [int(g.get(q("w"))) for g in tbl.findall("w:tblGrid/w:gridCol", NS)]

    def row_has(self, tr, tag: str) -> bool:
        el = tr.find(f"w:trPr/w:{tag}", NS)
        return el is not None and wval(el) not in ("0", "false", "off")

    def first_row_looks_like_header(self, tbl) -> bool:
        """Every non-empty cell of the first row is bold: a safe signal that it is a header row."""
        cells = [c for c in self.rows(tbl)[0].findall("w:tc", NS) if "".join(t.text or "" for t in c.iter(q("t"))).strip()]
        if not cells:
            return False
        for c in cells:
            runs = [r for r in c.iter(q("r")) if any((t.text or "").strip() for t in r.iter(q("t")))]
            if not runs or not all(r.find("w:rPr/w:b", NS) is not None and wval(r.find("w:rPr/w:b", NS)) not in ("0", "false") for r in runs):
                return False
        return True

    def table_width_twips(self, tbl):
        """(twips, kind) of the preferred width; kind is 'dxa', 'pct' or 'auto'."""
        w = tbl.find("w:tblPr/w:tblW", NS)
        if w is None:
            return None, "auto"
        kind = w.get(q("type")) or "dxa"
        raw = (w.get(q("w")) or "0").strip()
        val = int(raw) if re.fullmatch(r"-?\d+", raw) else 0          # "100%" and other non-twip forms: not a dxa width
        return (val, kind) if kind == "dxa" and val > 0 else (None, "auto" if kind == "auto" else kind)



@dataclass
class Package(_Structure):
    path: Path
    entries: list = field(default_factory=list)          # (ZipInfo, bytes) in original order
    document: etree._Element = None
    styles: etree._Element = None
    _styles: dict = field(default_factory=dict)
    _default_sz: int = 21

    signed: bool = False

    @classmethod
    def open(cls, path) -> "Package":
        """Read a .docx. Raises DocxError (never a traceback) for anything that is not a sane, bounded package."""
        path = Path(path)
        pkg = cls(path=path)
        try:
            z = zipfile.ZipFile(path)
        except FileNotFoundError:
            raise DocxError(f"no such file: {path}")
        except (zipfile.BadZipFile, OSError) as exc:
            raise DocxError(f"not a valid .docx (zip) file: {path} ({exc})")
        with z:
            infos = z.infolist()
            names = [i.filename for i in infos]
            if len(infos) > MAX_MEMBERS:
                raise DocxError(f"too many members in the package ({len(infos)} > {MAX_MEMBERS}): refusing")
            dup = sorted({n for n in names if names.count(n) > 1})
            if dup:
                raise DocxError("duplicate zip member name(s): " + ", ".join(dup[:3]))
            if sum(i.file_size for i in infos) > MAX_UNCOMPRESSED:
                raise DocxError(f"package is too large when inflated (> {MAX_UNCOMPRESSED // 2**20} MB): refusing")
            for info in infos:
                pkg.entries.append((info, z.read(info.filename)))
        pkg.signed = any(n.startswith("_xmlsignatures/") for n in names)
        parts = {i.filename: d for i, d in pkg.entries}
        if "word/document.xml" not in parts:
            raise DocxError("word/document.xml is missing: this is not a Word document")
        pkg.document = parse_xml(parts["word/document.xml"], "word/document.xml")
        if "word/styles.xml" in parts:
            pkg.styles = parse_xml(parts["word/styles.xml"], "word/styles.xml")
            pkg._index_styles()
        return pkg

    # ---------------------------------------------------------------- styles
    def _index_styles(self) -> None:
        sz = self.styles.find("w:docDefaults/w:rPrDefault/w:rPr/w:sz", NS)
        if sz is not None:
            self._default_sz = int(wval(sz))
        self._ppr_default = self.styles.find("w:docDefaults/w:pPrDefault/w:pPr", NS)
        for s in self.styles.findall("w:style", NS):
            self._styles[s.get(q("styleId"))] = s

    def style_chain(self, style_id: str | None):
        """The style, then its basedOn ancestors; the default paragraph style when none is named."""
        if style_id is None:
            style_id = next((i for i, s in self._styles.items()
                             if s.get(q("type")) == "paragraph" and (s.get(q("default")) or "").lower() in ("1", "true", "on")),
                            None)
        seen = []
        while style_id and style_id in self._styles and style_id not in seen:
            seen.append(style_id)
            s = self._styles[style_id]
            yield s
            style_id = wval(s.find("w:basedOn", NS))

    def style_name(self, style_id: str | None) -> str:
        s = self._styles.get(style_id)
        return (wval(s.find("w:name", NS)) or "").lower() if s is not None else ""

    # ------------------------------------------------------------ paragraphs
    def paragraphs(self):
        return list(self.document.iter(q("p")))

    def style_id(self, p) -> str | None:
        return wval(p.find("w:pPr/w:pStyle", NS))

    def text(self, p) -> str:
        """The paragraph's text. A tab or line break inside a run is a separator, not nothing: without it two text
        pieces separated by a tab would be read as adjacent."""
        out = []
        for el in p.iter():
            if el.tag == q("t"):
                out.append(el.text or "")
            elif el.tag in (q("tab"), q("br"), q("cr")) and el.getparent() is not None and el.getparent().tag == q("r"):
                out.append("\t" if el.tag == q("tab") else "\n")
        return "".join(out)

    def in_table(self, p) -> bool:
        return any(a.tag == q("tc") for a in p.iterancestors())

    def has_drawing(self, p) -> bool:
        return p.find(".//w:drawing", NS) is not None or p.find(".//w:pict", NS) is not None

    def size_half_points(self, p) -> int:
        """The font size that governs the paragraph: the majority of its text by characters, else the
        paragraph mark, else the style chain, else the document default."""
        weights: dict[int, int] = {}
        for r in p.iter(q("r")):
            n = sum(len(t.text or "") for t in r.iter(q("t")))
            if not n:
                continue
            size = self._run_size(r, p)
            weights[size] = weights.get(size, 0) + n
        if weights:
            return max(weights, key=weights.get)
        mark = p.find("w:pPr/w:rPr/w:sz", NS)
        return int(wval(mark)) if mark is not None else self._style_size(p)

    def _run_size(self, r, p) -> int:
        """A run's size by Word's precedence: direct, then its character style, then the paragraph style, then the default."""
        sz = r.find("w:rPr/w:sz", NS)
        if sz is not None:
            return int(wval(sz))
        char_style = wval(r.find("w:rPr/w:rStyle", NS))
        if char_style is not None:
            for s in self.style_chain(char_style):
                sz = s.find("w:rPr/w:sz", NS)
                if sz is not None:
                    return int(wval(sz))
        return self._style_size(p)

    def _style_size(self, p) -> int:
        for s in self.style_chain(self.style_id(p)):
            sz = s.find("w:rPr/w:sz", NS)
            if sz is not None:
                return int(wval(sz))
        return self._default_sz

    def indent(self, p) -> dict:
        """Effective first-line indent: {'first_line': twips|None, 'chars': hundredths|None} (direct, then styles)."""
        direct = p.find("w:pPr/w:ind", NS)
        sources = [direct] + [s.find("w:pPr/w:ind", NS) for s in self.style_chain(self.style_id(p))]
        out = {"first_line": None, "chars": None}
        for ind in sources:
            if ind is None:
                continue
            if out["first_line"] is None and ind.get(q("firstLine")) is not None:
                out["first_line"] = int(ind.get(q("firstLine")))
            if out["chars"] is None and ind.get(q("firstLineChars")) is not None:
                out["chars"] = int(ind.get(q("firstLineChars")))
        return out

    def indent_in_chars(self, p) -> float | None:
        """First-line indent measured in characters of the paragraph's own font size; None when there is none."""
        ind = self.indent(p)
        if ind["chars"]:
            return ind["chars"] / 100
        if ind["first_line"]:
            return ind["first_line"] / (self.size_half_points(p) * 10)
        return None

    def spacing(self, p) -> dict:
        """Effective line spacing {'line': int|None, 'rule': 'auto'|'exact'|'atLeast'|None}. `line` and `lineRule`
        are inherited independently (direct, then the style chain, then the document's paragraph defaults)."""
        sources = ([p.find("w:pPr/w:spacing", NS)] + [s.find("w:pPr/w:spacing", NS) for s in self.style_chain(self.style_id(p))]
                   + [self._ppr_default.find("w:spacing", NS) if getattr(self, "_ppr_default", None) is not None else None])
        line = next((int(sp.get(q("line"))) for sp in sources if sp is not None and sp.get(q("line")) is not None), None)
        rule = next((sp.get(q("lineRule")) for sp in sources if sp is not None and sp.get(q("lineRule")) is not None), None)
        return {"line": line, "rule": (rule or "auto") if line is not None else None}

    def leaks_body_spacing(self, p) -> bool:
        """A fixed line pitch much taller than the text itself: the body's 28pt line spacing inherited by small text."""
        sp = self.spacing(p)
        return sp["rule"] == "exact" and sp["line"] is not None and sp["line"] > 1.3 * self.size_half_points(p) * 10

    # ------------------------------------------------------------------ roles
    def role(self, p) -> str:
        """cell | figure | blank | toc | heading | caption | list | centered | body (first match wins)."""
        if self.in_table(p):
            return "cell"
        text = self.text(p).strip()
        if self.has_drawing(p) and not text:
            return "figure"
        if not text:
            return "blank"
        name = self.style_name(self.style_id(p))
        if name.startswith("toc"):
            return "toc"
        if name.startswith("heading") or p.find("w:pPr/w:outlineLvl", NS) is not None:
            return "heading"
        if self.caption_kind(p):
            return "caption"
        if p.find("w:pPr/w:numPr", NS) is not None:
            return "list"
        if wval(p.find("w:pPr/w:jc", NS)) == "center":
            return "centered"
        return "body"

    def body_paragraphs(self):
        return [p for p in self.paragraphs() if self.role(p) == "body"]

    def paragraphs_with_role(self, role: str):
        return [p for p in self.paragraphs() if self.role(p) == role]

    def figure_needs_fix(self, p) -> bool:
        """A picture's paragraph must be single-spaced and unindented: exact spacing clips it, an indent shifts it."""
        sp = self.spacing(p)
        bad_spacing = sp["rule"] == "exact" or (sp["rule"] == "auto" and sp["line"] is not None and sp["line"] > 300)
        return bad_spacing or bool(self.indent(p)["first_line"] or self.indent(p)["chars"])

    def index_of(self, p) -> int:
        return self.paragraphs().index(p) + 1



TRACKED = (q("ins"), q("del"), q("moveFrom"), q("moveTo"))      # revisions: never edited

# ECMA-376 child order of the property elements the fixer writes into (CT_PPr, CT_TrPr).
PPR_SEQ = ("pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers pBdr shd tabs "
           "suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE autoSpaceDN bidi adjustRightInd "
           "snapToGrid spacing ind contextualSpacing mirrorIndents suppressOverlap jc textDirection textAlignment "
           "textboxTightWrap outlineLvl divId cnfStyle rPr sectPr pPrChange").split()
TRPR_SEQ = ("cnfStyle divId gridBefore gridAfter wBefore wAfter cantSplit trHeight tblHeader tblCellSpacing jc hidden "
            "ins del trPrChange").split()
SEQUENCES = {"pPr": PPR_SEQ, "trPr": TRPR_SEQ}
ROW_CONTENT_OK = {"tblPrEx", "trPr", "tc", "bookmarkStart", "bookmarkEnd", "commentRangeStart", "commentRangeEnd",
                  "proofErr", "permStart", "permEnd"}      # anything else in a w:tr (a content control, say) is unsupported


def insert_ordered(parent, child) -> None:
    """Insert `child` into a pPr/trPr at its place in the schema sequence (before the first sibling that must follow)."""
    seq = SEQUENCES[etree.QName(parent).localname]
    rank = seq.index(etree.QName(child).localname)
    for sib in parent:
        name = etree.QName(sib).localname if isinstance(sib.tag, str) else None
        if name in seq and seq.index(name) > rank:
            sib.addprevious(child)
            return
    parent.append(child)


def existing_ids(pkg: "Package") -> list[int]:
    """Every annotation-style id in every XML part of the package (bookmarks, comments, revisions in headers,
    footers, notes ...), tolerating the signed forms the integer type allows ("+1")."""
    found = []
    for info, data in pkg.entries:
        if info.filename.startswith("word/") and info.filename.endswith(".xml"):
            found += [int(m) for m in re.findall(rb'\b\w+:id="\s*\+?(\d+)\s*"', data)]
    return found


def protection_reason(pkg: "Package", p) -> str | None:
    """Why a paragraph must not be reformatted, or None. One policy for every fix."""
    for a in p.iterancestors():
        if a.tag in TRACKED:
            return "protected: inside a tracked change (revision)"
        if a.tag in (q("sdt"), q("fldSimple")):
            return "protected: inside a content control or simple field"
    ppr = p.find("w:pPr", NS)
    if ppr is not None:
        if ppr.find("w:pPrChange", NS) is not None:
            return "protected: has a pending formatting revision"
        mark = ppr.find("w:rPr", NS)
        if mark is not None and any(mark.find(f"w:{t}", NS) is not None for t in ("ins", "del", "moveFrom", "moveTo")):
            return "protected: its paragraph mark is a tracked change (revision)"
    return None


def row_protection_reason(tr) -> str | None:
    for a in tr.iterancestors():
        if a.tag in TRACKED or a.tag == q("sdt"):
            return "protected: inside a tracked change (revision) or content control"
    trpr = tr.find("w:trPr", NS)
    if trpr is not None and any(trpr.find(f"w:{t}", NS) is not None for t in ("ins", "del", "trPrChange")):
        return "protected: the row is a tracked insertion/deletion or has a pending formatting revision"
    if any(isinstance(c.tag, str) and etree.QName(c).localname not in ROW_CONTENT_OK for c in tr):
        return "unsupported: the row holds a content control or other wrapper"
    return None


def field_text_nodes(pkg: Package) -> set:
    """Every w:t between a field's begin and end (its code and its RESULT, which may span paragraphs, as a table of
    contents does). Word regenerates field results, so editing them is pointless and can break them."""
    depth, inside = 0, set()
    for el in pkg.document.iter():
        if el.tag == q("fldChar"):
            kind = el.get(q("fldCharType"))
            depth = depth + 1 if kind == "begin" else max(0, depth - 1) if kind == "end" else depth
        elif el.tag == q("t") and depth:
            inside.add(el)
    return inside


def editable_text_nodes(pkg: Package):
    """Every w:t the fixer may rewrite: text a person wrote. Not inside a tracked change, a content control, a field
    (code or result), and not in a table-of-contents paragraph. (Field codes are w:instrText, a different tag.)"""
    fields = field_text_nodes(pkg)
    protected_parents = TRACKED + (q("sdt"), q("fldSimple"))
    for p in pkg.paragraphs():
        if pkg.role(p) == "toc":
            continue
        for t in p.iter(q("t")):
            if t.text and t not in fields and not any(a.tag in protected_parents for a in t.iterancestors()):
                yield p, t


def snippet(text: str, n: int = 24) -> str:
    return re.sub(r"\s+", " ", text).strip()[:n]
