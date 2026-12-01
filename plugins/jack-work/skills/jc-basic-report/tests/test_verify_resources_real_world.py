"""Seam: scripts/verify_resources.py against what a real first run of the 幅相控制芯片 sample turned up.

Each test pins one defect or loophole found when the verifier met real resources:
multi-author papers, a video "verified" by its description alone, a prospectus that is a PDF, a rate-limited page.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import verify_resources as vr  # noqa: E402
from test_verify_resources import TODAY, bili, cand, crossref, make_fetch, run, yt  # noqa: E402


# ---------- 多作者论文 ----------

def paper(**kw):
    c = {"category": "scholar", "kind": "doi", "ref": "10.1109/EUCAP.2023.10133001",
         "claimed_title": "A 4-channel beamformer IC", "claimed_author": "Jane Smith", "access": "需机构权限",
         "locator": "Fig. 3", "content_evidence": {"basis": "论文正文", "note": "Fig. 3 单通道框图"}}
    c.update(kw)
    return c


TWO_AUTHORS = crossref(authors=(("Jane", "Smith"), ("Gabriel", "Rebeiz")))


@pytest.mark.parametrize("claimed", ["Jane Smith, Gabriel Rebeiz", "Jane Smith; Gabriel Rebeiz",
                                     "Jane Smith and Gabriel Rebeiz", "Rebeiz"])
def test_a_paper_may_name_one_or_several_of_its_real_authors(claimed):
    r = run(paper(claimed_author=claimed), make_fetch({"api.crossref.org/works/": (200, TWO_AUTHORS)}))
    assert r["status"] == "included", r["reject_reason"]


def test_every_named_author_must_really_be_an_author_of_the_work():
    r = run(paper(claimed_author="Jane Smith, Wang Wei"), make_fetch({"api.crossref.org/works/": (200, TWO_AUTHORS)}))
    assert r["status"] == "rejected" and "作者" in r["reject_reason"]


# ---------- 视频不能靠简介通过 ----------

@pytest.mark.parametrize("basis", ["摘要", "简介", "标题"])
def test_a_video_described_but_not_watched_is_rejected(basis):
    c = cand(content_evidence={"basis": basis, "note": "简介写着会讲移相器与衰减器"})
    r = run(c, make_fetch({"youtube.com/oembed": (200, yt())}))
    assert r["status"] == "rejected" and "字幕或章节" in r["reject_reason"]


def test_a_video_locator_without_a_time_point_is_rejected():
    c = cand(kind="bilibili", ref="BV1xx411c7mD", claimed_title="T/R 组件封装工艺", claimed_author="器件拆解君",
             locator="全程，无章节时间点", content_evidence={"basis": "字幕", "note": "x"})
    r = run(c, make_fetch({"x/web-interface/view": (200, bili())}))
    assert r["status"] == "rejected" and "时间点" in r["reject_reason"]


def test_a_video_with_subtitle_evidence_and_a_time_point_is_included():
    r = run(cand(published="2024-05-01"), make_fetch({"youtube.com/oembed": (200, yt())}))
    assert r["status"] == "included"


# ---------- PDF（招股书）----------

def pdf_cand(**kw):
    c = {"category": "official", "kind": "page", "ref": "https://static.cninfo.com.cn/finalpage/2022/1213447233.PDF",
         "claimed_title": "招股说明书摘要", "claimed_author": "某公司", "access": "公开", "locator": "PDF 第 74 页",
         "published": "2022-05-23", "expect_terms": ["幅相控制", "T/R 组件"]}
    c.update(kw)
    return c


COVER = "某某股份有限公司\n首次公开发行股票并上市\n招股说明书摘要\n" + "x" * 200


def test_a_pdf_prospectus_is_identified_by_its_cover_and_its_content_by_terms(monkeypatch):
    monkeypatch.setattr(vr, "pdf_text", lambda url: COVER + "第四节 幅相控制芯片 …… T/R 组件框图")
    r = run(pdf_cand(), make_fetch({}))
    assert r["status"] == "included", r["reject_reason"]
    assert "页面正文命中关键词" in r["content_basis"]


def test_a_pdf_whose_cover_does_not_carry_the_claimed_title_is_rejected(monkeypatch):
    monkeypatch.setattr(vr, "pdf_text", lambda url: "完全不同的文件\n" + "x" * 200)
    r = run(pdf_cand(), make_fetch({}))
    assert r["status"] == "rejected" and "标题与候选不一致" in r["reject_reason"]


def test_a_pdf_that_cannot_be_read_is_unreachable_not_missing(monkeypatch):
    def boom(url):
        raise OSError("缺少 pdftotext")
    monkeypatch.setattr(vr, "pdf_text", boom)
    r = run(pdf_cand(), make_fetch({}))
    assert r["identity"] == "unreachable"


def test_a_missing_pdf_is_a_failure(monkeypatch):
    def gone(url):
        raise FileNotFoundError("HTTP 404")
    monkeypatch.setattr(vr, "pdf_text", gone)
    assert run(pdf_cand(), make_fetch({}))["identity"] == "fail"


# ---------- 发布日期粒度 ----------

@pytest.mark.parametrize("published", ["2023", "2023-03", "2023-03-08"])
def test_published_may_be_a_year_a_month_or_a_day(published):
    from test_verify_resources import evidence, included_record
    assert vr.check_evidence(evidence([included_record(published=published)])) == []


@pytest.mark.parametrize("published", ["March 2023", "23", "2023/03/08"])
def test_published_in_any_other_shape_is_reported(published):
    from test_verify_resources import evidence, included_record
    errs = vr.check_evidence(evidence([included_record(published=published)]))
    assert any("published 须为" in e for e in errs)


def test_a_record_without_a_publication_date_is_reported_as_missing():
    from test_verify_resources import evidence, included_record
    assert any("缺少 published" in e for e in vr.check_evidence(evidence([included_record(published="")])))


def test_verification_date_stays_an_exact_day():
    from test_verify_resources import evidence, included_record
    assert any("verified_at" in e for e in vr.check_evidence(evidence([included_record(verified_at="2026-11")])))


# ---------- 有限次重试 ----------

def test_transient_statuses_are_retried_a_limited_number_of_times(monkeypatch):
    calls, slept = [], []
    seq = iter([(503, b"", "utf-8"), (429, b"", "utf-8"), (200, b"ok", "utf-8")])
    monkeypatch.setattr(vr, "_fetch_once", lambda url, timeout: (calls.append(url), next(seq))[1])
    assert vr.fetch_bytes("https://x.test/", sleep=slept.append)[0] == 200
    assert len(calls) == 3 and slept == [2.0, 4.0]


def test_retries_stop_and_report_the_last_transient_status(monkeypatch):
    calls = []
    monkeypatch.setattr(vr, "_fetch_once", lambda url, timeout: (calls.append(1), (503, b"", "utf-8"))[1])
    assert vr.fetch_bytes("https://x.test/", sleep=lambda s: None)[0] == 503
    assert len(calls) == vr.RETRIES + 1


def test_a_real_404_is_not_retried(monkeypatch):
    calls = []
    monkeypatch.setattr(vr, "_fetch_once", lambda url, timeout: (calls.append(1), (404, b"", "utf-8"))[1])
    assert vr.fetch_bytes("https://x.test/", sleep=lambda s: None)[0] == 404 and len(calls) == 1
