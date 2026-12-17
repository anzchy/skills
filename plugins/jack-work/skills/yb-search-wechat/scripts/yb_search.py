"""yb-search-wechat: search WeChat articles on 元宝搜索 through playwright-cli."""
import argparse
import os
import re
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path


class StateStore:
    """Where the logged-in browser storage state (cookies) is kept between runs."""

    def __init__(self, home=None):
        if home is None:
            env = os.environ.get("YB_SEARCH_HOME")
            home = Path(env) if env else Path.home() / ".cache" / "yb-search-wechat"
        self.home = Path(home)
        self.home.mkdir(parents=True, exist_ok=True)
        self.path = self.home / "state.json"

    def has_state(self):
        return self.path.is_file() and self.path.stat().st_size > 0

    def discard(self):
        self.path.unlink(missing_ok=True)

_HEADER = re.compile(r'^\s*- link "(.+?) http://mp\.weixin\.qq\.com (\d{4}-\d\d-\d\d)"')
_LINK = re.compile(r'^\s*- link "(.*?)" \[ref=e\d+\] \[cursor=pointer\]:?$')
_URL = re.compile(r"^\s*- /url: (\S+)")


def parse_snapshot(text):
    lines = text.split("\n")
    items = []
    for i, line in enumerate(lines):
        m = _HEADER.match(line)
        if not m:
            continue
        url = ""
        if i + 1 < len(lines):
            u = _URL.match(lines[i + 1])
            url = u.group(1) if u else ""
        title = ""
        for j in range(i + 1, min(i + 12, len(lines))):
            t = _LINK.match(lines[j])
            if t and "http://mp.weixin.qq.com 20" not in t.group(1):
                title = t.group(1)
                break
        items.append(
            {"date": m.group(2), "account": m.group(1), "title": title, "url": url}
        )
    if items:
        return {"state": "results", "items": items}
    if "请登录后继续查看内容" in text:
        return {"state": "login_wall", "items": []}
    return {"state": "empty", "items": []}


SEARCH_URL = "https://so.qq.com/isearch?tab=weixin_article&query="
_SNAP_PATH = re.compile(r"\[Snapshot\]\((.+?)\)")
_SNAP_INLINE = re.compile(r"```yaml\n(.*?)\n```", re.S)
_SEARCH_BOX = re.compile(r'textbox "搜索关键词" \[ref=(e\d+)\]')


def search_url(keyword):
    return SEARCH_URL + urllib.parse.quote(keyword)


def _pw(*args):
    proc = subprocess.run(["playwright-cli", *args], capture_output=True, text=True)
    return proc.stdout + proc.stderr


def _snapshot():
    """`playwright-cli snapshot` prints the page yaml inline; other commands link a file."""
    out = _pw("snapshot")
    inline = _SNAP_INLINE.search(out)
    if inline:
        return inline.group(1)
    m = _SNAP_PATH.search(out)
    if not m:
        raise RuntimeError("playwright-cli gave no snapshot:\n" + out[:500])
    return Path(m.group(1)).read_text(encoding="utf-8")


def _settle(seconds):
    if not os.environ.get("YB_SEARCH_NO_SLEEP"):
        time.sleep(seconds)


LOGIN_EXIT = 3


class LoginRequired(Exception):
    pass


def _collect(keyword, page):
    """Turn the freshly loaded page into results.

    A wall (or a page that has not rendered) is retried once by typing the keyword
    into the page's own search box; a wall that survives the retry needs a login.
    """
    result = parse_snapshot(page)
    if result["state"] == "results":
        return result
    box = _SEARCH_BOX.search(page)
    if box:
        _pw("fill", box.group(1), keyword)
        _pw("press", "Enter")
        _settle(4)
        result = parse_snapshot(_snapshot())
    if result["state"] == "login_wall":
        raise LoginRequired()
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description="Search WeChat articles via 元宝搜索.")
    ap.add_argument("keyword")
    ap.add_argument("--headless", action="store_true", help="no browser window (default: headed)")
    ap.add_argument(
        "--after-login",
        action="store_true",
        help="the user has just logged in in the already-open browser: save cookies, then search",
    )
    args = ap.parse_args(argv)

    store = StateStore()
    url = search_url(args.keyword)
    try:
        if args.after_login:
            if parse_snapshot(_snapshot())["state"] == "login_wall":
                raise LoginRequired()
            _pw("state-save", str(store.path))
            _pw("goto", url)
        else:
            _pw("open", *([] if args.headless else ["--headed"]), url)
            if store.has_state():
                _pw("state-load", str(store.path))
                _pw("goto", url)
        _settle(4)
        result = _collect(args.keyword, _snapshot())
    except LoginRequired:
        store.discard()
        print(
            "需要登录: 请在已打开的浏览器窗口里登录元宝/微信，登录完成后运行:\n"
            f"  yb_search.py --after-login {args.keyword!r}",
            file=sys.stderr,
        )
        return LOGIN_EXIT
    for n, it in enumerate(result["items"], 1):
        print(f"{n}. [{it['date']}] {it['account']} | {it['title']}")
        print(f"   {it['url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
