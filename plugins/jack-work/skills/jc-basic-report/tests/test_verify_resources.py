"""Seam: scripts/verify_resources.py — candidate resources in, an evidence list out.

All offline: the network is replaced by a fake `fetch(url) -> (status, body)`.
The three counter-examples from issue #26 must fail: a login page answering 200,
a same-name different-author work, and a real video about another product level.
(The last one cannot be told apart by the script from metadata alone; it is stopped by requiring an
accountable review record — see test_verify_resources_audit.py.)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import verify_resources as vr  # noqa: E402

TODAY = "2026-11-30"
YT_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


def yt(title="CMOS 波束成形芯片原理", channel="某某大学微波实验室"):
    return json.dumps({"title": title, "author_name": channel})


def bili(title="T/R 组件封装工艺", up="器件拆解君", code=0, pubdate=1700000000):
    return json.dumps({"code": code, "data": {"title": title, "owner": {"name": up}, "pubdate": pubdate}})


def crossref(title="A 4-channel beamformer IC", authors=(("Jane", "Smith"),), year=2021):
    return json.dumps({"message": {"title": [title], "publisher": "IEEE",
                                   "author": [{"given": g, "family": f} for g, f in authors],
                                   "issued": {"date-parts": [[year]]}}})


def make_fetch(routes: dict, default=(404, "")):
    def fetch(url: str):
        for key, val in routes.items():
            if key in url:
                if isinstance(val, Exception):
                    raise val
                return val
        return default
    return fetch


def review(basis="字幕", note="02:10-04:30 讲通道内移相器与衰减器", **kw):
    ev = {"basis": basis, "note": note, "reviewer": "search-agent", "reviewed_at": TODAY}
    ev.update(kw)
    return ev


def cand(**kw):
    base = {"category": "video", "kind": "youtube", "ref": "dQw4w9WgXcQ",
            "claimed_title": "CMOS 波束成形芯片原理", "claimed_author": "某某大学微波实验室",
            "learn": "看 02:10 起的内部组成", "locator": "02:10", "access": "海外平台", "source_id": "S9",
            "content_evidence": review()}
    base.update(kw)
    return base


def run(c, fetch):
    return vr.verify_one(c, fetch, TODAY)


# ---------- 通过路径 ----------

def test_youtube_with_matching_metadata_and_a_review_record_is_included():
    r = run(cand(published="2024-05-01"), make_fetch({"youtube.com/oembed": (200, yt())}))
    assert r["status"] == "included" and r["identity"] == "pass" and r["content"] == "pass"
    assert r["url"] == YT_URL and r["reviewed_by"] == "search-agent" and r["reviewed_at"] == TODAY


def test_bilibili_publication_date_comes_from_the_platform():
    c = cand(kind="bilibili", ref="BV1xx411c7mD", claimed_title="T/R 组件封装工艺", claimed_author="器件拆解君")
    r = run(c, make_fetch({"x/web-interface/view": (200, bili())}))
    assert r["status"] == "included" and r["published"] == "2023-11-14" and r["platform"] == "B 站"


def test_paper_is_matched_by_doi_title_and_author():
    c = cand(category="scholar", kind="doi", ref="10.1109/JSSC.2021.123456",
             claimed_title="A 4-channel beamformer IC", claimed_author="Jane Smith", access="需机构权限",
             locator="Fig. 3", content_evidence=review("论文正文", "Fig. 3 给出单通道框图"))
    r = run(c, make_fetch({"api.crossref.org/works/": (200, crossref())}))
    assert r["status"] == "included" and r["published"] == "2021"


# ---------- issue #26 要求必须失败的三个反例 ----------

def test_login_page_that_answers_200_is_rejected():
    page = "<html><head><title>请登录</title></head><body>请登录后查看</body></html>"
    c = cand(category="official", kind="page", ref="https://example.com/download/spec", claimed_title="某型号规格书",
             claimed_author="某公司", locator="p.3", access="公开", published="2024-01-01",
             expect_terms=["增益"])
    r = run(c, make_fetch({"example.com/download/spec": (200, page)}))
    assert r["status"] == "rejected" and r["identity"] == "fail"
    assert "软 404" in r["reject_reason"] or "登录" in r["reject_reason"]


def test_same_title_by_a_different_author_is_rejected():
    c = cand(category="scholar", kind="doi", ref="10.1109/JSSC.2021.123456",
             claimed_title="A 4-channel beamformer IC", claimed_author="Wang Wei", access="需机构权限")
    r = run(c, make_fetch({"api.crossref.org/works/": (200, crossref())}))
    assert r["status"] == "rejected" and "作者" in r["reject_reason"]


def test_real_video_about_another_product_level_is_rejected():
    r = run(cand(claimed_title="CMOS 波束成形芯片原理"),
            make_fetch({"youtube.com/oembed": (200, yt(title="整机雷达系统总览"))}))
    assert r["status"] == "rejected" and "标题与候选不一致" in r["reject_reason"]


def test_identity_ok_but_no_review_record_is_rejected_not_included():
    r = run(cand(content_evidence=None), make_fetch({"youtube.com/oembed": (200, yt())}))
    assert r["status"] == "rejected" and r["identity"] == "pass" and r["content"] == "pending"
    assert "审核记录" in r["reject_reason"]


# ---------- 环境与反爬 ----------

def test_network_failure_is_unreachable_never_pass():
    r = run(cand(), make_fetch({"youtube.com/oembed": OSError("timed out")}))
    assert r["identity"] == "unreachable" and r["status"] == "rejected"


@pytest.mark.parametrize("status", [412, 403, 429])
def test_antibot_statuses_are_unreachable_not_missing(status):
    c = cand(kind="bilibili", ref="BV1xx411c7mD", claimed_author="器件拆解君")
    r = run(c, make_fetch({"x/web-interface/view": (status, "")}))
    assert r["identity"] == "unreachable"


def test_deleted_video_is_a_failure_even_when_the_api_answers_200():
    c = cand(kind="bilibili", ref="BV1xx411c7mD", claimed_author="器件拆解君")
    r = run(c, make_fetch({"x/web-interface/view": (200, bili(code=-404))}))
    assert r["identity"] == "fail" and "不存在" in r["reject_reason"]


# ---------- 网址规范 ----------

@pytest.mark.parametrize("ref", ["https://b23.tv/abc123", "https://t.cn/xyz"])
def test_short_links_are_refused_before_any_request(ref):
    r = run(cand(kind="bilibili", ref=ref), make_fetch({}))
    assert r["status"] == "rejected" and "短链" in r["reject_reason"]


def test_search_redirect_links_are_refused():
    assert vr.banned_url("https://www.google.com/url?q=https://example.com") == "搜索跳转链接"
    assert vr.banned_url("https://www.bilibili.com/video/BV1xx411c7mD") is None


# ---------- 结构检查 ----------

def good_scope():
    return {c: {"search_scope": "B 站、YouTube；关键词：波束成形 封装", "cutoff": TODAY, "gaps": []}
            for c in vr.CATEGORIES}


def included_record(**kw):
    r = {"id": "R1", "category": "video", "kind": "youtube", "url": YT_URL,
         "title": "CMOS 波束成形芯片原理", "author": "某某大学微波实验室", "platform": "YouTube",
         "learn": "看内部组成", "locator": "02:10", "access": "海外平台", "published": "2024-05-01",
         "verified_at": TODAY, "source_id": "S9", "identity": "pass", "content": "pass",
         "content_basis": "字幕：02:10-04:30 讲通道内移相器与衰减器", "reviewed_by": "search-agent",
         "reviewed_at": TODAY, "status": "included"}
    r.update(kw)
    return r


def evidence(records, scope=None):
    return {"version": 1, "cutoff": TODAY, "scope": scope or good_scope(), "records": records}


def row(url=YT_URL, cite="S9", label="视频"):
    return f'<tr><td><a href="{url}">{label}</a>〔{cite}〕</td><td>平台</td></tr>'


GAP = '<p class="note"><span class="gap">[DATA NEEDED: 未找到]</span></p>'


def sc_body(video_rows=None, scholar=GAP, official=GAP):
    rows = row() if video_rows is None else video_rows
    return (f'<h3>C.1 视频与博主</h3><table><tbody>{rows}</tbody></table>'
            f'<h3>C.2 学者与代表作</h3>{scholar}<h3>C.3 工艺图与官方资料</h3>{official}')


def html_with(body: str = None, sources: "dict | None" = None, heading='<h2 id="sr">附录 C：直观认知资源</h2>'):
    """A report fragment: appendix C as a reader's source writes it, then appendix B."""
    sources = {"S9": f"〔S9〕某来源 {YT_URL}"} if sources is None else sources
    lis = "".join(f'<li id="{k}">{v}</li>' for k, v in sources.items())
    return (f'<main id="report">{heading}{sc_body() if body is None else body}'
            f'<h2 id="sb">附录 B</h2><ol class="sources">{lis}</ol></main>')


def test_a_well_formed_evidence_list_passes():
    assert vr.check_evidence(evidence([included_record()]), html_with()) == []


def test_included_record_missing_fields_or_not_passing_is_reported():
    errs = vr.check_evidence(evidence([included_record(locator="", content="pending")]))
    assert any("缺少 locator" in e for e in errs) and any("content 必须为 pass" in e for e in errs)


def test_scope_must_state_search_range_cutoff_and_gaps_for_every_category():
    scope = good_scope()
    del scope["scholar"]["search_scope"]
    scope["official"]["gaps"] = "无"
    errs = vr.check_evidence(evidence([], scope))
    assert any("scope.scholar：缺少 search_scope" in e for e in errs)
    assert any("scope.official：gaps 必须是" in e for e in errs)


def test_dangling_source_reference_is_reported():
    errs = vr.check_evidence(evidence([included_record()]), html_with(sources={}))
    assert any("附录 B 里没有对应条目" in e for e in errs)


def test_category_with_no_included_record_must_show_a_gap():
    errs = vr.check_evidence(evidence([included_record()]), html_with(sc_body(scholar="<p>没有</p>")))
    assert any("C.2 学者与代表作：没有合格条目" in e for e in errs)


def test_rejected_record_needs_a_reason_and_never_reaches_the_report():
    rej = included_record(status="rejected", reject_reason="")
    assert any("缺少 reject_reason" in e for e in vr.check_evidence(evidence([rej])))
    rej["reject_reason"] = "标题不一致"
    assert vr.check_evidence(evidence([rej])) == []


def test_verify_all_numbers_records_and_keeps_scope():
    doc = {"cutoff": TODAY, "scope": good_scope(), "candidates": [cand(published="2024-05-01"), cand(ref="b23.tv/x")]}
    out = vr.verify_all(doc, make_fetch({"youtube.com/oembed": (200, yt())}), TODAY)
    assert [r["id"] for r in out["records"]] == ["R1", "R2"] and out["scope"] == good_scope()
