#!/usr/bin/env python3
"""附录 C 资源的验证与证据清单（evidence.json）。

两个子命令：

  verify  候选清单.json -o evidence.json   联网核对身份，写出证据清单
  check   evidence.json [--html 报告.src.html]   离线检查结构（build.py 也会调用）

设计原则（见 references/outline.md 附录 C 与 SKILL.md「资源验证」）：

* 失败即关闭：身份和用途都有证据的条目才算 included，其余一律 rejected，不写进报告。
* 状态码不足为凭：YouTube 走 oEmbed，B 站走公开 view 接口，论文走 Crossref，
  普通网页比对标题并排除软 404。
* 环境不可达（无外网、被风控、限流）返回 unreachable，绝不返回 pass。
* 联网只发生在 verify；build.py 与测试只读 evidence.json，可以离线重放。
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable

CATEGORIES = ("video", "scholar", "official")
CATEGORY_LABEL = {"video": "C.1 视频与博主", "scholar": "C.2 学者与代表作", "official": "C.3 工艺图与官方资料"}
ACCESS = ("公开", "需机构权限", "海外平台")
PASS, FAIL, UNREACHABLE = "pass", "fail", "unreachable"

BANNED_HOSTS = ("b23.tv", "t.cn", "bit.ly", "tinyurl.com", "goo.gl")
BANNED_PATTERNS = (
    (re.compile(r"(?:google|bing|baidu|sogou)\.[a-z.]+/(?:search|url|link|s\?)", re.I), "搜索跳转链接"),
    (re.compile(r"mp\.weixin\.qq\.com/s\?", re.I), "微信临时链接"),
    (re.compile(r"[?&](?:q|wd|query|keyword)=", re.I), "搜索结果页链接"),
)
BV = re.compile(r"BV[0-9A-Za-z]{10}")
YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
DOI = re.compile(r"10\.\d{4,9}/\S+")
SOFT_404 = re.compile(r"404|not found|page not found|页面不存在|视频不见了|内容不存在|已被删除|已下架|please log ?in|请登录|sign in", re.I)

VIDEO_BASIS = ("字幕", "章节")
TIMEPOINT = re.compile(r"\d{1,2}:\d{2}")

REQUIRED_INCLUDED = ("category", "kind", "url", "title", "author", "platform", "learn", "locator",
                     "access", "published", "verified_at", "source_id")

# fetch(url) -> (http_status, body_text). Raises OSError on network failure.
Fetch = Callable[[str], "tuple[int, str]"]


TRANSIENT = (429, 502, 503, 504)
RETRIES = 2  # 有限次重试：限流和临时故障多等一会儿常能恢复，仍失败就如实记为 unreachable


def _fetch_once(url: str, timeout: float) -> "tuple[int, bytes, str]":
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (resource-verifier)"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(30_000_000), r.headers.get_content_charset() or "utf-8"
    except urllib.error.HTTPError as e:
        return e.code, b"", "utf-8"
    except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as e:
        raise OSError(str(e)) from e


def fetch_bytes(url: str, timeout: float = 30.0, sleep: Callable[[float], None] = time.sleep) -> "tuple[int, bytes, str]":
    for attempt in range(RETRIES + 1):
        status, body, charset = _fetch_once(url, timeout)
        if status not in TRANSIENT or attempt == RETRIES:
            return status, body, charset
        sleep(2.0 * (attempt + 1))
    raise AssertionError("unreachable")


def default_fetch(url: str, timeout: float = 15.0) -> "tuple[int, str]":
    status, body, charset = fetch_bytes(url, timeout)
    return status, body[:2_000_000].decode(charset, "replace")


def pdf_text(url: str) -> str:
    """PDF 没有 <title>：下载后用 pdftotext 取全文（封面标题在开头）。
    资源不存在抛 FileNotFoundError（记为 fail）；缺 pdftotext 或下载失败抛 OSError（记为不可达）。"""
    status, body, _ = fetch_bytes(url)
    if status in (404, 410):
        raise FileNotFoundError(f"HTTP {status}")
    if status != 200:
        raise OSError(f"HTTP {status}")
    if not shutil.which("pdftotext"):
        raise OSError("缺少 pdftotext，无法核对 PDF 标题")
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "x.pdf"
        f.write_bytes(body)
        out = subprocess.run(["pdftotext", str(f), "-"], capture_output=True, timeout=120)
    return out.stdout.decode("utf-8", "replace")


# ---------- 规范化与网址 ----------

def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "").casefold()
    return re.sub(r"[\W_]+", "", s)


def banned_url(url: str) -> "str | None":
    host = urllib.parse.urlparse(url).netloc.lower()
    if any(host == h or host.endswith("." + h) for h in BANNED_HOSTS):
        return f"禁用短链（{host}）"
    for pat, why in BANNED_PATTERNS:
        if pat.search(url):
            return why
    return None


def canonical(kind: str, ref: str) -> "tuple[str | None, str]":
    """返回 (规范网址, 错误说明)。"""
    ref = (ref or "").strip()
    if not ref:
        return None, "缺少 ref"
    if kind != "doi":
        bad = banned_url(ref) if ref.startswith("http") else None
        if bad:
            return None, bad
    if kind == "youtube":
        m = re.search(r"(?:v=|youtu\.be/|embed/)([A-Za-z0-9_-]{11})", ref)
        vid = m.group(1) if m else (ref if YT_ID.match(ref) else None)
        return (f"https://www.youtube.com/watch?v={vid}", "") if vid else (None, "无法解析 YouTube 视频 ID")
    if kind == "bilibili":
        m = BV.search(ref)
        return (f"https://www.bilibili.com/video/{m.group(0)}", "") if m else (None, "无法解析 BV 号")
    if kind == "doi":
        m = DOI.search(ref)
        return (f"https://doi.org/{m.group(0)}", "") if m else (None, "无法解析 DOI")
    if kind == "page":
        if not ref.startswith("https://") and not ref.startswith("http://"):
            return None, "page 类型需要完整网址"
        return ref, ""
    return None, f"未知类型 {kind}"


# ---------- 各平台身份核对（第一层：元数据）----------

def _get_json(fetch: Fetch, url: str) -> "tuple[str, dict | None, str]":
    try:
        status, body = fetch(url)
    except OSError as e:
        return UNREACHABLE, None, f"网络不可达：{e}"
    if status in (404, 410):
        return FAIL, None, f"HTTP {status}（资源不存在或已下架）"
    if status != 200:
        return UNREACHABLE, None, f"HTTP {status}（风控、限流或权限限制，无法核对）"
    try:
        return PASS, json.loads(body), ""
    except ValueError:
        return UNREACHABLE, None, "返回内容不是 JSON（可能是风控页）"


def meta_youtube(fetch: Fetch, url: str) -> dict:
    api = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(url, safe="")
    st, data, why = _get_json(fetch, api)
    if st != PASS:
        return {"state": st, "note": why}
    return {"state": PASS, "title": data.get("title", ""), "author": data.get("author_name", ""),
            "published": "", "platform": "YouTube", "note": "oEmbed"}


def meta_bilibili(fetch: Fetch, url: str) -> dict:
    bvid = BV.search(url).group(0)
    st, data, why = _get_json(fetch, f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}")
    if st != PASS:
        return {"state": st, "note": why}
    if data.get("code") != 0:
        return {"state": FAIL, "note": f"B 站接口 code={data.get('code')}（视频不存在或不可见）"}
    d = data["data"]
    pub = dt.datetime.fromtimestamp(d["pubdate"], dt.timezone.utc).strftime("%Y-%m-%d") if d.get("pubdate") else ""
    return {"state": PASS, "title": d.get("title", ""), "author": d.get("owner", {}).get("name", ""),
            "published": pub, "platform": "B 站", "note": "x/web-interface/view"}


def meta_doi(fetch: Fetch, url: str) -> dict:
    doi = url.split("doi.org/", 1)[1]
    st, data, why = _get_json(fetch, "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="/"))
    if st != PASS:
        return {"state": st, "note": why}
    m = data.get("message", {})
    authors = [(a.get("given", "") + " " + a.get("family", "")).strip() for a in m.get("author", [])]
    year = (m.get("issued", {}).get("date-parts") or [[None]])[0][0]
    return {"state": PASS, "title": (m.get("title") or [""])[0], "authors": authors,
            "author": "; ".join(authors), "published": str(year or ""),
            "platform": m.get("publisher", "") or "DOI", "note": "Crossref"}


def meta_pdf(url: str) -> dict:
    try:
        text = pdf_text(url)
    except FileNotFoundError as e:
        return {"state": FAIL, "note": str(e)}
    except (OSError, subprocess.SubprocessError) as e:
        return {"state": UNREACHABLE, "note": f"无法读取 PDF：{e}"}
    return {"state": PASS, "title": "", "author": "", "published": "", "platform": "", "text": text,
            "is_pdf": True, "note": "pdftotext 取文，封面标题比对"}


def meta_page(fetch: Fetch, url: str, expect_terms: list) -> dict:
    try:
        status, body = fetch(url)
    except OSError as e:
        return {"state": UNREACHABLE, "note": f"网络不可达：{e}"}
    if status in (404, 410):
        return {"state": FAIL, "note": f"HTTP {status}"}
    if status != 200:
        return {"state": UNREACHABLE, "note": f"HTTP {status}（风控、限流或权限限制，无法核对）"}
    m = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
    title = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
    text = re.sub(r"<[^>]+>", " ", body)
    return {"state": PASS, "title": title, "author": "", "published": "", "platform": "",
            "text": text, "note": "HTTP 200 + 标题比对"}


# ---------- 核对一条候选 ----------

NAME_SEP = re.compile(r"\s*(?:[;,，；、/&]|\band\b)\s*", re.I)


def authors_match(claimed: str, meta: dict) -> bool:
    """论文：候选可写一位或多位作者（逗号、分号、and 分隔），每一位都必须是该作品的作者；
    视频：频道名或 UP 主须与平台逐字一致。"""
    if not claimed:
        return False
    if "authors" in meta:
        names = [n for n in NAME_SEP.split(claimed) if n.strip()]
        known = [(norm(a), norm(a.split()[-1] if a.split() else "")) for a in meta["authors"]]
        return bool(names) and all(any(norm(n) in pair for pair in known) for n in names)
    return norm(claimed) == norm(meta.get("author", ""))


def verify_one(cand: dict, fetch: Fetch, today: str) -> dict:
    kind, cat = cand.get("kind", ""), cand.get("category", "")
    rec = {"category": cat, "kind": kind, "learn": cand.get("learn", ""), "locator": cand.get("locator", ""),
           "access": cand.get("access", ""), "source_id": cand.get("source_id", ""), "verified_at": today,
           "title": cand.get("claimed_title", ""), "author": cand.get("claimed_author", ""),
           "url": "", "platform": "", "published": "", "identity": FAIL, "identity_note": "",
           "content": "pending", "content_basis": "", "status": "rejected", "reject_reason": ""}

    def reject(why: str, identity: "str | None" = None) -> dict:
        rec["reject_reason"] = why
        if identity:
            rec["identity"] = identity
        return rec

    if cat not in CATEGORIES:
        return reject(f"未知分类 {cat}")
    url, err = canonical(kind, cand.get("ref", ""))
    if not url:
        return reject(err)
    rec["url"] = url
    expect = [t for t in cand.get("expect_terms", []) if t]
    if kind == "youtube":
        meta = meta_youtube(fetch, url)
    elif kind == "bilibili":
        meta = meta_bilibili(fetch, url)
    elif kind == "doi":
        meta = meta_doi(fetch, url)
    elif urllib.parse.urlparse(url).path.lower().endswith(".pdf"):
        meta = meta_pdf(url)
    else:
        meta = meta_page(fetch, url, expect)
    rec["identity_note"] = meta.get("note", "")
    if meta["state"] == UNREACHABLE:
        return reject("环境不可达，未核对（不能当作通过）：" + meta.get("note", ""), UNREACHABLE)
    if meta["state"] == FAIL:
        return reject("资源不存在或已下架：" + meta.get("note", ""), FAIL)

    claimed_title = cand.get("claimed_title", "")
    if kind == "page":
        text = meta.pop("text", "")
        if meta.get("is_pdf"):
            # PDF 没有 <title>：候选标题须出现在封面（全文开头），不做软 404 判断
            ok_title = bool(norm(claimed_title)) and norm(claimed_title) in norm(text[:5000])
            shown_title = "（PDF 封面）"
        else:
            ok_title = bool(norm(claimed_title)) and (norm(claimed_title) in norm(meta["title"])
                                                      or norm(meta["title"]) in norm(claimed_title) and norm(meta["title"]))
            shown_title = meta["title"]
            if SOFT_404.search(meta["title"]) and not (expect and all(t.casefold() in text.casefold() for t in expect)):
                return reject("疑似软 404 或登录页（标题含 404/登录等，且未命中关键词）", FAIL)
        if not ok_title:
            return reject(f"标题与候选不一致：页面为「{shown_title}」，候选为「{claimed_title}」", FAIL)
        if expect and all(t.casefold() in text.casefold() for t in expect):
            rec["content"], rec["content_basis"] = PASS, "页面正文命中关键词：" + "、".join(expect)
        rec["title"] = claimed_title if meta.get("is_pdf") else meta["title"]
        rec["author"] = cand.get("claimed_author", "")
        rec["platform"] = cand.get("platform", "") or urllib.parse.urlparse(url).netloc
    else:
        if norm(claimed_title) != norm(meta["title"]):
            return reject(f"标题与候选不一致：平台为「{meta['title']}」，候选为「{claimed_title}」", FAIL)
        if not authors_match(cand.get("claimed_author", ""), meta):
            return reject(f"作者/频道与候选不一致：平台为「{meta.get('author', '')}」，候选为"
                          f"「{cand.get('claimed_author', '')}」（同名作者须另行消歧）", FAIL)
        rec["title"], rec["author"] = meta["title"], cand.get("claimed_author") or meta["author"]
        rec["platform"], rec["published"] = meta["platform"], meta.get("published", "")
    rec["identity"] = PASS

    ev = cand.get("content_evidence") or {}
    if ev.get("basis") and ev.get("note") and rec["content"] != PASS:
        rec["content"], rec["content_basis"] = PASS, f"{ev['basis']}：{ev['note']}"
    if rec["content"] != PASS:
        return reject("身份已核对，但没有证据证明内容支撑推荐理由（缺 content_evidence 或 expect_terms 未命中）")
    if not rec["locator"]:
        return reject("缺少 locator（视频时间点、章节或页码）")
    if kind in ("youtube", "bilibili"):
        # 简介只能说明作者想讲什么，不能证明视频真的讲了：视频的用途证据必须是字幕或章节，并给出时间点
        if rec["content_basis"].split("：", 1)[0] not in VIDEO_BASIS:
            return reject("视频的用途证据须是字幕或章节（简介、标题不算）；B 站字幕需登录时，宁可剔除并写缺口")
        if not TIMEPOINT.search(rec["locator"]):
            return reject("视频的 locator 须含时间点（如 03:10）")
    if rec["access"] not in ACCESS:
        return reject(f"访问条件须为 {'/'.join(ACCESS)}")
    if not rec["published"]:
        rec["published"] = cand.get("published", "")
    if not rec["published"]:
        return reject("缺少发布日期（平台未返回且候选未提供）")
    rec["status"] = "included"
    return rec


def verify_all(doc: dict, fetch: Fetch, today: "str | None" = None) -> dict:
    today = today or dt.date.today().isoformat()
    records = [verify_one(c, fetch, today) for c in doc.get("candidates", [])]
    for i, r in enumerate(records, 1):
        r["id"] = f"R{i}"
    return {"version": 1, "cutoff": doc.get("cutoff", today), "scope": doc.get("scope", {}), "records": records}


# ---------- 离线结构检查 ----------

DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PUBLISHED = re.compile(r"^\d{4}(?:-\d{2}(?:-\d{2})?)?$")
SRC_REF = re.compile(r"〔(S\d+)〕")


def appendix_c_html(html: str) -> str:
    m = re.search(r'<h2 id="sr"[^>]*>.*?(?=<h2[\s>]|<div class="report-footer"|</main>)', html, re.S)
    return m.group(0) if m else ""


def check_evidence(data: dict, html: "str | None" = None) -> "list[str]":
    errs: list[str] = []
    if data.get("version") != 1:
        errs.append("evidence.json：version 必须为 1")
    if not DATE.match(str(data.get("cutoff", ""))):
        errs.append("evidence.json：cutoff 须为 YYYY-MM-DD")
    scope = data.get("scope", {})
    for cat in CATEGORIES:
        s = scope.get(cat) or {}
        if not s.get("search_scope"):
            errs.append(f"scope.{cat}：缺少 search_scope（检索范围）")
        if not DATE.match(str(s.get("cutoff", ""))):
            errs.append(f"scope.{cat}：缺少 cutoff（YYYY-MM-DD）")
        if not isinstance(s.get("gaps"), list):
            errs.append(f"scope.{cat}：gaps 必须是列表（没有缺口写 []）")
    included = {c: [] for c in CATEGORIES}
    for r in data.get("records", []):
        rid = r.get("id", "?")
        if r.get("status") != "included":
            if not r.get("reject_reason"):
                errs.append(f"{rid}：rejected 记录缺少 reject_reason")
            continue
        for k in REQUIRED_INCLUDED:
            if not str(r.get(k, "")).strip():
                errs.append(f"{rid}：included 记录缺少 {k}")
        if r.get("identity") != PASS:
            errs.append(f"{rid}：identity 必须为 pass，实际 {r.get('identity')!r}")
        if r.get("content") != PASS:
            errs.append(f"{rid}：content 必须为 pass，实际 {r.get('content')!r}")
        if r.get("access") not in ACCESS:
            errs.append(f"{rid}：access 须为 {'/'.join(ACCESS)}")
        if r.get("published") and not PUBLISHED.match(str(r["published"])):
            errs.append(f"{rid}：published 须为 YYYY、YYYY-MM 或 YYYY-MM-DD（论文常只有年份）")
        if r.get("verified_at") and not DATE.match(str(r["verified_at"])):
            errs.append(f"{rid}：verified_at 须为 YYYY-MM-DD")
        bad = banned_url(r.get("url", ""))
        if bad:
            errs.append(f"{rid}：网址不合规（{bad}）")
        if r.get("category") in included:
            included[r["category"]].append(r)
    if html is not None:
        sc = appendix_c_html(html)
        if not sc:
            errs.append("报告里没有附录 C（<h2 id=\"sr\">）")
        for ref in sorted(set(SRC_REF.findall(sc))):
            if not re.search(rf'<li id="{ref}"', html):
                errs.append(f"附录 C 引用〔{ref}〕，附录 B 里没有对应条目")
        for cat, recs in included.items():
            for r in recs:
                if not re.search(rf'<li id="{r["source_id"]}"', html):
                    errs.append(f"{r.get('id')}：source_id {r['source_id']} 在附录 B 里没有对应条目")
                if r["url"] not in sc:
                    errs.append(f"{r.get('id')}：网址未出现在附录 C（{r['url']}）")
            if not recs and sc and "[DATA NEEDED" not in section_for(sc, cat):
                errs.append(f"{CATEGORY_LABEL[cat]}：没有合格条目，却没有写 [DATA NEEDED] 缺口")
    return errs


def section_for(sc_html: str, cat: str) -> str:
    """取附录 C 里 C.1/C.2/C.3 对应的 h3 到下一个 h3 之间的 HTML。"""
    tag = CATEGORY_LABEL[cat].split()[0]
    m = re.search(rf"<h3[^>]*>\s*{re.escape(tag)}.*?(?=<h3[\s>]|\Z)", sc_html, re.S)
    return m.group(0) if m else ""


# ---------- 命令行 ----------

def main(argv: "list[str]") -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verify", help="联网核对候选清单，写出 evidence.json")
    v.add_argument("candidates", type=Path)
    v.add_argument("-o", "--out", type=Path, required=True)
    c = sub.add_parser("check", help="离线检查 evidence.json 的结构")
    c.add_argument("evidence", type=Path)
    c.add_argument("--html", type=Path, help="同时检查与报告源文件的引用关系")
    a = ap.parse_args(argv)
    if a.cmd == "verify":
        out = verify_all(json.loads(a.candidates.read_text(encoding="utf-8")), default_fetch)
        a.out.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        recs = out["records"]
        inc = sum(r["status"] == "included" for r in recs)
        unr = sum(r["identity"] == UNREACHABLE for r in recs)
        print(f"通过 {inc} 条，剔除 {len(recs) - inc} 条（其中环境不可达 {unr} 条）→ {a.out}")
        for r in recs:
            if r["status"] != "included":
                print(f"  - {r['id']} {r['title'] or r['url']}：{r['reject_reason']}")
        return 0
    data = json.loads(a.evidence.read_text(encoding="utf-8"))
    html = a.html.read_text(encoding="utf-8") if a.html else None
    errs = check_evidence(data, html)
    for e in errs:
        print("ERROR: " + e, file=sys.stderr)
    print("OK" if not errs else f"FAIL {len(errs)}")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
