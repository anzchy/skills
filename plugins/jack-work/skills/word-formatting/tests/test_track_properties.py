"""Seam: the two properties that make `--track` trustworthy, on a document that ALREADY contains other people's
revisions and unsupported rows:

  accepting only OUR revisions   == the untracked fix
  rejecting only OUR revisions   == the original

Other authors' revisions must survive both operations untouched, and be left alone by the fixer.
"""
from __future__ import annotations

import copy

from lxml import etree

from conftest import figure, para, part, run, run_script, schema_violations, table

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
q = lambda t: "{%s}%s" % (W, t)
OURS = "word-formatting"

THEIRS_P = ('<w:p><w:pPr><w:ind w:firstLine="480"/><w:pPrChange w:id="5" w:author="alice" w:date="2026-01-01T00:00:00Z">'
            '<w:pPr/></w:pPrChange></w:pPr><w:r><w:rPr><w:sz w:val="32"/></w:rPr><w:t>别人已有修订的段落。</w:t></w:r></w:p>')
THEIRS_ROW = ('<w:tbl><w:tblPr/><w:tblGrid><w:gridCol w:w="4000"/></w:tblGrid><w:tr><w:trPr>'
              '<w:ins w:id="8" w:author="alice" w:date="2026-01-01T00:00:00Z"/></w:trPr><w:tc><w:tcPr/>'
              '<w:p><w:r><w:t>别人插入的行</w:t></w:r></w:p></w:tc></w:tr></w:tbl>')
CAPTION = '<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:t>表1  口径</w:t></w:r></w:p>'
SINK = (para("按测算，共13个月。") + THEIRS_P + CAPTION + table([["月份", "流入"], ["2031.03", "0.0"]])
        + THEIRS_ROW + figure(first_line=482, line=720))


def root(path):
    return etree.fromstring(part(path).encode("utf-8"))


def c14n(el) -> bytes:
    return etree.tostring(el, method="c14n")


def drop_empty_props(tree):
    for tag in ("pPr", "trPr"):
        for el in list(tree.iter(q(tag))):
            if len(el) == 0:
                el.getparent().remove(el)
    return tree


def accept_ours(tree):
    for tag in ("pPrChange", "trPrChange"):
        for rev in list(tree.iter(q(tag))):
            if rev.get(q("author")) == OURS:
                rev.getparent().remove(rev)
    return tree


def reject_ours(tree):
    for tag, inner in (("pPrChange", "pPr"), ("trPrChange", "trPr")):
        for rev in list(tree.iter(q(tag))):
            if rev.get(q("author")) != OURS:
                continue
            props = rev.getparent()
            keep = [c for c in props if c.tag in (q("rPr"), q("sectPr"))] if tag == "pPrChange" else []
            others = [c for c in props if c.tag in (q("ins"), q("del"))] if tag == "trPrChange" else []
            old = list(copy.deepcopy(rev.find(q(inner))))
            for c in list(props):
                props.remove(c)
            for c in old + keep + others:
                props.append(c)
    return tree


def run_pair(tmp_docx, tmp_path):
    src = tmp_docx(SINK)
    plain, tracked = tmp_path / "plain.docx", tmp_path / "tracked.docx"
    assert run_script("fix_docx.py", src, "-o", plain).returncode == 0
    assert run_script("fix_docx.py", src, "-o", tracked, "--track").returncode == 0
    return src, plain, tracked


def test_accepting_only_our_revisions_equals_the_untracked_fix(tmp_docx, tmp_path):
    _, plain, tracked = run_pair(tmp_docx, tmp_path)

    assert c14n(accept_ours(root(tracked))) == c14n(root(plain))


def test_rejecting_only_our_revisions_restores_the_original(tmp_docx, tmp_path):
    src, _, tracked = run_pair(tmp_docx, tmp_path)

    restored = drop_empty_props(reject_ours(root(tracked)))

    assert c14n(restored) == c14n(drop_empty_props(root(src)))


def test_the_other_authors_revisions_are_still_there_unchanged(tmp_docx, tmp_path):
    src, _, tracked = run_pair(tmp_docx, tmp_path)

    theirs = lambda tree: [c14n(r) for r in tree.iter(q("pPrChange"), q("trPrChange"), q("ins")) if r.get(q("author")) == "alice"]

    assert theirs(root(tracked)) == theirs(root(src)) and len(theirs(root(src))) == 2


def test_the_tracked_output_is_schema_valid_and_every_revision_of_ours_is_real(tmp_docx, tmp_path):
    _, _, tracked = run_pair(tmp_docx, tmp_path)

    mine = [r for r in root(tracked).iter(q("pPrChange"), q("trPrChange")) if r.get(q("author")) == OURS]
    assert schema_violations(tracked) == []
    assert mine and all(r.getparent()[-1] is r for r in mine)
    # no revision of ours is a no-op: each one's recorded old state differs from the new state
    for rev in mine:
        props = rev.getparent()
        now = [c14n(c) for c in props if c is not rev and c.tag not in (q("rPr"), q("sectPr"))]
        old = [c14n(c) for c in rev[0]]
        assert now != old
