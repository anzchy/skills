"""Seam: scripts/verify_resources.py — the counter-examples from the Codex audit of PR #30.

Each test is a case the first implementation let through (or crashed on). Finding numbers refer to the audit.
"""
from __future__ import annotations

import subprocess
import sys
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import verify_resources as vr  # noqa: E402
from test_verify_resources import (GAP, TODAY, YT_URL, bili, cand, crossref, evidence, html_with,  # noqa: E402
                                   included_record, make_fetch, review, row, run, sc_body, yt)

REC = included_record()


def errs(html: str, records=None) -> "list[str]":
    return vr.check_evidence(evidence(records if records is not None else [REC]), html)


# ---------- #1 报告里的每一行要和已核验的记录一一对应 ----------

def test_a_correct_report_passes():
    assert errs(html_with()) == []


def test_a_changed_href_is_caught_even_if_the_verified_url_stays_as_visible_text():
    body = sc_body(row(url="https://evil.example/phish", label=YT_URL))
    out = errs(html_with(body))
    assert any("不在已核验清单里" in e and "evil.example" in e for e in out)
    assert any("应在附录 C 里恰好作为一行的链接出现一次，实际 0 次" in e for e in out)


def test_an_extra_unverified_row_is_caught():
    body = sc_body(row() + row(url="https://www.youtube.com/watch?v=AAAAAAAAAAA", cite="S9", label="unverified"))
    assert any("不在已核验清单里" in e and "AAAAAAAAAAA" in e for e in errs(html_with(body)))


def test_a_row_citing_a_different_source_than_its_record_is_caught():
    out = errs(html_with(sc_body(row(cite="S5")), sources={"S9": f"〔S9〕{YT_URL}", "S5": "〔S5〕别的来源"}))
    assert any("应当只引用〔S9〕" in e for e in out)


def test_the_same_verified_link_twice_is_caught():
    assert any("实际 2 次" in e for e in errs(html_with(sc_body(row() + row()))))


def test_a_link_outside_any_table_row_is_caught():
    body = sc_body() + f'<p><a href="{YT_URL}">again</a></p>'
    assert any("表格之外的链接" in e for e in errs(html_with(body)))


def test_a_row_that_cites_a_source_but_has_no_link_is_caught():
    body = sc_body(row() + "<tr><td>某资源〔S9〕</td><td>x</td></tr>")
    assert any("却没有链接" in e for e in errs(html_with(body)))


def test_a_record_listed_under_the_wrong_subsection_is_caught():
    body = (f'<h3>C.1 视频与博主</h3>{GAP}<h3>C.2 学者与代表作</h3><table><tbody>{row()}</tbody></table>'
            f'<h3>C.3 工艺图与官方资料</h3>{GAP}')
    assert any("属于 C.1，却出现在小节" in e for e in errs(html_with(body)))


def test_appendix_b_must_be_an_ol_sources_item_and_must_show_the_url():
    assert any("没有写出该资源的网址" in e for e in errs(html_with(sources={"S9": "〔S9〕只有名字，没有网址"})))
    loose = html_with().replace('<ol class="sources">', "<ol>")
    assert any("在附录 B 里没有对应条目" in e for e in errs(loose))


def test_a_li_with_the_right_id_outside_appendix_b_does_not_count():
    html = html_with(sources={}).replace("</main>", f'<ul><li id="S9">{YT_URL}</li></ul></main>')
    assert any("在附录 B 里没有对应条目" in e for e in errs(html))


def test_a_citation_in_appendix_c_notes_must_resolve():
    body = sc_body(official='<p class="note">见〔S77〕 <span class="gap">[DATA NEEDED: x]</span></p>')
    assert any("引用〔S77〕" in e for e in errs(html_with(body)))


# ---------- #5 附录 C 标题怎么写都认得 ----------

@pytest.mark.parametrize("heading", [
    '<h2 id="sr">附录 C：直观认知资源</h2>',
    "<h2 id='sr'>附录 C：直观认知资源</h2>",
    '<h2   class="x"   id = "sr" >附录 C</h2>',
    '<h2 data-a="1" id="sr">附录 C</h2>',
    '<H2 ID="sr">附录 C</H2>',
])
def test_every_valid_spelling_of_the_appendix_heading_is_recognised(heading):
    assert vr.has_resources_appendix(f'<main id="report">{heading}<p>x</p></main>')


def test_other_headings_are_not_taken_for_the_resources_appendix():
    assert not vr.has_resources_appendix('<main><h2 id="sc">附录 C：财务明细</h2><h3 id="sr">x</h3></main>')
    assert not vr.has_resources_appendix("<main><p>id=\"sr\" in prose</p></main>")


def test_two_resources_appendices_are_an_error():
    html = html_with().replace("</main>", '<h2 id="sr">附录 C（重复）</h2></main>')
    assert any("应当只有一个" in e for e in errs(html))


def test_a_report_without_the_appendix_fails_the_cross_check():
    assert any("没有附录 C" in e for e in errs("<main><p>无</p></main>"))


# ---------- #2 用途要有可追责的审核记录，关键词不能代替 ----------

@pytest.mark.parametrize("drop", ["reviewer", "reviewed_at", "basis", "note"])
def test_a_missing_part_of_the_review_record_rejects_the_candidate(drop):
    ev = review()
    del ev[drop]
    r = run(cand(content_evidence=ev), make_fetch({"youtube.com/oembed": (200, yt())}))
    assert r["status"] == "rejected" and "审核记录" in r["reject_reason"] and r["identity"] == "pass"


@pytest.mark.parametrize("bad", ["2026-11", "2026-02-30", "yesterday", ""])
def test_the_review_date_must_be_a_real_day(bad):
    r = run(cand(content_evidence=review(reviewed_at=bad)), make_fetch({"youtube.com/oembed": (200, yt())}))
    assert r["status"] == "rejected"


def test_a_too_short_or_pasted_wall_of_text_note_is_rejected():
    fetch = make_fetch({"youtube.com/oembed": (200, yt())})
    assert run(cand(content_evidence=review(note="有")), fetch)["status"] == "rejected"
    r = run(cand(content_evidence=review(note="原文" * 300)), fetch)
    assert r["status"] == "rejected" and "不要粘贴大段原文" in r["reject_reason"]


def test_keyword_hits_on_a_page_do_not_replace_the_review():
    page = "<html><head><title>某型号规格书</title></head><body>" + "幅相控制 增益 " * 80 + "</body></html>"
    c = cand(category="official", kind="page", ref="https://example.com/doc/spec", claimed_title="某型号规格书",
             claimed_author="某公司", locator="p.3", access="公开", published="2024-01-01", expect_terms=["增益"],
             content_evidence=None)
    r = run(c, make_fetch({"example.com/doc/spec": (200, page)}))
    assert r["status"] == "rejected" and r["identity"] == "pass" and "关键词命中也不能代替审核" in r["reject_reason"]


def test_the_review_record_is_carried_into_the_evidence_and_required_there():
    r = run(cand(published="2024-05-01"), make_fetch({"youtube.com/oembed": (200, yt())}))
    assert (r["reviewed_by"], r["reviewed_at"]) == ("search-agent", TODAY)
    for k in ("reviewed_by", "reviewed_at", "content_basis"):
        assert any(f"缺少 {k}" in e for e in vr.check_evidence(evidence([included_record(**{k: ""})]))), k


# ---------- #3 登录页、隐藏文字与不可见内容 ----------

def official(page, **kw):
    c = cand(category="official", kind="page", ref="https://example.com/doc/spec", claimed_title="某型号规格书",
             claimed_author="某公司", locator="p.3", access="公开", published="2024-01-01", expect_terms=["增益"])
    c.update(kw)
    return run(c, make_fetch({"example.com/doc/spec": (200, page)}))


def test_a_login_page_that_keeps_the_title_and_echoes_the_keywords_is_still_rejected():
    page = ("<html><head><title>某型号规格书</title></head><body><h1>某型号规格书 增益</h1>"
            "<form>请登录后查看完整内容 <input type='text'><input type='password'></form></body></html>")
    r = official(page)
    assert r["status"] == "rejected" and r["identity"] == "fail" and "登录" in r["reject_reason"]


def test_a_short_page_with_a_sign_in_prompt_is_rejected_without_a_password_box():
    page = "<html><head><title>某型号规格书</title></head><body>增益。Please sign in to continue.</body></html>"
    assert official(page)["status"] == "rejected"


def test_a_long_real_page_that_merely_mentions_logging_in_is_not_a_login_wall():
    page = ("<html><head><title>某型号规格书</title></head><body>" + "本规格书描述增益与相位控制。" * 200
            + "<a href='/login'>登录</a></body></html>")
    assert official(page, content_evidence=review("页码", "第 3 页给出增益指标表"))["status"] == "included"


def test_hidden_text_does_not_count_as_page_content():
    p = vr._Visible()
    p.feed("<title>T</title><body>看得见<div hidden>藏起来</div><div style='display:none'>也藏</div>"
           "<script>var x='脚本';</script><span aria-hidden='true'>装饰</span>末尾</body>")
    assert p.visible_text() == "看得见 末尾"


def test_a_soft_404_title_is_rejected_even_when_keywords_are_present():
    page = "<html><head><title>404 Not Found</title></head><body>" + "增益 " * 400 + "</body></html>"
    assert official(page, claimed_title="404 Not Found")["status"] == "rejected"


# ---------- #4 出站请求只发往公开网址 ----------

@pytest.mark.parametrize("url", [
    "http://localhost/x", "http://127.0.0.1/x", "http://10.0.0.5/x", "http://192.168.1.1/x",
    "http://169.254.169.254/latest/meta-data", "http://[::1]/x", "http://printer.local/x", "http://db.internal/x",
    "https://example.com:8443/x", "http://2130706433/x", "http://0x7f.0.0.1/x", "ftp://example.com/x",
    "file:///etc/passwd", "https://user:pass@example.com/x",
])
def test_private_and_unusual_destinations_are_refused(url):
    assert vr.public_url_error(url), url


@pytest.mark.parametrize("url", ["https://example.com/x", "http://static.cninfo.com.cn/a.PDF", "https://example.com:443/x",
                                 "https://www.analog.com/en/products/adar1000.html"])
def test_ordinary_public_urls_are_allowed(url):
    assert vr.public_url_error(url) is None


def test_a_hostname_that_resolves_to_a_private_address_is_refused():
    def resolve(host, port):
        return [(2, 1, 6, "", ("10.1.2.3", 0))]
    assert "解析到内网" in vr.public_url_error("https://innocent.example.com/x", resolve)
    assert vr.public_url_error("https://innocent.example.com/x", lambda h, p: [(2, 1, 6, "", ("93.184.216.34", 0))]) is None


def test_a_proxy_fake_ip_answer_is_not_mistaken_for_an_internal_host():
    """Found on a real run: behind a fake-ip proxy every domain resolves to 198.18.0.0/15 and everything was refused."""
    fake = lambda h, p: [(2, 1, 6, "", ("198.18.9.126", 0))]  # noqa: E731
    assert vr.public_url_error("https://www.youtube.com/oembed", fake) is None
    assert vr.public_url_error("http://198.18.9.126/x"), "the same address written in the URL itself is still refused"
    mixed = lambda h, p: [(2, 1, 6, "", ("198.18.9.126", 0)), (2, 1, 6, "", ("10.0.0.1", 0))]  # noqa: E731
    assert "解析到内网" in vr.public_url_error("https://example.com/x", mixed), "any private answer still refuses"


def test_a_page_candidate_pointing_inside_the_network_is_rejected_before_any_request():
    def fetch(url):
        raise AssertionError("must not be requested")
    c = cand(category="official", kind="page", ref="http://169.254.169.254/latest/meta-data", claimed_title="x",
             claimed_author="x", locator="p.1", access="公开", published="2024-01-01")
    r = run(c, fetch)
    assert r["status"] == "rejected"
    assert "内网" in r["reject_reason"] or "保留地址" in r["reject_reason"]


def test_a_redirect_into_the_internal_network_is_refused(monkeypatch):
    monkeypatch.setattr(vr.socket, "getaddrinfo", lambda h, p: [(2, 1, 6, "", ("93.184.216.34", 0))])
    handler = vr._SafeRedirect()
    req = urllib.request.Request("https://example.com/a")
    with pytest.raises(vr.Refused):
        handler.redirect_request(req, None, 302, "Found", {}, "http://169.254.169.254/latest/meta-data")


def test_a_safe_redirect_is_followed(monkeypatch):
    monkeypatch.setattr(vr.socket, "getaddrinfo", lambda h, p: [(2, 1, 6, "", ("93.184.216.34", 0))])
    new = vr._SafeRedirect().redirect_request(urllib.request.Request("https://example.com/a"), None, 302, "Found",
                                              {}, "https://example.com/b")
    assert new is not None and new.full_url == "https://example.com/b"


def test_a_refused_request_is_recorded_as_unreachable_never_pass():
    def fetch(url):
        raise vr.Refused("重定向到不允许的地址：内网")
    c = cand(category="official", kind="page", ref="https://example.com/doc/spec", claimed_title="x",
             claimed_author="x", locator="p.1", access="公开", published="2024-01-01")
    assert run(c, fetch)["identity"] == "unreachable"


# ---------- #6 清单结构：类型、枚举、唯一性，坏数据不能让检查崩溃 ----------

@pytest.mark.parametrize("data", [[], "x", None, 3, {"version": 1, "cutoff": TODAY, "scope": [], "records": {}}])
def test_a_wrongly_shaped_evidence_file_is_reported_not_a_crash(data):
    assert vr.check_evidence(data)


def test_non_object_records_and_scope_entries_are_reported():
    ev = evidence([REC, "oops", 3, None])
    ev["scope"]["video"] = "x"
    out = vr.check_evidence(ev)
    assert any("必须是对象" in e for e in out) and len(out) >= 3


def test_status_must_be_one_of_the_known_values_even_when_a_reason_is_given():
    assert any("status 须为" in e for e in vr.check_evidence(evidence([included_record(status="maybe", reject_reason="因为")])))


def test_category_and_kind_must_be_an_allowed_pair():
    out = vr.check_evidence(evidence([included_record(category="scholar", kind="youtube")]))
    assert any("只接受 kind doi" in e for e in out)
    assert any("category 须为" in e for e in vr.check_evidence(evidence([included_record(category="blog")])))


def test_null_and_blank_required_fields_are_reported():
    out = vr.check_evidence(evidence([included_record(author=None, title="  ", platform=5)]))
    assert sum("included 记录缺少" in e for e in out) >= 3


def test_duplicate_ids_urls_and_source_ids_are_reported():
    a, b = included_record(id="R1"), included_record(id="R1")
    out = vr.check_evidence(evidence([a, b]))
    assert any("id 重复" in e for e in out) and any("url 重复" in e for e in out) and any("source_id 重复" in e for e in out)


def test_verify_never_emits_an_included_record_without_a_source_id():
    r = run(cand(source_id="", published="2024-01-01"), make_fetch({"youtube.com/oembed": (200, yt())}))
    assert r["status"] == "rejected" and "source_id" in r["reject_reason"]


def test_two_candidates_with_the_same_url_keep_only_the_first():
    out = vr.verify_all({"scope": {}, "candidates": [cand(published="2024-01-01"), cand(published="2024-01-01", source_id="S8")]},
                        make_fetch({"youtube.com/oembed": (200, yt())}), TODAY)
    assert [r["status"] for r in out["records"]] == ["included", "rejected"]
    assert "重复" in out["records"][1]["reject_reason"]


def test_the_kind_must_fit_the_category_at_verification_time_too():
    r = run(cand(kind="doi", ref="10.1109/x.1"), make_fetch({}))
    assert r["status"] == "rejected" and "只接受类型" in r["reject_reason"]


# ---------- #7 网址规范化：按类型解析，线上线下同一套规则 ----------

def test_a_youtube_candidate_must_actually_be_a_youtube_url():
    r = run(cand(ref="https://evil.example/watch?v=dQw4w9WgXcQ"), make_fetch({}))
    assert r["status"] == "rejected" and "不是 YouTube 网址" in r["reject_reason"]


@pytest.mark.parametrize("ref", ["https://youtu.be/dQw4w9WgXcQ", "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=30s",
                                 "https://m.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"])
def test_equivalent_youtube_spellings_normalise_to_one_url(ref):
    assert vr.canonical("youtube", ref) == (YT_URL, "")


def test_a_bilibili_part_number_is_kept():
    assert vr.canonical("bilibili", "https://www.bilibili.com/video/BV1xx411c7mD?p=3")[0] == \
        "https://www.bilibili.com/video/BV1xx411c7mD?p=3"
    assert vr.canonical("bilibili", "https://www.bilibili.com/video/BV1xx411c7mD?p=1")[0] == \
        "https://www.bilibili.com/video/BV1xx411c7mD"
    assert vr.canonical("bilibili", "https://example.com/video/BV1xx411c7mD")[0] is None


def test_a_doi_may_be_given_bare_prefixed_or_as_a_url():
    want = "https://doi.org/10.1109/jssc.2021.1"
    for ref in ("10.1109/jssc.2021.1", "doi:10.1109/jssc.2021.1", "https://doi.org/10.1109/jssc.2021.1"):
        assert vr.canonical("doi", ref) == (want, "")
    assert vr.canonical("doi", "https://example.com/10.1109/x")[0] is None


def test_the_offline_check_enforces_the_same_canonical_shapes():
    for bad in ("https://youtu.be/dQw4w9WgXcQ", "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=3", "http://x.test/v"):
        assert any("规范形式" in e for e in vr.check_evidence(evidence([included_record(url=bad)]))), bad


def test_an_explicit_port_does_not_defeat_the_short_link_ban():
    assert vr.banned_url("https://b23.tv:443/x") and vr.banned_url("https://sub.b23.tv/x")


def test_an_ordinary_query_parameter_is_not_mistaken_for_a_search_page():
    assert vr.banned_url("https://example.com/doc?q=1&page=2") is None
    assert vr.banned_url("https://example.com/search?q=x")


# ---------- #8 作者与标题的比对要保守 ----------

def test_a_surname_shared_by_two_authors_cannot_disambiguate():
    two = crossref(authors=(("Jane", "Smith"), ("John", "Smith")))
    c = cand(category="scholar", kind="doi", ref="10.1109/x.1", claimed_title="A 4-channel beamformer IC",
             claimed_author="Smith", access="需机构权限", content_evidence=review("论文正文", "Fig. 3 给出单通道框图"))
    assert run(c, make_fetch({"api.crossref.org/works/": (200, two)}))["status"] == "rejected"
    c["claimed_author"] = "Jane Smith"
    assert run(c, make_fetch({"api.crossref.org/works/": (200, two)}))["status"] == "included"


def test_titles_that_normalise_to_nothing_never_match():
    c = cand(claimed_title="！！！")
    r = run(c, make_fetch({"youtube.com/oembed": (200, yt(title="？？？"))}))
    assert r["status"] == "rejected"


def test_a_channel_with_no_name_cannot_be_matched():
    r = run(cand(claimed_author=""), make_fetch({"youtube.com/oembed": (200, yt(channel=""))}))
    assert r["status"] == "rejected"


# ---------- #9 平台响应的边界情况 ----------

@pytest.mark.parametrize("code,identity", [(-412, "unreachable"), (-799, "unreachable"), (62002, "fail"), (-404, "fail")])
def test_bilibili_codes_are_mapped_explicitly(code, identity):
    c = cand(kind="bilibili", ref="BV1xx411c7mD", claimed_author="器件拆解君")
    assert run(c, make_fetch({"x/web-interface/view": (200, bili(code=code))}))["identity"] == identity


@pytest.mark.parametrize("body", ["[]", '"x"', "{}", '{"code":0}', '{"code":0,"data":null}', '{"message":{"title":3}}'])
def test_an_unexpected_json_shape_is_unreachable_not_a_crash(body):
    for fetch in (make_fetch({"x/web-interface/view": (200, body)}), make_fetch({"api.crossref.org/works/": (200, body)}),
                  make_fetch({"youtube.com/oembed": (200, body)})):
        for c in (cand(kind="bilibili", ref="BV1xx411c7mD"), cand(category="scholar", kind="doi", ref="10.1109/x.1"), cand()):
            assert run(c, fetch)["status"] == "rejected"


def test_an_unknown_charset_falls_back_to_utf8():
    assert vr._decode("中文".encode("utf-8"), "x-no-such-charset") == "中文"


# ---------- #10 PDF 的判定与提取 ----------

def fake_pdf(monkeypatch, *, returncode=0, stdout="x" * 300, which="/usr/bin/pdftotext"):
    monkeypatch.setattr(vr, "fetch_bytes", lambda url, **kw: (200, b"%PDF-1.7", "utf-8"))
    monkeypatch.setattr(vr.shutil, "which", lambda name: which)
    monkeypatch.setattr(vr.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, returncode, stdout.encode(), b""))


def test_pdftotext_failure_is_not_taken_for_an_empty_but_valid_document(monkeypatch):
    fake_pdf(monkeypatch, returncode=1)
    with pytest.raises(OSError, match="退出码"):
        vr.pdf_text("https://x.test/a.pdf")


def test_a_scanned_pdf_with_no_extractable_text_needs_manual_verification(monkeypatch):
    fake_pdf(monkeypatch, stdout="  ")
    with pytest.raises(OSError, match="扫描件"):
        vr.pdf_text("https://x.test/a.pdf")


def test_a_missing_extractor_is_unreachable_not_a_pass(monkeypatch):
    fake_pdf(monkeypatch, which=None)
    with pytest.raises(OSError, match="pdftotext"):
        vr.pdf_text("https://x.test/a.pdf")


def test_extracted_text_is_returned_when_everything_worked(monkeypatch):
    fake_pdf(monkeypatch, stdout="封面 " * 100)
    assert vr.pdf_text("https://x.test/a.pdf").startswith("封面")


# ---------- #11 证据清单不保存签名、令牌或私密内容 ----------

@pytest.mark.parametrize("url", ["https://example.com/doc?token=abc", "https://example.com/doc?X-Amz-Signature=1",
                                 "https://example.com/doc?id=1&sig=zz", "https://example.com/doc?access_token=q"])
def test_signed_or_tokenised_urls_are_refused(url):
    c = cand(category="official", kind="page", ref=url, claimed_title="x", claimed_author="x", locator="p.1",
             access="公开", published="2024-01-01")
    r = run(c, make_fetch({}))
    assert r["status"] == "rejected" and "签名或令牌" in r["reject_reason"]
    assert any("签名或令牌" in e for e in vr.check_evidence(evidence([included_record(kind="page", category="official", url=url)])))


def test_diagnostics_are_length_capped():
    r = run(cand(), make_fetch({"youtube.com/oembed": OSError("x" * 5000)}))
    assert len(r["reject_reason"]) < 400 and len(r["identity_note"]) <= 200


# ---------- #12 记录稳定的账号或学者标识 ----------

def test_a_youtube_channel_url_and_a_bilibili_uploader_id_are_recorded():
    y = run(cand(published="2024-01-01"), make_fetch({"youtube.com/oembed": (
        200, '{"title":"CMOS 波束成形芯片原理","author_name":"某某大学微波实验室","author_url":"https://www.youtube.com/@lab"}')}))
    assert y["author_ref"] == "https://www.youtube.com/@lab"
    b = run(cand(kind="bilibili", ref="BV1xx411c7mD", claimed_title="T/R 组件封装工艺", claimed_author="器件拆解君"),
            make_fetch({"x/web-interface/view": (200, '{"code":0,"data":{"title":"T/R 组件封装工艺","owner":{"name":"器件拆解君","mid":123},"pubdate":1700000000}}')}))
    assert b["author_ref"] == "https://space.bilibili.com/123"


def test_an_orcid_is_recorded_for_the_named_author_when_crossref_has_one():
    body = ('{"message":{"title":["A 4-channel beamformer IC"],"publisher":"IEEE","issued":{"date-parts":[[2021]]},'
            '"author":[{"given":"Jane","family":"Smith","ORCID":"http://orcid.org/0000-0001-2345-6789"},'
            '{"given":"Gabriel","family":"Rebeiz"}]}}')
    c = cand(category="scholar", kind="doi", ref="10.1109/x.1", claimed_title="A 4-channel beamformer IC",
             claimed_author="Jane Smith", access="需机构权限", content_evidence=review("论文正文", "Fig. 3 给出单通道框图"))
    r = run(c, make_fetch({"api.crossref.org/works/": (200, body)}))
    assert r["status"] == "included" and r["author_ref"] == "http://orcid.org/0000-0001-2345-6789"
