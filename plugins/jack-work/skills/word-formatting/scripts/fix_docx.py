#!/usr/bin/env python3
"""Apply the safe, allowlisted typesetting fixes to a COPY of a .docx.

    python fix_docx.py in.docx -o out.docx [--only indent,table-spacing,...] [--track] [--text] [--indent-missing] [--force]

The input is never modified and never overwritten (not through a hard link, a symlink or the change-log path
either). Every untouched package part is copied byte for byte; only word/document.xml is rewritten (and only when
something changed), and every change is logged to <out>.changes.json.

Not touched, and reported as skipped: paragraphs and rows that carry a pending revision or sit inside a tracked
change or content control; header/footer/footnote stories (only word/document.xml is read); signed packages.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wf_common import (NS, DocxError, Package, compact_units, editable_text_nodes, existing_ids,  # noqa: E402
                       insert_ordered, protection_reason, q, row_protection_reason, snippet)

REVISION_AUTHOR = "word-formatting"
OFF = ("0", "false", "off")


class Fixer:
    """Applies the fixes. With track=True every formatting change is also written as a Word format revision
    (w:pPrChange / w:trPrChange holding the OLD properties), so it shows up in the Review pane and can be
    accepted or rejected one by one."""

    def __init__(self, pkg: Package, track: bool = False):
        self.pkg = pkg
        self.track = track
        self.changes: list[dict] = []
        self._entry_keys: list = []       # (log entry, paragraph/row) so `tracked` is only claimed when a revision exists
        self._skipped: set = set()
        self._old_ppr: dict = {}          # paragraph -> its pPr children before the first change
        self._old_trpr: dict = {}         # row -> its trPr children before the first change
        self._next_id = max(existing_ids(pkg), default=0) + 1     # one id space: bookmarks, comments, revisions, all parts

    # -------------------------------------------------------------- logging
    def log(self, fix: str, where: dict, old, new, text: str = "", key=None):
        entry = {"fix": fix, **where, "old": old, "new": new}
        if text:
            entry["text"] = snippet(text)
        self.changes.append(entry)
        self._entry_keys.append((entry, key))

    def para_log(self, fix: str, p, old, new):
        self.log(fix, {"para": self.pkg.index_of(p)}, old, new, self.pkg.text(p), key=p)

    def skip(self, what: str, el, where: dict, reason: str):
        if el not in self._skipped:
            self._skipped.add(el)
            self.changes.append({"fix": "skipped", "what": what, **where, "reason": reason})

    def blocked(self, p, what: str) -> bool:
        reason = protection_reason(self.pkg, p)
        if reason:
            self.skip(what, p, {"para": self.pkg.index_of(p)}, reason)
        return reason is not None

    # ---------------------------------------------------------- revisions
    @staticmethod
    def _base_children(props, skip: tuple[str, ...]):
        return [copy.deepcopy(c) for c in (props if props is not None else [])
                if isinstance(c.tag, str) and etree.QName(c).localname not in skip]

    def _snapshot_ppr(self, p):
        if self.track and p not in self._old_ppr:
            self._old_ppr[p] = self._base_children(p.find("w:pPr", NS), ("rPr", "sectPr", "pPrChange"))

    def _snapshot_trpr(self, tr):
        if self.track and tr not in self._old_trpr:
            self._old_trpr[tr] = self._base_children(tr.find("w:trPr", NS), ("trPrChange", "ins", "del"))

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
        """Append the revision records, last in their pPr/trPr (the schema requires it), and only for properties
        that really changed. Entries are marked `tracked` only when their revision was written."""
        def same(a, b):
            return [etree.tostring(x, method="c14n") for x in a] == [etree.tostring(x, method="c14n") for x in b]

        written = set()
        for p, old in self._old_ppr.items():
            ppr = p.find("w:pPr", NS)
            if ppr is not None and not same(self._base_children(ppr, ("rPr", "sectPr", "pPrChange")), old):
                ppr.append(self._revision("pPrChange", "pPr", old))
                written.add(p)
        for tr, old in self._old_trpr.items():
            trpr = tr.find("w:trPr", NS)
            if trpr is not None and not same(self._base_children(trpr, ("trPrChange", "ins", "del")), old):
                trpr.append(self._revision("trPrChange", "trPr", old))
                written.add(tr)
        if self.track:
            for entry, key in self._entry_keys:
                if key in written:
                    entry["tracked"] = True

    # ------------------------------------------------------------- helpers
    def ensure(self, parent, tag: str):
        """Find or create child w:<tag>, creating it at its place in the schema sequence."""
        el = parent.find(f"w:{tag}", NS)
        if el is None:
            el = etree.Element(q(tag))
            insert_ordered(parent, el)
        return el

    def ensure_on(self, parent, tag: str):
        """An on/off property switched ON: created if missing, and an explicit off value (val=0/false/off) cleared."""
        el = self.ensure(parent, tag)
        if el.get(q("val")) is not None and el.get(q("val")).lower() in OFF:
            del el.attrib[q("val")]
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

    def trpr(self, tr):
        """The row's w:trPr, created at the start of the row (after an optional w:tblPrEx) when missing."""
        self._snapshot_trpr(tr)
        el = tr.find("w:trPr", NS)
        if el is None:
            el = etree.Element(q("trPr"))
            first = tr[0] if len(tr) else None
            tr.insert(1 if first is not None and first.tag == q("tblPrEx") else 0, el)
        return el

    # ---------------------------------------------------------------- fixes
    def fix_indent(self):
        for p in self.pkg.body_paragraphs():
            chars = self.pkg.indent_in_chars(p)
            if chars is None or abs(chars - 2.0) <= 0.05 or self.blocked(p, "indent"):
                continue
            old, new = self.set_two_char_indent(p)
            self.para_log("indent", p, old, new)

    def set_two_char_indent(self, p):
        """Two characters of the paragraph's own font size, written in twips (see references/rules.md for why not
        firstLineChars)."""
        target = str(2 * self.pkg.size_half_points(p) * 10)
        ind = self.ensure(self.ppr(p), "ind")
        old = ind.get(q("firstLine"))
        for a in ("firstLineChars", "hanging", "hangingChars"):
            ind.attrib.pop(q(a), None)
        ind.set(q("firstLine"), target)
        if self.pkg.indent(p)["chars"]:                    # a style still says "N characters", and that overrides twips
            ind.set(q("firstLineChars"), "0")
        return old, target

    def fix_indent_missing(self):
        """Opt-in: body paragraphs without any indent, in a document where most body paragraphs have one."""
        body = self.pkg.body_paragraphs()
        missing = [p for p in body if self.pkg.indent_in_chars(p) is None]
        if not missing or (len(body) - len(missing)) / len(body) < 0.6:
            return
        for p in missing:
            if self.blocked(p, "indent-missing"):
                continue
            old, new = self.set_two_char_indent(p)
            self.para_log("indent-missing", p, old, new)

    def fix_text_spaces(self):
        """Opt-in: drop the space inside date/quantity phrases ("2031年 3 月" -> "2031年3月"), one text node at a
        time. Tracked changes are revisions and are never edited; field codes are w:instrText, a different element."""
        for p, t in editable_text_nodes(self.pkg):
            new = compact_units(t.text)
            if new != t.text:
                self.log("text-spaces", {"para": self.pkg.index_of(p)}, t.text, new)
                t.text = new

    def single_space(self, p, *, zero_before_after: bool):
        ppr = self.ppr(p)
        sp = self.ensure(ppr, "spacing")
        for a in ("lineRule", "line", "beforeLines", "afterLines", "beforeAutospacing", "afterAutospacing"):
            sp.attrib.pop(q(a), None)
        if zero_before_after:
            sp.set(q("before"), "0")
            sp.set(q("after"), "0")
        sp.set(q("line"), "240")
        sp.set(q("lineRule"), "auto")
        return ppr

    def drop_first_line(self, p):
        """Remove the paragraph's own first-line indent. If a style would still supply one, say zero explicitly."""
        ind = p.find("w:pPr/w:ind", NS)
        inherited = any(s.find("w:pPr/w:ind", NS) is not None and
                        (s.find("w:pPr/w:ind", NS).get(q("firstLine")) not in (None, "0") or
                         s.find("w:pPr/w:ind", NS).get(q("firstLineChars")) not in (None, "0"))
                        for s in self.pkg.style_chain(self.pkg.style_id(p)))
        if ind is None and not inherited:
            return
        self._snapshot_ppr(p)
        if ind is None:
            ind = self.ensure(self.ppr(p), "ind")
        for a in ("firstLine", "firstLineChars", "hanging", "hangingChars"):
            ind.attrib.pop(q(a), None)
        if inherited:
            ind.set(q("firstLine"), "0")
            ind.set(q("firstLineChars"), "0")
        elif not ind.attrib:
            ind.getparent().remove(ind)

    def fix_table_spacing(self):
        for p in self.pkg.paragraphs_with_role("cell"):
            leaks = self.pkg.leaks_body_spacing(p)
            ind = self.pkg.indent(p)
            has_indent = bool(ind["first_line"] or ind["chars"])
            if not (leaks or has_indent) or self.blocked(p, "table-spacing"):
                continue
            if leaks:
                old = self.pkg.spacing(p)
                ppr = self.single_space(p, zero_before_after=True)
                self.ensure(ppr, "snapToGrid").set(q("val"), "0")
                self.para_log("table-spacing", p, f"{old['line']} {old['rule']}", "240 auto")
            if has_indent:
                self.drop_first_line(p)
                self.para_log("table-indent", p, str(ind["first_line"] or ind["chars"]), None)

    def fix_figure_paragraph(self):
        for p in self.pkg.paragraphs_with_role("figure"):
            if not self.pkg.figure_needs_fix(p) or self.blocked(p, "figure-paragraph"):
                continue
            old = self.pkg.spacing(p)
            self.drop_first_line(p)
            self.single_space(p, zero_before_after=False)
            self.para_log("figure-paragraph", p, f"{old['line']} {old['rule']}", "240 auto")

    def fix_table_rows(self):
        """Rows may not split across pages; a header-like first row repeats on every page."""
        for ti, tbl in enumerate(self.pkg.tables(), 1):
            rows = self.pkg.rows(tbl)
            for ri, tr in enumerate(rows, 1):
                where = {"table": ti, "row": ri}
                reason = row_protection_reason(tr)
                if reason:
                    if not self.pkg.row_has(tr, "cantSplit"):
                        self.skip("table-row-split", tr, where, reason)
                    continue
                if not self.pkg.row_has(tr, "cantSplit"):
                    self.ensure_on(self.trpr(tr), "cantSplit")
                    self.log("table-row-split", where, "row may split", "cantSplit", key=tr)
            first = rows[0] if rows else None
            if (first is not None and len(rows) >= 2 and not row_protection_reason(first)
                    and not self.pkg.row_has(first, "tblHeader") and self.pkg.first_row_looks_like_header(tbl)):
                self.ensure_on(self.trpr(first), "tblHeader")
                self.log("table-header-row", {"table": ti, "row": 1}, "header does not repeat", "tblHeader", key=first)

    def fix_caption_keepnext(self):
        for p in self.pkg.keepnext_targets():
            if self.pkg.keeps_with_next(p) or self.blocked(p, "caption-keepnext"):
                continue
            self.ensure_on(self.ppr(p), "keepNext")
            self.para_log("caption-keepnext", p, "may separate from its table/figure", "keepNext")


FIXES = {"indent": Fixer.fix_indent, "table-spacing": Fixer.fix_table_spacing,
         "figure-paragraph": Fixer.fix_figure_paragraph, "table-rows": Fixer.fix_table_rows,
         "caption-keepnext": Fixer.fix_caption_keepnext,
         "indent-missing": Fixer.fix_indent_missing, "text-spaces": Fixer.fix_text_spaces}
OPT_IN = {"indent-missing": "--indent-missing", "text-spaces": "--text"}      # change content or add formatting: ask first


def guard_destinations(src: Path, targets: list[Path], force: bool) -> None:
    """Refuse before anything is written: never an alias of the input (same path, hard link, symlink), never an
    existing file unless --force, and never through a symlink (even with --force)."""
    for t in targets:
        if t.is_symlink():
            raise DocxError(f"{t} is a symlink: refusing to write through it")
        if not t.parent.is_dir():
            raise DocxError(f"directory does not exist: {t.parent}")
        if t.exists():
            if src.exists() and os.path.samefile(src, t):
                raise DocxError(f"{t} is the input file (or a link to it): refusing to overwrite the input")
            if not force:
                raise DocxError(f"{t} exists: choose another -o, or pass --force to replace it")


def write_copy(pkg: Package, dest: Path, rewrite: bool) -> None:
    """Every package part is copied byte for byte; only word/document.xml is re-serialised, and only when something
    changed (a no-op keeps the original bytes, with their character references, CDATA and declaration)."""
    with zipfile.ZipFile(dest, "w") as z:
        for info, data in pkg.entries:
            if rewrite and info.filename == "word/document.xml":
                data = etree.tostring(pkg.document, xml_declaration=True, encoding="UTF-8", standalone=True)
            z.writestr(info, data, compress_type=info.compress_type)


def publish(pkg: Package, out: Path, log: Path, changes: list, rewrite: bool) -> None:
    """Stage both files next to their destinations, then rename them into place, so a failure leaves neither a
    half-written document nor a document without its log."""
    tmp_doc, tmp_log = out.with_name(f".{out.name}.tmp"), log.with_name(f".{log.name}.tmp")
    try:
        write_copy(pkg, tmp_doc, rewrite)
        tmp_log.write_text(json.dumps(changes, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp_doc, out)
        os.replace(tmp_log, log)
    finally:
        for t in (tmp_doc, tmp_log):
            if t.exists():
                t.unlink()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("docx")
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--only", help="comma-separated fixes to run instead of the defaults: " + ",".join(FIXES))
    ap.add_argument("--track", action="store_true",
                    help="record formatting changes as Word revisions (pPrChange/trPrChange) so they can be reviewed, "
                         "accepted or rejected in Word; cannot be combined with --text")
    ap.add_argument("--force", action="store_true",
                    help="replace an existing output (never the input, never through a symlink)")
    ap.add_argument("--text", action="store_true",
                    help="also remove the space inside date/quantity phrases (opt-in: it edits wording)")
    ap.add_argument("--indent-missing", action="store_true",
                    help="also indent body paragraphs that have none, when most body paragraphs are indented (opt-in)")
    args = ap.parse_args(argv)
    src = Path(os.path.abspath(args.docx))
    out = Path(os.path.abspath(args.output))                 # not resolve(): a symlinked -o must stay visible
    log = out.with_name(out.name + ".changes.json")
    base = [w.strip() for w in args.only.split(",") if w.strip()] if args.only else [n for n in FIXES if n not in OPT_IN]
    extra = [n for n, flag in OPT_IN.items() if getattr(args, flag.lstrip("-").replace("-", "_")) and n not in base]
    wanted = base + extra                                    # the opt-in flags always count, with or without --only
    unknown = [w for w in wanted if w not in FIXES]
    if unknown:
        print("unknown fix: " + ", ".join(unknown), file=sys.stderr)
        return 2
    if args.track and "text-spaces" in wanted:
        print("--track cannot record text edits (--text) yet: run them untracked, or drop --text", file=sys.stderr)
        return 2
    try:
        guard_destinations(src, [out, log], args.force)
        pkg = Package.open(src)
        if pkg.signed:
            raise DocxError("this package is digitally signed: editing it would invalidate the signature (audit only)")
        fixer = Fixer(pkg, track=args.track)
        for name in wanted:
            FIXES[name](fixer)
        fixer.finalize_revisions()
        edits = [c for c in fixer.changes if c["fix"] != "skipped"]
        publish(pkg, out, log, fixer.changes, rewrite=bool(edits))
    except DocxError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    skipped = len(fixer.changes) - len(edits)
    mode = "tracked as Word revisions" if args.track else "applied"
    note = f", {skipped} skipped (see the log)" if skipped else ""
    print(f"wrote {out} ({len(edits)} change(s) {mode}{note}); log: {log}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
