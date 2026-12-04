#!/usr/bin/env python3
"""Apply the safe, allowlisted typesetting fixes to a COPY of a .docx.

    python fix_docx.py in.docx -o out.docx [--only indent,table-spacing,...] [--track]

The input is never modified and never overwritten. Every untouched package part is copied byte for byte;
only word/document.xml is rewritten, and every change is logged to <out>.changes.json.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wf_common import NS, UNIT_SPACE_RE, Package, editable_text_nodes, q, snippet  # noqa: E402


REVISION_AUTHOR = "word-formatting"


class Fixer:
    """Applies the fixes. With track=True every formatting change is also written as a Word format revision
    (w:pPrChange / w:trPrChange holding the OLD properties), so it shows up in the Review pane and can be
    accepted or rejected one by one."""

    def __init__(self, pkg: Package, track: bool = False):
        self.pkg = pkg
        self.track = track
        self.changes: list[dict] = []
        self._old_ppr: dict = {}          # paragraph -> its pPr children before the first change
        self._old_trpr: dict = {}         # row -> its trPr children before the first change
        ids = [int(v) for el in pkg.document.iter() for k, v in el.attrib.items() if k == q("id") and v.isdigit()]
        self._next_id = max(ids, default=0) + 1          # revision ids share one id space with comments, bookmarks

    def log(self, fix: str, para: int, old, new, text: str = ""):
        entry = {"fix": fix, "para": para, "old": old, "new": new, "text": snippet(text)}
        if self.track:
            entry["tracked"] = True
        self.changes.append(entry)

    # ---------------------------------------------------------- revisions
    @staticmethod
    def _base_children(props, skip: tuple[str, ...]):
        return [copy.deepcopy(c) for c in (props if props is not None else []) if etree.QName(c).localname not in skip]

    def _snapshot_ppr(self, p):
        if self.track and p not in self._old_ppr:
            self._old_ppr[p] = self._base_children(p.find("w:pPr", NS), ("rPr", "sectPr", "pPrChange"))

    def _snapshot_trpr(self, tr):
        if self.track and tr not in self._old_trpr:
            self._old_trpr[tr] = self._base_children(tr.find("w:trPr", NS), ("trPrChange",))

    def _revision(self, tag: str, inner_tag: str, old_children):
        rev = etree.Element(q(tag))
        rev.set(q("id"), str(self._next_id))
        self._next_id += 1
        rev.set(q("author"), REVISION_AUTHOR)
        rev.set(q("date"), datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        inner = etree.SubElement(rev, q(inner_tag))
        for c in old_children:
            inner.append(c)
        return rev

    def finalize_revisions(self):
        """Append the revision records, last in their pPr/trPr (the schema requires it). Skip anything whose
        properties ended up unchanged."""
        def same(a, b):
            return [etree.tostring(x, method="c14n") for x in a] == [etree.tostring(x, method="c14n") for x in b]

        for p, old in self._old_ppr.items():
            ppr = p.find("w:pPr", NS)
            if ppr is not None and not same(self._base_children(ppr, ("rPr", "sectPr", "pPrChange")), old):
                ppr.append(self._revision("pPrChange", "pPr", old))
        for tr, old in self._old_trpr.items():
            trpr = tr.find("w:trPr", NS)
            if trpr is not None and not same(self._base_children(trpr, ("trPrChange",)), old):
                trpr.append(self._revision("trPrChange", "trPr", old))

    # ------------------------------------------------------------- helpers
    def ensure(self, parent, tag: str, before: tuple[str, ...] = ()):
        """Find or create child w:<tag>; created children are inserted ahead of the given siblings (schema order)."""
        el = parent.find(f"w:{tag}", NS)
        if el is None:
            el = etree.SubElement(parent, q(tag))
            for name in before:
                sib = parent.find(f"w:{name}", NS)
                if sib is not None:
                    sib.addprevious(el)
                    break
        return el

    def ppr(self, p):
        """The paragraph's pPr (created when missing). Every change goes through here, so this is where the
        pre-change state is recorded for tracking."""
        self._snapshot_ppr(p)
        ppr = p.find("w:pPr", NS)
        if ppr is None:
            ppr = etree.Element(q("pPr"))
            p.insert(0, ppr)
        return ppr

    # ---------------------------------------------------------------- fixes
    def fix_indent(self):
        for p in self.pkg.body_paragraphs():
            chars = self.pkg.indent_in_chars(p)
            if chars is None or abs(chars - 2.0) <= 0.05:
                continue
            old, new = self.set_two_char_indent(p)
            self.log("indent", self.pkg.index_of(p), old, new, self.pkg.text(p))

    def set_two_char_indent(self, p):
        """Two characters of the paragraph's own font size, written in twips (see references/rules.md for why not
        firstLineChars)."""
        target = str(2 * self.pkg.size_half_points(p) * 10)
        ind = self.ensure(self.ppr(p), "ind", before=("contextualSpacing", "mirrorIndents", "suppressOverlap", "jc",
                                                       "textDirection", "textAlignment", "outlineLvl", "rPr"))
        old = ind.get(q("firstLine"))
        for a in ("firstLineChars", "hanging", "hangingChars"):
            ind.attrib.pop(q(a), None)
        ind.set(q("firstLine"), target)
        return old, target

    def fix_indent_missing(self):
        """Opt-in: body paragraphs without any indent, in a document where most body paragraphs have one."""
        body = self.pkg.body_paragraphs()
        missing = [p for p in body if self.pkg.indent_in_chars(p) is None]
        if not missing or (len(body) - len(missing)) / len(body) < 0.6:
            return
        for p in missing:
            old, new = self.set_two_char_indent(p)
            self.log("indent-missing", self.pkg.index_of(p), old, new, self.pkg.text(p))

    def fix_text_spaces(self):
        """Opt-in: drop the space inside date/quantity phrases ("2026年 12 月" -> "2026年12月"), one text node at a
        time. Tracked changes are revisions and are never edited; field codes are w:instrText, a different element."""
        for p, t in editable_text_nodes(self.pkg):
            new = UNIT_SPACE_RE.sub("", t.text)
            if new != t.text:
                self.log("text-spaces", self.pkg.index_of(p), t.text, new)
                t.text = new


    # ppr children that come AFTER w:spacing / w:snapToGrid in the schema sequence
    AFTER_SPACING = ("ind", "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc", "textDirection",
                     "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr", "pPrChange")

    def single_space(self, p, *, zero_before_after: bool):
        ppr = self.ppr(p)
        sp = self.ensure(ppr, "spacing", before=self.AFTER_SPACING)
        for a in ("lineRule", "line", "beforeLines", "afterLines", "beforeAutospacing", "afterAutospacing"):
            sp.attrib.pop(q(a), None)
        if zero_before_after:
            sp.set(q("before"), "0")
            sp.set(q("after"), "0")
        sp.set(q("line"), "240")
        sp.set(q("lineRule"), "auto")
        return ppr

    def drop_first_line(self, p):
        ind = p.find("w:pPr/w:ind", NS)
        if ind is None:
            return
        self._snapshot_ppr(p)
        for a in ("firstLine", "firstLineChars", "hanging", "hangingChars"):
            ind.attrib.pop(q(a), None)
        if not ind.attrib:
            ind.getparent().remove(ind)

    def fix_table_spacing(self):
        for p in self.pkg.paragraphs_with_role("cell"):
            n = self.pkg.index_of(p)
            if self.pkg.leaks_body_spacing(p):
                old = self.pkg.spacing(p)
                ppr = self.single_space(p, zero_before_after=True)
                snap = self.ensure(ppr, "snapToGrid", before=("spacing",) + self.AFTER_SPACING)
                snap.set(q("val"), "0")
                self.log("table-spacing", n, f"{old['line']} {old['rule']}", "240 auto", self.pkg.text(p))
            ind = self.pkg.indent(p)
            if ind["first_line"] or ind["chars"]:
                self.drop_first_line(p)
                self.log("table-indent", n, str(ind["first_line"] or ind["chars"]), None, self.pkg.text(p))

    def fix_figure_paragraph(self):
        for p in self.pkg.paragraphs_with_role("figure"):
            if not self.pkg.figure_needs_fix(p):
                continue
            old = self.pkg.spacing(p)
            self.drop_first_line(p)
            self.single_space(p, zero_before_after=False)
            self.log("figure-paragraph", self.pkg.index_of(p), f"{old['line']} {old['rule']}", "240 auto")


    def trpr(self, tr):
        """The row's w:trPr, created before the first cell when missing (after an optional w:tblPrEx)."""
        self._snapshot_trpr(tr)
        el = tr.find("w:trPr", NS)
        if el is None:
            el = etree.Element(q("trPr"))
            first_cell = tr.find("w:tc", NS)
            first_cell.addprevious(el)
        return el

    def fix_table_rows(self):
        """Rows may not split across pages; a header-like first row repeats on every page."""
        for ti, tbl in enumerate(self.pkg.tables(), 1):
            rows = self.pkg.rows(tbl)
            for ri, tr in enumerate(rows):
                if not self.pkg.row_has(tr, "cantSplit"):
                    pr = self.trpr(tr)
                    self.ensure(pr, "cantSplit", before=("trHeight", "tblHeader", "tblCellSpacing", "jc", "hidden"))
                    self.log("table-row-split", ti, f"row {ri + 1} may split", "cantSplit")
            if len(rows) >= 2 and not self.pkg.row_has(rows[0], "tblHeader") and self.pkg.first_row_looks_like_header(tbl):
                pr = self.trpr(rows[0])
                self.ensure(pr, "tblHeader", before=("tblCellSpacing", "jc", "hidden"))
                self.log("table-header-row", ti, "header does not repeat", "tblHeader")

    def fix_caption_keepnext(self):
        for p in self.pkg.keepnext_targets():
            if self.pkg.keeps_with_next(p):
                continue
            ppr = self.ppr(p)
            kn = etree.Element(q("keepNext"))
            style = ppr.find("w:pStyle", NS)
            if style is not None:
                style.addnext(kn)
            else:
                ppr.insert(0, kn)
            self.log("caption-keepnext", self.pkg.index_of(p), "may separate from its table/figure", "keepNext",
                     self.pkg.text(p))


FIXES = {"indent": Fixer.fix_indent, "table-spacing": Fixer.fix_table_spacing,
         "figure-paragraph": Fixer.fix_figure_paragraph, "table-rows": Fixer.fix_table_rows,
         "caption-keepnext": Fixer.fix_caption_keepnext,
         "indent-missing": Fixer.fix_indent_missing, "text-spaces": Fixer.fix_text_spaces}
OPT_IN = {"indent-missing": "--indent-missing", "text-spaces": "--text"}      # change content or add formatting: ask first


def write_copy(pkg: Package, out: Path) -> None:
    with zipfile.ZipFile(out, "w") as z:
        for info, data in pkg.entries:
            if info.filename == "word/document.xml":
                data = etree.tostring(pkg.document, xml_declaration=True, encoding="UTF-8", standalone=True)
            z.writestr(info, data, compress_type=info.compress_type)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("docx")
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--only", help="comma-separated fixes to run instead of the defaults: " + ",".join(FIXES))
    ap.add_argument("--track", action="store_true",
                    help="record formatting changes as Word revisions (pPrChange/trPrChange) so they can be reviewed, "
                         "accepted or rejected in Word; cannot be combined with --text")
    ap.add_argument("--text", action="store_true",
                    help="also remove the space inside date/quantity phrases (opt-in: it edits wording)")
    ap.add_argument("--indent-missing", action="store_true",
                    help="also indent body paragraphs that have none, when most body paragraphs are indented (opt-in)")
    args = ap.parse_args(argv)
    src, out = Path(args.docx).resolve(), Path(args.output).resolve()
    if src == out:
        print("refusing to overwrite the input: choose a different -o", file=sys.stderr)
        return 2
    if args.only:
        wanted = args.only.split(",")
    else:
        wanted = [n for n in FIXES if n not in OPT_IN]
        wanted += [n for n, flag in OPT_IN.items() if getattr(args, flag.lstrip("-").replace("-", "_"))]
    unknown = [w for w in wanted if w not in FIXES]
    if unknown:
        print("unknown fix: " + ", ".join(unknown), file=sys.stderr)
        return 2
    if args.track and "text-spaces" in wanted:
        print("--track cannot record text edits (--text) yet: run them untracked, or drop --text", file=sys.stderr)
        return 2
    pkg = Package.open(src)
    fixer = Fixer(pkg, track=args.track)
    for name in wanted:
        FIXES[name](fixer)
    fixer.finalize_revisions()
    write_copy(pkg, out)
    Path(str(out) + ".changes.json").write_text(json.dumps(fixer.changes, ensure_ascii=False, indent=2), encoding="utf-8")
    mode = "tracked as Word revisions" if args.track else "applied"
    print(f"wrote {out} ({len(fixer.changes)} change(s) {mode}); log: {out}.changes.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
