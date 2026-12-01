#!/usr/bin/env python3
"""附录 C 资源的验证与证据清单（evidence.json）。

两个子命令：

  verify  候选清单.json -o evidence.json   联网核对身份，写出证据清单
  check   evidence.json [--html 报告.src.html]   离线检查结构与报告的对应关系（build.py 也会调用）

设计原则（见 references/outline.md 附录 C 与 SKILL.md「资源验证」）：

* 失败即关闭：身份和用途都有证据的条目才算 included，其余一律 rejected，不写进报告。
* 脚本只能证明“身份”（这个资源存在、标题与作者对得上）。“用途”（内容真的支撑推荐理由）
  脚本无法判断，所以必须有一条可追责的审核记录：谁（reviewer）、何时（reviewed_at）、
  看了哪一段（basis + note + locator）。没有就不通过；有了也不代表脚本核对过内容。
* 状态码不足为凭：YouTube 走 oEmbed，B 站走公开 view 接口，论文走 Crossref，
  普通网页与 PDF 比对标题、取可见文字、排除软 404 与登录页。
* 环境不可达（无外网、被风控、限流、拒绝访问）返回 unreachable，绝不返回 pass。
* 出站请求只发往公开网址：拒绝内网与保留地址、非标准端口、带账号密码或令牌的网址，
  并逐跳检查重定向。
* 联网只发生在 verify；build.py 与测试只读 evidence.json，可以离线重放。
"""
from __future__ import annotations

import argparse
import codecs
import datetime as dt
import ipaddress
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
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable

CATEGORIES = ("video", "scholar", "official")
CATEGORY_LABEL = {"video": "C.1 视频与博主", "scholar": "C.2 学者与代表作", "official": "C.3 工艺图与官方资料"}
KIND_FOR = {"video": ("youtube", "bilibili"), "scholar": ("doi",), "official": ("page",)}
STATUSES = ("included", "rejected")
ACCESS = ("公开", "需机构权限", "海外平台")
PASS, FAIL, UNREACHABLE = "pass", "fail", "unreachable"

BANNED_HOSTS = ("b23.tv", "t.cn", "bit.ly", "tinyurl.com", "goo.gl")
SEARCH_ENGINES = ("google.", "bing.", "baidu.", "sogou.", "duckduckgo.")
SENSITIVE_PARAM = re.compile(r"^(?:token|access_token|sig|signature|key|apikey|api_key|auth|session|sessionid|"
                             r"expires|policy|x-amz-.*|x-goog-.*)$", re.I)
BV = re.compile(r"BV[0-9A-Za-z]{10}")
YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
DOI_PLAIN = re.compile(r"^10\.\d{4,9}/[^\s<>\"]+$")
SOFT_404 = re.compile(r"404|not found|page not found|页面不存在|视频不见了|内容不存在|已被删除|已下架|"
                      r"please log ?in|请登录|sign in|access denied|forbidden", re.I)
LOGIN_WALL = re.compile(r"请登录|登录后|立即登录|sign in|log ?in|captcha|验证码|access denied|forbidden|"
                        r"subscribe to continue|订阅后|enable javascript", re.I)
LOGIN_WALL_MAX_TEXT = 1500  # 可见文字很少又带登录提示：大概率是登录页或拦截页

CANON = {
    "youtube": re.compile(r"^https://www\.youtube\.com/watch\?v=[A-Za-z0-9_-]{11}$"),
    "bilibili": re.compile(r"^https://www\.bilibili\.com/video/BV[0-9A-Za-z]{10}(?:\?p=\d{1,3})?$"),
    "doi": re.compile(r"^https://doi\.org/10\.\d{4,9}/\S+$"),
}

VIDEO_BASIS = ("字幕", "章节")
TIMEPOINT = re.compile(r"\d{1,2}:\d{2}")
MIN_NOTE, NOTE_MAX = 12, 400  # 备注写要点和关键原话，不粘贴大段原文
BILI_GONE = {-404, 62002, 62004, 62012}  # 视频不存在、不可见、审核中；其余非零码（风控等）记为不可达

REQUIRED_INCLUDED = ("category", "kind", "url", "title", "author", "platform", "learn", "locator", "access",
                     "published", "verified_at", "source_id", "content_basis", "reviewed_by", "reviewed_at")

# fetch(url) -> (http_status, body_text). Raises OSError on network failure.
Fetch = Callable[[str], "tuple[int, str]"]

TRANSIENT = (429, 500, 502, 503, 504)
RETRIES = 2  # 有限次重试：限流和临时故障多等一会儿常能恢复，仍失败就如实记为 unreachable
TEXT_CAP, PDF_CAP = 2_000_000, 40_000_000


# 代理工具（Clash 等）的 fake-ip 模式会把所有域名解析到 198.18.0.0/15（RFC 2544 保留段），真实地址由代理解析。
# 只对 DNS 解析结果放行这一段，否则在这类环境里所有请求都会被当成内网拒绝；网址里直接写这个段的 IP 仍然拒绝。
# 局限：此时真实目的地对我们不可见，出站策略要靠代理本身。
FAKE_IP_NET = ipaddress.ip_network("198.18.0.0/15")


class Refused(OSError):
    """主动拒绝（内网地址、危险重定向、响应过大）：不重试，记为不可达。"""


# ---------- 网址安全 ----------

def public_url_error(url: str, resolve: "Callable | None" = None) -> "str | None":
    """出站网址必须是公开的 http(s) 网址。resolve 给定时还检查 DNS 解析结果（只在真正联网时传入）。"""
    p = urllib.parse.urlparse(url)
    if p.scheme not in ("http", "https"):
        return "只允许 http/https"
    if p.username or p.password:
        return "网址含用户名或密码"
    host = (p.hostname or "").lower()
    if not host:
        return "缺少主机名"
    try:
        port = p.port
    except ValueError:
        return "端口非法"
    if port not in (None, 80, 443):
        return f"不允许非标准端口 {port}"
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal", ".lan", ".home.arpa")):
        return f"内网主机名 {host}"
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
        if re.fullmatch(r"[0-9a-fx.]+", host):
            return f"非常规 IP 写法 {host}"
    if ip is not None and not ip.is_global:
        return f"内网或保留地址 {host}"
    if ip is None and resolve is not None:
        try:
            infos = resolve(host, None)
        except OSError:
            return None  # 解析失败交给请求本身报错
        for info in infos:
            addr = ipaddress.ip_address(info[4][0].split("%")[0])
            if not addr.is_global and addr not in FAKE_IP_NET:
                return f"主机 {host} 解析到内网或保留地址 {addr}"
    return None


def sensitive_param(url: str) -> "str | None":
    for k, _ in urllib.parse.parse_qsl(urllib.parse.urlparse(url).query, keep_blank_values=True):
        if SENSITIVE_PARAM.match(k):
            return f"网址含签名或令牌参数 {k}，不得写入证据清单"
    return None


def banned_url(url: str) -> "str | None":
    p = urllib.parse.urlparse(url)
    host = (p.hostname or "").lower()
    if any(host == h or host.endswith("." + h) for h in BANNED_HOSTS):
        return f"禁用短链（{host}）"
    if any(host.startswith(e) or f".{e}" in host for e in SEARCH_ENGINES) and re.match(r"^/(?:search|url|link|s)\b", p.path):
        return "搜索跳转链接"
    if "/search" in p.path.lower():
        return "搜索结果页链接"
    if host == "mp.weixin.qq.com" and (p.query or p.path.startswith("/s")):
        return "微信临时链接"
    return None


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        err = public_url_error(urllib.parse.urljoin(req.full_url, newurl), socket.getaddrinfo)
        if err:
            raise Refused(f"重定向到不允许的地址：{err}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_SafeRedirect)


# ---------- 抓取 ----------

def _fetch_once(url: str, timeout: float, limit: int) -> "tuple[int, bytes, str, bool]":
    """返回 (状态码, 内容, 字符集, 是否被截断)。"""
    err = public_url_error(url, socket.getaddrinfo)
    if err:
        raise Refused(f"拒绝请求：{err}")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (resource-verifier)"})
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            body = r.read(limit + 1)
            return r.status, body[:limit], r.headers.get_content_charset() or "utf-8", len(body) > limit
    except urllib.error.HTTPError as e:
        return e.code, b"", "utf-8", False
    except Refused:
        raise
    except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as e:
        reason = e.reason if isinstance(getattr(e, "reason", None), Refused) else None
        if reason:
            raise reason from e
        raise OSError(str(e)) from e


def fetch_bytes(url: str, timeout: float = 30.0, sleep: Callable[[float], None] = time.sleep,
                limit: int = TEXT_CAP, strict: bool = False) -> "tuple[int, bytes, str]":
    """带有限次重试：超时、连接错误和 429/5xx 都重试，仍失败就抛出或返回最后一次的状态。
    strict=True 时响应超过 limit 视为被截断而拒绝（PDF 用）。"""
    for attempt in range(RETRIES + 1):
        try:
            status, body, charset, truncated = _fetch_once(url, timeout, limit)
        except Refused:
            raise
        except OSError:
            if attempt == RETRIES:
                raise
            sleep(2.0 * (attempt + 1))
            continue
        if status in TRANSIENT and attempt < RETRIES:
            sleep(2.0 * (attempt + 1))
            continue
        if truncated and strict:
            raise Refused("响应超过大小上限，内容被截断，无法可靠核对")
        return status, body, charset
    raise AssertionError("unreachable")


def _decode(body: bytes, charset: str) -> str:
    try:
        codecs.lookup(charset)
    except LookupError:
        charset = "utf-8"
    return body.decode(charset, "replace")


def default_fetch(url: str, timeout: float = 15.0) -> "tuple[int, str]":
    status, body, charset = fetch_bytes(url, timeout)
    return status, _decode(body, charset)


def pdf_text(url: str) -> str:
    """PDF 没有 <title>：下载后用 pdftotext 取全文（封面标题在开头）。
    资源不存在抛 FileNotFoundError（记为 fail）；缺 pdftotext、下载失败、被截断、提取不到文字抛 OSError（记为不可达）。"""
    status, body, _ = fetch_bytes(url, limit=PDF_CAP, strict=True)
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
    if out.returncode != 0:
        raise OSError(f"pdftotext 退出码 {out.returncode}，无法提取文字")
    text = out.stdout.decode("utf-8", "replace")
    if len(text.strip()) < 200:
        raise OSError("PDF 提取不到足够文字（可能是扫描件），需人工核对")
    return text


# ---------- 规范化与网址 ----------

def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "").casefold()
    return re.sub(r"[\W_]+", "", s)


def valid_date(s: object) -> bool:
    if not isinstance(s, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return False
    try:
        dt.date.fromisoformat(s)
    except ValueError:
        return False
    return True


PUBLISHED = re.compile(r"^\d{4}(?:-\d{2}(?:-\d{2})?)?$")


def canonical(kind: str, ref: str) -> "tuple[str | None, str]":
    """按类型解析并返回 (规范网址, 错误说明)。"""
    ref = (ref or "").strip()
    if not ref:
        return None, "缺少 ref"
    is_url = ref.lower().startswith(("http://", "https://"))
    if is_url:
        bad = banned_url(ref)
        if bad:
            return None, bad
    p = urllib.parse.urlparse(ref) if is_url else None
    host = (p.hostname or "").lower() if p else ""
    if kind == "youtube":
        if is_url:
            if host not in ("youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"):
                return None, f"不是 YouTube 网址（{host}）"
            vid = (urllib.parse.parse_qs(p.query).get("v") or [""])[0] if host != "youtu.be" else p.path.strip("/")
            m = re.fullmatch(r"(?:embed/)?([A-Za-z0-9_-]{11})", vid or p.path.lstrip("/"))
            vid = m.group(1) if m else ""
        else:
            vid = ref if YT_ID.match(ref) else ""
        return (f"https://www.youtube.com/watch?v={vid}", "") if vid else (None, "无法解析 YouTube 视频 ID")
    if kind == "bilibili":
        part = ""
        if is_url:
            if host not in ("bilibili.com", "www.bilibili.com", "m.bilibili.com"):
                return None, f"不是 B 站网址（{host}）"
            m = re.search(r"/video/(BV[0-9A-Za-z]{10})", p.path)
            n = (urllib.parse.parse_qs(p.query).get("p") or [""])[0]
            part = f"?p={int(n)}" if n.isdigit() and int(n) > 1 else ""
        else:
            m = BV.fullmatch(ref)
        return (f"https://www.bilibili.com/video/{m.group(1) if is_url else m.group(0)}{part}", "") if m \
            else (None, "无法解析 BV 号")
    if kind == "doi":
        doi = ref
        if is_url:
            if host not in ("doi.org", "dx.doi.org"):
                return None, f"不是 DOI 网址（{host}）"
            doi = urllib.parse.unquote(p.path.lstrip("/"))
        doi = re.sub(r"^doi:\s*", "", doi, flags=re.I)
        return (f"https://doi.org/{doi}", "") if DOI_PLAIN.match(doi) else (None, "无法解析 DOI")
    if kind == "page":
        if not is_url:
            return None, "page 类型需要完整网址"
        err = public_url_error(ref) or sensitive_param(ref)
        return (None, err) if err else (ref, "")
    return None, f"未知类型 {kind}"


# ---------- 各平台身份核对（第一层：元数据）----------

def _get_json(fetch: Fetch, url: str) -> "tuple[str, dict | None, str]":
    try:
        status, body = fetch(url)
    except Refused as e:
        return UNREACHABLE, None, str(e)
    except OSError as e:
        return UNREACHABLE, None, f"网络不可达：{e}"
    if status in (404, 410):
        return FAIL, None, f"HTTP {status}（资源不存在或已下架）"
    if status != 200:
        return UNREACHABLE, None, f"HTTP {status}（风控、限流或权限限制，无法核对）"
    try:
        data = json.loads(body)
    except ValueError:
        return UNREACHABLE, None, "返回内容不是 JSON（可能是风控页）"
    if not isinstance(data, dict):
        return UNREACHABLE, None, "返回的 JSON 结构不符合预期"
    return PASS, data, ""


def meta_youtube(fetch: Fetch, url: str) -> dict:
    api = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(url, safe="")
    st, data, why = _get_json(fetch, api)
    if st != PASS:
        return {"state": st, "note": why}
    return {"state": PASS, "title": str(data.get("title", "")), "author": str(data.get("author_name", "")),
            "author_ref": str(data.get("author_url", "")), "published": "", "platform": "YouTube", "note": "oEmbed"}


def meta_bilibili(fetch: Fetch, url: str) -> dict:
    bvid = BV.search(url).group(0)
    st, data, why = _get_json(fetch, f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}")
    if st != PASS:
        return {"state": st, "note": why}
    code = data.get("code")
    if code in BILI_GONE:
        return {"state": FAIL, "note": f"B 站接口 code={code}（视频不存在、不可见或审核中）"}
    if code != 0:
        return {"state": UNREACHABLE, "note": f"B 站接口 code={code}（多为风控或限流，无法核对）"}
    d = data["data"]
    pub = dt.datetime.fromtimestamp(d["pubdate"], dt.timezone.utc).strftime("%Y-%m-%d") if d.get("pubdate") else ""
    mid = d.get("owner", {}).get("mid")
    return {"state": PASS, "title": str(d.get("title", "")), "author": str(d.get("owner", {}).get("name", "")),
            "author_ref": f"https://space.bilibili.com/{mid}" if mid else "", "published": pub,
            "platform": "B 站", "note": "x/web-interface/view"}


def meta_doi(fetch: Fetch, url: str) -> dict:
    doi = url.split("doi.org/", 1)[1]
    st, data, why = _get_json(fetch, "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="/"))
    if st != PASS:
        return {"state": st, "note": why}
    m = data["message"]
    people = [(((a.get("given") or "") + " " + (a.get("family") or "")).strip(), a.get("ORCID", "")) for a in m.get("author", [])]
    year = (m.get("issued", {}).get("date-parts") or [[None]])[0][0]
    return {"state": PASS, "title": str((m.get("title") or [""])[0]), "authors": [n for n, _ in people],
            "orcids": {n: o for n, o in people if o}, "author": "; ".join(n for n, _ in people),
            "published": str(year or ""), "platform": str(m.get("publisher", "") or "DOI"), "note": "Crossref"}


class _Visible(HTMLParser):
    """取网页的标题与可见文字：不含脚本、样式、隐藏元素；记录是否有密码框。"""
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack: list[bool] = []
        self.skip = 0
        self.in_title = False
        self.title = ""
        self.parts: list[str] = []
        self.password = False

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "input" and a.get("type", "").lower() == "password":
            self.password = True
        if tag in self.VOID:
            return
        hide = (tag in ("script", "style", "noscript", "template") or "hidden" in a or a.get("aria-hidden") == "true"
                or bool(re.search(r"display\s*:\s*none|visibility\s*:\s*hidden", a.get("style", ""), re.I)))
        self.stack.append(hide)
        self.skip += hide
        if tag == "title":
            self.in_title = True

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        if self.stack:
            self.skip -= self.stack.pop()
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        elif not self.skip:
            self.parts.append(data)

    def visible_text(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self.parts)).strip()


def meta_pdf(url: str) -> dict:
    try:
        text = pdf_text(url)
    except FileNotFoundError as e:
        return {"state": FAIL, "note": str(e)}
    except (OSError, subprocess.SubprocessError) as e:
        return {"state": UNREACHABLE, "note": f"无法读取 PDF：{e}"}
    return {"state": PASS, "title": "", "author": "", "published": "", "platform": "", "text": text,
            "is_pdf": True, "note": "pdftotext 取文，封面标题比对"}


def meta_page(fetch: Fetch, url: str) -> dict:
    try:
        status, body = fetch(url)
    except Refused as e:
        return {"state": UNREACHABLE, "note": str(e)}
    except OSError as e:
        return {"state": UNREACHABLE, "note": f"网络不可达：{e}"}
    if status in (404, 410):
        return {"state": FAIL, "note": f"HTTP {status}"}
    if status != 200:
        return {"state": UNREACHABLE, "note": f"HTTP {status}（风控、限流或权限限制，无法核对）"}
    if body.startswith("%PDF-"):  # 按内容判断，不看后缀：无后缀的 PDF 也走 PDF 路径
        return meta_pdf(url)
    v = _Visible()
    v.feed(body)
    title, text = re.sub(r"\s+", " ", v.title).strip(), v.visible_text()
    return {"state": PASS, "title": title, "author": "", "published": "", "platform": "", "text": text,
            "password": v.password, "note": "HTTP 200 + 标题比对 + 可见文字"}


# ---------- 核对一条候选 ----------

NAME_SEP = re.compile(r"\s*(?:[;,，；、/&]|\band\b)\s*", re.I)


def authors_match(claimed: str, meta: dict) -> bool:
    """论文：候选可写一位或多位作者（逗号、分号、and 分隔），每一位都必须是该作品的作者。
    只写姓氏时，该姓氏在作者列表里必须唯一，否则无法消歧、不通过。视频：频道名须与平台逐字一致。"""
    if not (claimed or "").strip():
        return False
    if "authors" in meta:
        names = [n.strip() for n in NAME_SEP.split(claimed) if n.strip()]
        if not names:
            return False
        full = [norm(a) for a in meta["authors"]]
        family = [norm(a.split()[-1]) for a in meta["authors"] if a.split()]
        for n in names:
            key = norm(n)
            if not key:
                return False
            if key in full:
                continue
            if " " not in n and family.count(key) == 1:
                continue
            return False
        return True
    return bool(norm(meta.get("author", ""))) and norm(claimed) == norm(meta.get("author", ""))


def _orcids(claimed: str, meta: dict) -> str:
    found = [meta["orcids"][a] for a in meta.get("authors", []) if a in meta.get("orcids", {})
             and (norm(a) in [norm(n) for n in NAME_SEP.split(claimed)] or norm(a.split()[-1]) in [norm(n) for n in NAME_SEP.split(claimed)])]
    return "; ".join(found)


def verify_one(cand: dict, fetch: Fetch, today: str) -> dict:
    kind, cat = cand.get("kind", ""), cand.get("category", "")
    rec = {"category": cat, "kind": kind, "learn": str(cand.get("learn", "")), "locator": str(cand.get("locator", "")),
           "access": cand.get("access", ""), "source_id": str(cand.get("source_id", "")), "verified_at": today,
           "title": str(cand.get("claimed_title", "")), "author": str(cand.get("claimed_author", "")),
           "author_ref": "", "url": "", "platform": "", "published": "", "identity": FAIL, "identity_note": "",
           "content": "pending", "content_basis": "", "reviewed_by": "", "reviewed_at": "",
           "status": "rejected", "reject_reason": ""}

    def reject(why: str, identity: "str | None" = None) -> dict:
        rec["reject_reason"] = why
        if identity:
            rec["identity"] = identity
        return rec

    if cat not in CATEGORIES:
        return reject(f"未知分类 {cat}")
    if kind not in KIND_FOR[cat]:
        return reject(f"分类 {cat} 只接受类型 {'/'.join(KIND_FOR[cat])}，收到 {kind!r}")
    url, err = canonical(kind, cand.get("ref", ""))
    if not url:
        return reject(err)
    rec["url"] = url
    expect = [t for t in cand.get("expect_terms", []) if isinstance(t, str) and t]
    try:
        if kind == "youtube":
            meta = meta_youtube(fetch, url)
        elif kind == "bilibili":
            meta = meta_bilibili(fetch, url)
        elif kind == "doi":
            meta = meta_doi(fetch, url)
        else:
            meta = meta_page(fetch, url)
    except (KeyError, TypeError, ValueError, AttributeError, IndexError, LookupError) as e:
        return reject(f"平台返回格式异常，未核对（{type(e).__name__}）", UNREACHABLE)
    rec["identity_note"] = str(meta.get("note", ""))[:200]
    if meta["state"] == UNREACHABLE:
        return reject("环境不可达，未核对（不能当作通过）：" + str(meta.get("note", ""))[:200], UNREACHABLE)
    if meta["state"] == FAIL:
        return reject("资源不存在或已下架：" + str(meta.get("note", ""))[:200], FAIL)

    claimed_title = str(cand.get("claimed_title", ""))
    supplementary = ""
    if kind == "page":
        text = meta.pop("text", "")
        if meta.get("is_pdf"):
            # PDF 没有 <title>：候选标题须出现在封面（全文开头）
            ok_title = bool(norm(claimed_title)) and norm(claimed_title) in norm(text[:5000])
            shown_title = "（PDF 封面）"
        else:
            if SOFT_404.search(meta["title"]):
                return reject(f"疑似软 404 或拦截页（标题「{meta['title']}」）", FAIL)
            if meta.get("password") or (LOGIN_WALL.search(text) and len(text) < LOGIN_WALL_MAX_TEXT):
                return reject("疑似登录页或访问受限（可见文字很少且带登录提示），即使标题和关键词相符也不通过", FAIL)
            t, c = norm(meta["title"]), norm(claimed_title)
            ok_title = bool(t) and bool(c) and (c in t or t in c)
            shown_title = meta["title"]
        if not ok_title:
            return reject(f"标题与候选不一致：页面为「{shown_title}」，候选为「{claimed_title}」", FAIL)
        if expect and all(t.casefold() in text.casefold() for t in expect):
            supplementary = "；可见正文命中关键词：" + "、".join(expect)
        rec["title"] = claimed_title if meta.get("is_pdf") else meta["title"]
        rec["author"] = str(cand.get("claimed_author", ""))
        rec["platform"] = str(cand.get("platform", "")) or urllib.parse.urlparse(url).netloc
    else:
        if not norm(meta["title"]) or norm(claimed_title) != norm(meta["title"]):
            return reject(f"标题与候选不一致：平台为「{meta['title']}」，候选为「{claimed_title}」", FAIL)
        if not authors_match(cand.get("claimed_author", ""), meta):
            return reject(f"作者/频道与候选不一致（或姓氏不唯一、无法消歧）：平台为「{meta.get('author', '')}」，候选为"
                          f"「{cand.get('claimed_author', '')}」", FAIL)
        rec["title"], rec["author"] = meta["title"], str(cand.get("claimed_author") or meta["author"])
        rec["author_ref"] = meta.get("author_ref") or _orcids(str(cand.get("claimed_author", "")), meta)
        rec["platform"], rec["published"] = meta["platform"], meta.get("published", "")
    rec["identity"] = PASS

    # 用途：脚本无法判断内容是否支撑推荐理由，所以必须有可追责的审核记录
    ev = cand.get("content_evidence")
    ev = ev if isinstance(ev, dict) else {}
    basis, note = str(ev.get("basis", "")).strip(), str(ev.get("note", "")).strip()
    reviewer, reviewed_at = str(ev.get("reviewer", "")).strip(), ev.get("reviewed_at", "")
    missing = [k for k, ok in (("basis", bool(basis)), (f"note（至少 {MIN_NOTE} 字）", len(note) >= MIN_NOTE),
                               ("reviewer", bool(reviewer)), ("reviewed_at（YYYY-MM-DD）", valid_date(reviewed_at))) if not ok]
    if missing:
        return reject("身份已核对，但缺少用途的审核记录：content_evidence 需含 basis、note、reviewer、reviewed_at；缺 "
                      + "、".join(missing) + "。脚本无法判断内容是否支撑推荐理由，关键词命中也不能代替审核")
    if len(note) > NOTE_MAX:
        return reject(f"content_evidence.note 超过 {NOTE_MAX} 字：写要点和关键原话，不要粘贴大段原文")
    rec["content"], rec["content_basis"] = PASS, f"{basis}：{note}{supplementary}"
    rec["reviewed_by"], rec["reviewed_at"] = reviewer, reviewed_at
    if not rec["locator"]:
        return reject("缺少 locator（视频时间点、章节或页码）")
    if kind in ("youtube", "bilibili"):
        # 简介只能说明作者想讲什么，不能证明视频真的讲了：视频的用途证据必须是字幕或章节，并给出时间点
        if basis not in VIDEO_BASIS:
            return reject("视频的用途证据须是字幕或章节（简介、标题不算）；B 站字幕需登录时，宁可剔除并写缺口")
        if not TIMEPOINT.search(rec["locator"]):
            return reject("视频的 locator 须含时间点（如 03:10）")
    if rec["access"] not in ACCESS:
        return reject(f"访问条件须为 {'/'.join(ACCESS)}")
    if not rec["published"]:
        rec["published"] = str(cand.get("published", ""))
    if not rec["published"]:
        return reject("缺少发布日期（平台未返回且候选未提供）")
    if not PUBLISHED.match(rec["published"]):
        return reject("发布日期须为 YYYY、YYYY-MM 或 YYYY-MM-DD")
    if not re.fullmatch(r"S\d+", rec["source_id"]):
        return reject("缺少 source_id（先在附录 B 分配来源编号 S数字，再验证）")
    rec["status"] = "included"
    return rec


def verify_all(doc: dict, fetch: Fetch, today: "str | None" = None) -> dict:
    today = today or dt.date.today().isoformat()
    records, seen = [], set()
    for c in doc.get("candidates", []):
        r = verify_one(c, fetch, today)
        if r["status"] == "included":
            if r["url"] in seen:
                r["status"], r["reject_reason"] = "rejected", "与前面的候选网址重复"
            seen.add(r["url"])
        records.append(r)
    for i, r in enumerate(records, 1):
        r["id"] = f"R{i}"
    return {"version": 1, "cutoff": doc.get("cutoff", today), "scope": doc.get("scope", {}), "records": records}


# ---------- 报告 HTML 解析（用真正的解析器，不靠子串）----------

SRC_REF = re.compile(r"〔(S\d+)〕")


class _Report(HTMLParser):
    """从报告源文件里取出：附录 C 的标题数量、各 h3 小节、每个 <tr> 的链接与引用，以及附录 B 的来源条目。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.sr_count = 0
        self.in_sr = False
        self.h2_stack = 0
        self.cur_h3: "dict | None" = None
        self.h3s: list[dict] = []
        self.rows: list[dict] = []
        self.loose_links: list[str] = []
        self.cur_row: "dict | None" = None
        self.sr_text: list[str] = []
        self.sources: dict[str, str] = {}
        self._ol_sources = 0
        self._ol_depth = 0
        self._li: "tuple[str, list[str]] | None" = None
        self._in_h3 = False

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "h2":
            self.in_sr = a.get("id") == "sr"
            self.sr_count += self.in_sr
            self.cur_h3 = None
        elif tag == "div" and "report-footer" in a.get("class", "").split():
            self.in_sr = False
        elif tag == "ol":
            self._ol_depth += 1
            if "sources" in a.get("class", "").split():
                self._ol_sources = self._ol_depth
        elif tag == "li" and self._ol_sources and a.get("id"):
            self._li = (a["id"], [])
        if not self.in_sr:
            return
        if tag == "h3":
            self._in_h3 = True
            self.cur_h3 = {"title": "", "text": []}
            self.h3s.append(self.cur_h3)
        elif tag == "tr":
            self.cur_row = {"hrefs": [], "text": [], "section": (self.cur_h3 or {}).get("title", "")}
            self.rows.append(self.cur_row)
        elif tag == "a" and a.get("href"):
            (self.cur_row["hrefs"] if self.cur_row is not None else self.loose_links).append(a["href"])

    def handle_endtag(self, tag):
        if tag == "h3":
            self._in_h3 = False
        elif tag == "tr":
            self.cur_row = None
        elif tag == "ol":
            if self._ol_sources == self._ol_depth:
                self._ol_sources = 0
            self._ol_depth = max(0, self._ol_depth - 1)
        elif tag == "li" and self._li:
            self.sources[self._li[0]] = "".join(self._li[1])
            self._li = None

    def handle_data(self, data):
        if self._li:
            self._li[1].append(data)
        if not self.in_sr:
            return
        self.sr_text.append(data)
        if self._in_h3 and self.cur_h3 is not None:
            self.cur_h3["title"] += data
        if self.cur_h3 is not None:
            self.cur_h3["text"].append(data)
        if self.cur_row is not None:
            self.cur_row["text"].append(data)


def parse_report(html: str) -> _Report:
    p = _Report()
    p.feed(html)
    p.close()
    return p


def has_resources_appendix(html: str) -> bool:
    """报告是否含附录 C「直观认知资源」（<h2 id="sr">，引号、属性顺序、空白不限）。"""
    return parse_report(html).sr_count > 0


# ---------- 离线结构检查 ----------

def _nonblank(v: object) -> bool:
    return isinstance(v, str) and bool(v.strip())


def check_evidence(data: object, html: "str | None" = None) -> "list[str]":
    errs: list[str] = []
    if not isinstance(data, dict):
        return ["evidence.json：顶层必须是对象"]
    if data.get("version") != 1:
        errs.append("evidence.json：version 必须为 1")
    if not valid_date(data.get("cutoff")):
        errs.append("evidence.json：cutoff 须为有效的 YYYY-MM-DD")
    scope = data.get("scope")
    if not isinstance(scope, dict):
        errs.append("evidence.json：scope 必须是对象")
        scope = {}
    for cat in CATEGORIES:
        s = scope.get(cat)
        if not isinstance(s, dict):
            errs.append(f"scope.{cat}：必须是对象（含 search_scope、cutoff、gaps）")
            continue
        if not _nonblank(s.get("search_scope")):
            errs.append(f"scope.{cat}：缺少 search_scope（检索范围）")
        if not valid_date(s.get("cutoff")):
            errs.append(f"scope.{cat}：缺少 cutoff（有效的 YYYY-MM-DD）")
        if not isinstance(s.get("gaps"), list) or not all(_nonblank(g) for g in s["gaps"]):
            errs.append(f"scope.{cat}：gaps 必须是非空字符串的列表（没有缺口写 []）")
    records = data.get("records")
    if not isinstance(records, list):
        errs.append("evidence.json：records 必须是列表")
        records = []
    included: dict[str, list[dict]] = {c: [] for c in CATEGORIES}
    ids: set[str] = set()
    for idx, r in enumerate(records):
        if not isinstance(r, dict):
            errs.append(f"records[{idx}]：必须是对象")
            continue
        rid = str(r.get("id") or f"records[{idx}]")
        if not _nonblank(r.get("id")):
            errs.append(f"{rid}：缺少 id")
        elif r["id"] in ids:
            errs.append(f"{rid}：id 重复")
        ids.add(str(r.get("id")))
        if r.get("status") not in STATUSES:
            errs.append(f"{rid}：status 须为 {'/'.join(STATUSES)}，实际 {r.get('status')!r}")
            continue
        if r["status"] == "rejected":
            if not _nonblank(r.get("reject_reason")):
                errs.append(f"{rid}：rejected 记录缺少 reject_reason")
            continue
        for k in REQUIRED_INCLUDED:
            if not _nonblank(r.get(k)):
                errs.append(f"{rid}：included 记录缺少 {k}")
        cat, kind = r.get("category"), r.get("kind")
        if cat not in CATEGORIES:
            errs.append(f"{rid}：category 须为 {'/'.join(CATEGORIES)}")
        elif kind not in KIND_FOR[cat]:
            errs.append(f"{rid}：category {cat} 只接受 kind {'/'.join(KIND_FOR[cat])}，实际 {kind!r}")
        if r.get("identity") != PASS:
            errs.append(f"{rid}：identity 必须为 pass，实际 {r.get('identity')!r}")
        if r.get("content") != PASS:
            errs.append(f"{rid}：content 必须为 pass，实际 {r.get('content')!r}")
        if r.get("access") not in ACCESS:
            errs.append(f"{rid}：access 须为 {'/'.join(ACCESS)}")
        if _nonblank(r.get("published")) and not PUBLISHED.match(r["published"]):
            errs.append(f"{rid}：published 须为 YYYY、YYYY-MM 或 YYYY-MM-DD（论文常只有年份）")
        for k in ("verified_at", "reviewed_at"):
            if _nonblank(r.get(k)) and not valid_date(r[k]):
                errs.append(f"{rid}：{k} 须为有效的 YYYY-MM-DD")
        if _nonblank(r.get("source_id")) and not re.fullmatch(r"S\d+", r["source_id"]):
            errs.append(f"{rid}：source_id 须形如 S12")
        if isinstance(r.get("content_basis"), str) and len(r["content_basis"]) > NOTE_MAX + 80:
            errs.append(f"{rid}：content_basis 过长（疑似粘贴原文）")
        url = r.get("url")
        if _nonblank(url):
            shape = CANON.get(kind)
            if shape is not None and not shape.match(url):
                errs.append(f"{rid}：网址不是 {kind} 的规范形式：{url}")
            if kind == "page":
                bad = public_url_error(url) or sensitive_param(url)
                if bad:
                    errs.append(f"{rid}：网址不合规（{bad}）")
            bad = banned_url(url)
            if bad:
                errs.append(f"{rid}：网址不合规（{bad}）")
        if cat in included:
            included[cat].append(r)
    flat = [r for rs in included.values() for r in rs]
    for key in ("url", "source_id"):
        seen: set[str] = set()
        for r in flat:
            v = r.get(key)
            if _nonblank(v) and v in seen:
                errs.append(f"{r.get('id')}：included 记录里 {key} 重复（{v}）")
            seen.add(str(v))
    if html is not None:
        errs += _check_against_report(included, flat, html)
    return errs


def _check_against_report(included: "dict[str, list[dict]]", flat: "list[dict]", html: str) -> "list[str]":
    errs: list[str] = []
    rep = parse_report(html)
    if rep.sr_count == 0:
        return ["报告里没有附录 C（<h2 id=\"sr\">）"]
    if rep.sr_count > 1:
        errs.append(f"报告里有 {rep.sr_count} 个附录 C（<h2 id=\"sr\">），应当只有一个")
    by_url = {r["url"]: r for r in flat if _nonblank(r.get("url"))}
    linked: dict[str, int] = {}
    for href in rep.loose_links:
        errs.append(f"附录 C 里有表格之外的链接：{href}（每条资源必须是表格里的一行）")
    for row in rep.rows:
        text = "".join(row["text"])
        cites = set(SRC_REF.findall(text))
        if not row["hrefs"]:
            if cites:
                errs.append(f"附录 C 的一行引用了〔{'〕〔'.join(sorted(cites))}〕却没有链接：{text.strip()[:40]}")
            continue
        for href in row["hrefs"]:
            rec = by_url.get(href)
            if rec is None:
                errs.append(f"附录 C 的链接不在已核验清单里（或 href 与核验网址不一致）：{href}")
                continue
            linked[href] = linked.get(href, 0) + 1
            if cites != {rec["source_id"]}:
                errs.append(f"{rec['id']}：该行引用〔{'〕〔'.join(sorted(cites)) or '无'}〕，"
                            f"应当只引用〔{rec['source_id']}〕")
            label = CATEGORY_LABEL.get(rec["category"], "").split()[0]
            if label and not row["section"].strip().startswith(label):
                errs.append(f"{rec['id']}：属于 {label}，却出现在小节「{row['section'].strip()[:20]}」")
    for r in flat:
        n = linked.get(r.get("url"), 0)
        if n != 1:
            errs.append(f"{r.get('id')}：已核验的网址应在附录 C 里恰好作为一行的链接出现一次，实际 {n} 次（{r.get('url')}）")
        src = rep.sources.get(str(r.get("source_id")))
        if src is None:
            errs.append(f"{r.get('id')}：source_id {r.get('source_id')} 在附录 B 里没有对应条目（须是 ol.sources 里的 li）")
        elif r.get("url") not in src:
            errs.append(f"{r.get('id')}：附录 B 的〔{r['source_id']}〕条目里没有写出该资源的网址")
    for ref in sorted(set(SRC_REF.findall("".join(rep.sr_text)))):
        if ref not in rep.sources:
            errs.append(f"附录 C 引用〔{ref}〕，附录 B 里没有对应条目")
    for cat, recs in included.items():
        label = CATEGORY_LABEL[cat]
        sec = next((h for h in rep.h3s if h["title"].strip().startswith(label.split()[0])), None)
        if sec is None:
            errs.append(f"附录 C 缺少小节「{label}」")
        elif not recs and "[DATA NEEDED" not in "".join(sec["text"]):
            errs.append(f"{label}：没有合格条目，却没有写 [DATA NEEDED] 缺口")
    return errs


# ---------- 命令行 ----------

def main(argv: "list[str]") -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verify", help="联网核对候选清单，写出 evidence.json")
    v.add_argument("candidates", type=Path)
    v.add_argument("-o", "--out", type=Path, required=True)
    c = sub.add_parser("check", help="离线检查 evidence.json 的结构与报告的对应关系")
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
    try:
        data = json.loads(a.evidence.read_text(encoding="utf-8"))
    except ValueError as e:
        print(f"ERROR: evidence.json 不是合法 JSON：{e}", file=sys.stderr)
        return 1
    html = a.html.read_text(encoding="utf-8") if a.html else None
    errs = check_evidence(data, html)
    for e in errs:
        print("ERROR: " + e, file=sys.stderr)
    print("OK" if not errs else f"FAIL {len(errs)}")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
