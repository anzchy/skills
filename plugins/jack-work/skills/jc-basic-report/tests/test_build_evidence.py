"""Seam: scripts/build.py × evidence.json — appendix C and its evidence list stand or fall together (issue #26)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from conftest import run_build

PAGE = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8"><title>测试报告</title>
<!--JC:CSS-->
</head><body>
<main id="report">
<h2 id="s0">〇、投资要点</h2>
<p>一段正文。</p>
{body}
</main>
<!--JC:SCRIPTS-->
</body></html>
"""

URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
GAP = '<p class="note"><span class="gap">[DATA NEEDED: 未找到]</span></p>'


def appendix_c(heading: str = '<h2 id="sr">附录 C：直观认知资源</h2>', href: str = URL) -> str:
    return (
        f'{heading}'
        f'<h3>C.1 视频与博主</h3><table><tbody><tr><td><a href="{href}">视频</a>〔S9〕</td><td>YouTube</td></tr></tbody></table>'
        f'<h3>C.2 学者与代表作</h3>{GAP}<h3>C.3 工艺图与官方资料</h3>{GAP}'
        f'<h2 id="sb">附录 B：数据来源</h2><ol class="sources"><li id="S9">〔S9〕某来源 {URL}</li></ol>'
    )


def write_src(tmp_path: Path, body: str = "") -> Path:
    src = tmp_path / "report.src.html"
    src.write_text(PAGE.format(body=body), encoding="utf-8")
    return src


def evidence_doc(**record_overrides):
    scope = {c: {"search_scope": "B 站、YouTube", "cutoff": "2026-11-30", "gaps": []}
             for c in ("video", "scholar", "official")}
    rec = {"id": "R1", "category": "video", "kind": "youtube", "url": URL,
           "title": "T", "author": "A", "platform": "YouTube", "learn": "看点", "locator": "02:10",
           "access": "公开", "published": "2024-05-01", "verified_at": "2026-11-30", "source_id": "S9",
           "identity": "pass", "content": "pass", "content_basis": "字幕：02:10 讲通道内移相器",
           "reviewed_by": "search-agent", "reviewed_at": "2026-11-30", "status": "included"}
    rec.update(record_overrides)
    return {"version": 1, "cutoff": "2026-11-30", "scope": scope, "records": [rec]}


def write_evidence(tmp_path: Path, **overrides) -> None:
    (tmp_path / "evidence.json").write_text(json.dumps(evidence_doc(**overrides)), encoding="utf-8")


def test_report_without_appendix_c_builds_as_before(tmp_path):
    res = run_build(write_src(tmp_path), tmp_path / "report.html")
    assert res.returncode == 0, res.stderr


def test_an_older_report_whose_appendix_c_means_something_else_still_builds(tmp_path):
    """The 沐曦 sample uses 附录 C for financial detail (id="sc"); only the resources appendix (id="sr") is checked."""
    old = '<h2 id="sc">附录 C：财务明细</h2><p>表。</p>'
    res = run_build(write_src(tmp_path, old), tmp_path / "report.html")
    assert res.returncode == 0, res.stderr


def test_an_older_report_beside_an_unrelated_evidence_json_still_builds(tmp_path):
    """Audit #14: a stray evidence.json from another tool must not break a report that has no appendix C."""
    src = write_src(tmp_path)
    (tmp_path / "evidence.json").write_text(json.dumps({"some": "other tool's file"}), encoding="utf-8")
    res = run_build(src, tmp_path / "report.html")
    assert res.returncode == 0, res.stderr


def test_an_older_report_beside_a_broken_evidence_json_still_builds(tmp_path):
    src = write_src(tmp_path)
    (tmp_path / "evidence.json").write_text("{not json", encoding="utf-8")
    assert run_build(src, tmp_path / "report.html").returncode == 0


def test_appendix_c_without_evidence_list_fails_the_build(tmp_path):
    res = run_build(write_src(tmp_path, appendix_c()), tmp_path / "report.html")
    assert res.returncode == 1 and "evidence.json" in res.stderr


@pytest.mark.parametrize("heading", [
    "<h2 id='sr'>附录 C：直观认知资源</h2>",
    '<h2   class="x"   id = "sr" >附录 C：直观认知资源</h2>',
    '<h2 data-a="1" id="sr">附录 C：直观认知资源</h2>',
])
def test_every_spelling_of_the_appendix_heading_still_needs_the_evidence_list(tmp_path, heading):
    """Audit #5: the gate must not depend on one literal spelling of the heading."""
    res = run_build(write_src(tmp_path, appendix_c(heading)), tmp_path / "report.html")
    assert res.returncode == 1 and "evidence.json" in res.stderr


def test_appendix_c_with_valid_evidence_builds(tmp_path):
    src = write_src(tmp_path, appendix_c())
    write_evidence(tmp_path)
    res = run_build(src, tmp_path / "report.html")
    assert res.returncode == 0, res.stderr


def test_unqualified_evidence_record_fails_the_build_with_reasons(tmp_path):
    src = write_src(tmp_path, appendix_c())
    write_evidence(tmp_path, content="pending", locator="")
    res = run_build(src, tmp_path / "report.html")
    assert res.returncode == 1
    assert "content 必须为 pass" in res.stderr and "缺少 locator" in res.stderr


def test_a_record_without_a_review_fails_the_build(tmp_path):
    src = write_src(tmp_path, appendix_c())
    write_evidence(tmp_path, reviewed_by="", reviewed_at="")
    res = run_build(src, tmp_path / "report.html")
    assert res.returncode == 1 and "缺少 reviewed_by" in res.stderr


def test_a_changed_link_target_fails_the_build(tmp_path):
    """Audit #1: the recommendation's real href must be the verified URL, not just mentioned somewhere."""
    src = write_src(tmp_path, appendix_c(href="https://evil.example/phish"))
    write_evidence(tmp_path)
    res = run_build(src, tmp_path / "report.html")
    assert res.returncode == 1 and "evil.example" in res.stderr


def test_evidence_that_the_report_never_cites_fails_the_build(tmp_path):
    src = write_src(tmp_path, appendix_c())
    write_evidence(tmp_path, source_id="S99")
    res = run_build(src, tmp_path / "report.html")
    assert res.returncode == 1 and "S99" in res.stderr


def test_malformed_evidence_json_fails_the_build_when_the_report_has_appendix_c(tmp_path):
    src = write_src(tmp_path, appendix_c())
    (tmp_path / "evidence.json").write_text("{not json", encoding="utf-8")
    res = run_build(src, tmp_path / "report.html")
    assert res.returncode == 1 and "不是合法 JSON" in res.stderr


def test_draft_mode_skips_the_evidence_check_for_previews(tmp_path):
    res = run_build(write_src(tmp_path, appendix_c()), tmp_path / "report.html", "--draft")
    assert res.returncode == 0, res.stderr
