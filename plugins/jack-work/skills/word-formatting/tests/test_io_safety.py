"""Seam: input/output safety of the command-line programs.

"Never overwrites the input" has to hold for aliases (hard links, symlinks), for the change-log file as well as the
document, and for an existing destination. Hostile or broken inputs must fail with a one-line error, not a traceback.
"""
from __future__ import annotations

import hashlib
import os
import zipfile

from conftest import SECT_A4, W_NS, build_docx, para, part, run_script

BAD = para("按测算，共13个月。")                       # 480 indent on 16pt: the fixer will change it


def sha(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rewrite_part(path, name, data):
    with zipfile.ZipFile(path) as z:
        parts = [(i, z.read(i.filename)) for i in z.infolist()]
    with zipfile.ZipFile(path, "w") as z:
        for info, blob in parts:
            z.writestr(info.filename, data if info.filename == name else blob)


def no_traceback(res):
    assert "Traceback" not in res.stderr, res.stderr
    assert res.stderr.strip(), "an error message is expected"


# ------------------------------------------------------------------ never clobber
def test_a_hard_link_to_the_input_is_refused(tmp_docx, tmp_path):
    src = tmp_docx(BAD)
    link = tmp_path / "link.docx"
    os.link(src, link)
    before = sha(src)

    res = run_script("fix_docx.py", src, "-o", link)

    assert res.returncode == 2 and sha(src) == before


def test_an_existing_output_is_refused_unless_forced(tmp_docx, tmp_path):
    src, out = tmp_docx(BAD), tmp_path / "out.docx"
    out.write_bytes(b"precious")

    refused = run_script("fix_docx.py", src, "-o", out)
    kept = out.read_bytes()
    forced = run_script("fix_docx.py", src, "-o", out, "--force")

    assert refused.returncode == 2 and "exists" in refused.stderr and kept == b"precious"
    assert forced.returncode == 0 and out.read_bytes() != b"precious"


def test_the_change_log_path_is_protected_too(tmp_docx, tmp_path):
    src, out = tmp_docx(BAD), tmp_path / "out.docx"
    (tmp_path / "out.docx.changes.json").symlink_to(src)          # a log that is secretly the input
    before = sha(src)

    res = run_script("fix_docx.py", src, "-o", out, "--force")

    assert res.returncode == 2 and sha(src) == before
    assert not out.exists(), "nothing is published when the log destination is unsafe"


def test_a_symlinked_output_is_refused_even_when_forced(tmp_docx, tmp_path):
    src, target, out = tmp_docx(BAD), tmp_path / "elsewhere.docx", tmp_path / "out.docx"
    target.write_bytes(b"x")
    out.symlink_to(target)

    res = run_script("fix_docx.py", src, "-o", out, "--force")

    assert res.returncode == 2 and target.read_bytes() == b"x"


# ------------------------------------------------------------------ hostile and broken inputs
def test_a_signed_package_is_not_edited(tmp_docx, tmp_path):
    src = tmp_docx(BAD, extra_parts={"_xmlsignatures/sig1.xml": "<Signature/>"})

    res = run_script("fix_docx.py", src, "-o", tmp_path / "out.docx")

    assert res.returncode == 2 and "signed" in res.stderr and not (tmp_path / "out.docx").exists()


def test_a_signed_package_can_still_be_audited(tmp_docx):
    src = tmp_docx(BAD, extra_parts={"_xmlsignatures/sig1.xml": "<Signature/>"})

    assert run_script("audit_docx.py", src, "--json").returncode == 0


def test_duplicate_zip_members_are_rejected(tmp_docx, tmp_path):
    src = tmp_docx(BAD)
    with zipfile.ZipFile(src, "a") as z:
        z.writestr("word/document.xml", "<other/>")               # a second member with the same name

    res = run_script("fix_docx.py", src, "-o", tmp_path / "out.docx")

    assert res.returncode == 2 and "duplicate" in res.stderr


def test_a_doctype_is_rejected_by_both_programs(tmp_docx, tmp_path):
    evil = ('<?xml version="1.0"?><!DOCTYPE d [<!ENTITY e SYSTEM "file:///etc/hostname">]>'
            f'<w:document {W_NS}><w:body><w:p><w:r><w:t>&e;</w:t></w:r></w:p>{SECT_A4}</w:body></w:document>')
    src = tmp_docx("")
    rewrite_part(src, "word/document.xml", evil.encode())

    for script, extra in (("audit_docx.py", []), ("fix_docx.py", ["-o", tmp_path / "o.docx"])):
        res = run_script(script, src, *extra)
        assert res.returncode == 2 and "DTD" in res.stderr, (script, res.stderr)
        no_traceback(res)


def test_broken_inputs_fail_with_a_one_line_error(tmp_path, tmp_docx):
    garbage = tmp_path / "garbage.docx"
    garbage.write_bytes(b"this is not a zip")
    no_doc = tmp_path / "nodoc.docx"
    with zipfile.ZipFile(no_doc, "w") as z:
        z.writestr("hello.txt", "x")
    bad_xml = tmp_docx("")
    rewrite_part(bad_xml, "word/document.xml", b"<w:document")

    for path in (garbage, no_doc, bad_xml, tmp_path / "missing.docx"):
        for script, extra in (("audit_docx.py", []), ("fix_docx.py", ["-o", tmp_path / "o.docx"])):
            res = run_script(script, path, *extra)
            assert res.returncode == 2, (script, path.name, res.returncode)
            no_traceback(res)


def test_an_absurd_member_count_is_rejected(tmp_docx, tmp_path):
    src = tmp_docx(BAD)
    with zipfile.ZipFile(src, "a") as z:
        for i in range(10_500):
            z.writestr(f"customXml/n{i}.xml", "")

    res = run_script("audit_docx.py", src)

    assert res.returncode == 2 and "members" in res.stderr


def test_a_zip_bomb_is_rejected_before_it_is_inflated(tmp_docx, tmp_path):
    src = tmp_docx(BAD)
    with zipfile.ZipFile(src, "a", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/media/huge.bin", b"\0" * (300 * 1024 * 1024))

    res = run_script("audit_docx.py", src)

    assert res.returncode == 2 and "too large" in res.stderr


# ------------------------------------------------------------------ nothing to do = nothing rewritten
def test_a_document_with_nothing_to_fix_keeps_its_original_bytes(tmp_path):
    ok = para("已经是两个字的缩进。", first_line=640).replace("已经", "&#x5df2;&#x7ecf;")     # char refs lxml would normalise
    src = build_docx(tmp_path / "ok.docx", ok)
    out = tmp_path / "out.docx"

    run_script("fix_docx.py", src, "-o", out)

    assert part(src) == part(out)
