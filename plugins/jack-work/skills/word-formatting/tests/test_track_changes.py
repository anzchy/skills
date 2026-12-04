"""Seam: `fix_docx.py --track` writes the same fixes as Word format revisions (w:pPrChange / w:trPrChange), so a
reader can review them in Word's Review pane and accept or reject each one.

Properties that make that safe:
  * accept-all  == the untracked fix (same formatting, revisions removed)
  * reject-all  == the original (each revision records the old properties)
  * the revision element is the LAST child of its pPr / trPr (the schema requires it)
"""
from __future__ import annotations

import json

from lxml import etree

from conftest import W_NS, figure, para, part, run_script, table

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}
q = lambda t: "{%s}%s" % (W, t)

BODY = (para("按测算，共13个月，经营现金流入预计10,573.5万元。") + para("第二段。")
        + table([["月份", "流入"], ["2026.12", "0.0"]]) + figure(first_line=482, line=720))


def root(path):
    return etree.fromstring(part(path).encode("utf-8"))


def strip_revisions(el):
    for tag in ("pPrChange", "trPrChange"):
        for rev in el.iter(q(tag)):
            rev.getparent().remove(rev)
    return el


def canonical(el) -> str:
    return etree.tostring(el, method="c14n").decode("utf-8")


def test_formatting_changes_are_recorded_as_revisions_with_the_old_properties(tmp_docx, tmp_path):
    out = tmp_path / "out.docx"

    res = run_script("fix_docx.py", tmp_docx(BODY), "-o", out, "--track")

    assert res.returncode == 0, res.stderr
    first = root(out).find(".//w:p", NS)
    new_ind = first.find("w:pPr/w:ind", NS)
    old_ind = first.find("w:pPr/w:pPrChange/w:pPr/w:ind", NS)
    assert new_ind.get(q("firstLine")) == "640"
    assert old_ind.get(q("firstLine")) == "480", "the revision keeps the value it replaced"


def test_every_revision_has_an_author_a_date_and_a_unique_id(tmp_docx, tmp_path):
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", tmp_docx(BODY), "-o", out, "--track")

    revs = list(root(out).iter(q("pPrChange"), q("trPrChange")))
    ids = [r.get(q("id")) for r in revs]
    assert revs and len(set(ids)) == len(ids)
    assert all(r.get(q("author")) == "word-formatting" and r.get(q("date")).endswith("Z") for r in revs)


def test_the_revision_is_the_last_child_of_its_property_element(tmp_docx, tmp_path):
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", tmp_docx(BODY), "-o", out, "--track")

    for tag, parent in (("pPrChange", "pPr"), ("trPrChange", "trPr")):
        for rev in root(out).iter(q(tag)):
            assert rev.getparent().tag == q(parent) and rev.getparent()[-1] is rev


def test_accepting_every_revision_gives_exactly_the_untracked_result(tmp_docx, tmp_path):
    src = tmp_docx(BODY)
    plain, tracked = tmp_path / "plain.docx", tmp_path / "tracked.docx"

    run_script("fix_docx.py", src, "-o", plain)
    run_script("fix_docx.py", src, "-o", tracked, "--track")

    assert canonical(strip_revisions(root(tracked))) == canonical(root(plain))


def test_rejecting_a_revision_restores_the_original_formatting(tmp_docx, tmp_path):
    src = tmp_docx(BODY)
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", src, "-o", out, "--track")

    original, tracked = root(src), root(out)
    for p_old, p_new in zip(original.iter(q("p")), tracked.iter(q("p"))):
        change = p_new.find("w:pPr/w:pPrChange", NS)
        if change is None:
            continue
        old = p_old.find("w:pPr", NS)
        restored = change.find("w:pPr", NS)
        base = [c for c in (old if old is not None else []) if c.tag not in (q("rPr"), q("sectPr"))]
        assert [canonical(c) for c in restored] == [canonical(c) for c in base]


def test_row_changes_are_tracked_too(tmp_docx, tmp_path):
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", tmp_docx(BODY), "-o", out, "--track")

    row = root(out).find(".//w:tr", NS)
    assert row.find("w:trPr/w:cantSplit", NS) is not None
    assert row.find("w:trPr/w:trPrChange/w:trPr", NS) is not None          # the old state: no cantSplit


def test_without_track_there_are_no_revisions(tmp_docx, tmp_path):
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", tmp_docx(BODY), "-o", out)

    assert "PrChange" not in part(out)


def test_untouched_paragraphs_get_no_revision(tmp_docx, tmp_path):
    ok = para("已经是两个字的缩进。", first_line=640)
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", tmp_docx(ok), "-o", out, "--track")

    assert "PrChange" not in part(out)


def test_a_second_tracked_pass_adds_nothing(tmp_docx, tmp_path):
    once, twice = tmp_path / "once.docx", tmp_path / "twice.docx"

    run_script("fix_docx.py", tmp_docx(BODY), "-o", once, "--track")
    run_script("fix_docx.py", once, "-o", twice, "--track")

    assert json.loads((tmp_path / "twice.docx.changes.json").read_text("utf-8")) == []
    assert part(once) == part(twice)


def test_text_edits_cannot_be_tracked_yet_and_say_so(tmp_docx, tmp_path):
    res = run_script("fix_docx.py", tmp_docx(para("投入 6500 万元。")), "-o", tmp_path / "out.docx", "--track", "--text")

    assert res.returncode == 2 and "track" in res.stderr and "--text" in res.stderr
    assert not (tmp_path / "out.docx").exists()


def test_the_change_log_says_the_changes_are_tracked(tmp_docx, tmp_path):
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", tmp_docx(BODY), "-o", out, "--track")

    log = json.loads((tmp_path / "out.docx.changes.json").read_text("utf-8"))
    assert log and all(c.get("tracked") is True for c in log)
