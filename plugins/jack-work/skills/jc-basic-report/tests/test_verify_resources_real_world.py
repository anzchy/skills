"""Seam: scripts/verify_resources.py against what a real first run of the 幅相控制芯片 sample turned up.

Each test pins one defect or loophole found when the verifier met real resources:
multi-author papers, a video "verified" by its description alone, a prospectus that is a PDF, a rate-limited page.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import verify_resources as vr  # noqa: E402
from test_verify_resources import (TODAY, bili, cand, crossref, evidence, included_record,  # noqa: E402
                                   make_fetch, review, run, yt)


# ---------- 多作者论文 ----------

def paper(**kw):
    c = {"category": "scholar", "kind": "doi", "ref": "10.1109/EUCAP.2023.10133001",
         "claimed_title": "A 4-channel beamformer IC", "claimed_author": "Jane Smith", "access": "需机构权限",
         "locator": "Fig. 3", "source_id": "S9", "content_evidence": review("论文正文", "Fig. 3 单通道框图，含移相器")}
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
    c = cand(content_evidence=review(basis, "简介写着会讲移相器与衰减器两个部件"))
    r = run(c, make_fetch({"youtube.com/oembed": (200, yt())}))
    assert r["status"] == "rejected" and "字幕或章节" in r["reject_reason"]


def test_a_video_locator_without_a_time_point_is_rejected():
    c = cand(kind="bilibili", ref="BV1xx411c7mD", claimed_title="T/R 组件封装工艺", claimed_author="器件拆解君",
             locator="全程，无章节时间点", content_evidence=review("字幕", "字幕里提到封装工艺的几个步骤"))
    r = run(c, make_fetch({"x/web-interface/view": (200, bili())}))
    assert r["status"] == "rejected" and "时间点" in r["reject_reason"]


def test_a_video_with_subtitle_evidence_and_a_time_point_is_included():
    r = run(cand(published="2024-05-01"), make_fetch({"youtube.com/oembed": (200, yt())}))
    assert r["status"] == "included"


# ---------- PDF（招股书）----------

PDF_ROUTE = {"cninfo.com.cn": (200, "%PDF-1.7 binary")}


def pdf_cand(**kw):
    c = {"category": "official", "kind": "page", "ref": "https://static.cninfo.com.cn/finalpage/2022/1213447233.PDF",
         "claimed_title": "招股说明书摘要", "claimed_author": "某公司", "access": "公开", "locator": "PDF 第 74 页",
         "published": "2022-05-23", "source_id": "S9", "expect_terms": ["幅相控制", "T/R 组件"],
         "content_evidence": review("页码", "第 74 页是 T/R 组件框图，第 75 页定义幅相控制类芯片")}
    c.update(kw)
    return c


COVER = "某某股份有限公司\n首次公开发行股票并上市\n招股说明书摘要\n" + "x" * 200


def test_a_pdf_prospectus_is_identified_by_its_cover_and_its_content_by_a_review(monkeypatch):
    monkeypatch.setattr(vr, "pdf_text", lambda url: COVER + "第四节 幅相控制芯片 …… T/R 组件框图")
    r = run(pdf_cand(), make_fetch(PDF_ROUTE))
    assert r["status"] == "included", r["reject_reason"]
    assert "可见正文命中关键词" in r["content_basis"] and r["reviewed_by"] == "search-agent"


def test_a_pdf_is_recognised_by_its_bytes_not_by_its_file_name(monkeypatch):
    monkeypatch.setattr(vr, "pdf_text", lambda url: COVER)
    c = pdf_cand(ref="https://static.cninfo.com.cn/download?id=1213447233")
    assert run(c, make_fetch(PDF_ROUTE))["status"] == "included"


def test_a_pdf_whose_cover_does_not_carry_the_claimed_title_is_rejected(monkeypatch):
    monkeypatch.setattr(vr, "pdf_text", lambda url: "完全不同的文件\n" + "x" * 200)
    r = run(pdf_cand(), make_fetch(PDF_ROUTE))
    assert r["status"] == "rejected" and "标题与候选不一致" in r["reject_reason"]


def test_a_pdf_that_cannot_be_read_is_unreachable_not_missing(monkeypatch):
    def boom(url):
        raise OSError("缺少 pdftotext")
    monkeypatch.setattr(vr, "pdf_text", boom)
    assert run(pdf_cand(), make_fetch(PDF_ROUTE))["identity"] == "unreachable"


def test_a_missing_pdf_is_a_failure(monkeypatch):
    def gone(url):
        raise FileNotFoundError("HTTP 404")
    monkeypatch.setattr(vr, "pdf_text", gone)
    assert run(pdf_cand(), make_fetch(PDF_ROUTE))["identity"] == "fail"


# ---------- 有限次重试 ----------

def transient(seq, calls):
    it = iter(seq)
    return lambda url, timeout, limit: (calls.append(url), next(it))[1]


def test_transient_statuses_are_retried_a_limited_number_of_times(monkeypatch):
    calls, slept = [], []
    monkeypatch.setattr(vr, "_fetch_once", transient(
        [(503, b"", "utf-8", False), (429, b"", "utf-8", False), (200, b"ok", "utf-8", False)], calls))
    assert vr.fetch_bytes("https://x.test/", sleep=slept.append)[0] == 200
    assert len(calls) == 3 and slept == [2.0, 4.0]


def test_http_500_is_retried_too(monkeypatch):
    calls = []
    monkeypatch.setattr(vr, "_fetch_once", transient([(500, b"", "utf-8", False), (200, b"ok", "utf-8", False)], calls))
    assert vr.fetch_bytes("https://x.test/", sleep=lambda s: None)[0] == 200 and len(calls) == 2


def test_timeouts_and_connection_errors_are_retried_then_raised(monkeypatch):
    calls = []

    def boom(url, timeout, limit):
        calls.append(url)
        raise OSError("timed out")
    monkeypatch.setattr(vr, "_fetch_once", boom)
    with pytest.raises(OSError):
        vr.fetch_bytes("https://x.test/", sleep=lambda s: None)
    assert len(calls) == vr.RETRIES + 1


def test_retries_stop_and_report_the_last_transient_status(monkeypatch):
    calls = []
    monkeypatch.setattr(vr, "_fetch_once", transient([(503, b"", "utf-8", False)] * 5, calls))
    assert vr.fetch_bytes("https://x.test/", sleep=lambda s: None)[0] == 503
    assert len(calls) == vr.RETRIES + 1


def test_a_real_404_is_not_retried(monkeypatch):
    calls = []
    monkeypatch.setattr(vr, "_fetch_once", transient([(404, b"", "utf-8", False)], calls))
    assert vr.fetch_bytes("https://x.test/", sleep=lambda s: None)[0] == 404 and len(calls) == 1


def test_a_refusal_is_never_retried(monkeypatch):
    calls = []

    def refuse(url, timeout, limit):
        calls.append(url)
        raise vr.Refused("拒绝请求：内网地址")
    monkeypatch.setattr(vr, "_fetch_once", refuse)
    with pytest.raises(vr.Refused):
        vr.fetch_bytes("https://x.test/", sleep=lambda s: None)
    assert len(calls) == 1


def test_a_truncated_pdf_download_is_refused_when_strict(monkeypatch):
    monkeypatch.setattr(vr, "_fetch_once", transient([(200, b"%PDF-", "utf-8", True)], []))
    with pytest.raises(vr.Refused):
        vr.fetch_bytes("https://x.test/a.pdf", strict=True, sleep=lambda s: None)


# ---------- 发布日期粒度 ----------

@pytest.mark.parametrize("published", ["2023", "2023-03", "2023-03-08"])
def test_published_may_be_a_year_a_month_or_a_day(published):
    assert vr.check_evidence(evidence([included_record(published=published)])) == []


@pytest.mark.parametrize("published", ["March 2023", "23", "2023/03/08"])
def test_published_in_any_other_shape_is_reported(published):
    errs = vr.check_evidence(evidence([included_record(published=published)]))
    assert any("published 须为" in e for e in errs)


def test_a_record_without_a_publication_date_is_reported_as_missing():
    assert any("缺少 published" in e for e in vr.check_evidence(evidence([included_record(published="")])))


def test_verification_date_stays_an_exact_calendar_day():
    for bad in ("2026-11", "2026-02-30"):
        assert any("verified_at" in e for e in vr.check_evidence(evidence([included_record(verified_at=bad)]))), bad
