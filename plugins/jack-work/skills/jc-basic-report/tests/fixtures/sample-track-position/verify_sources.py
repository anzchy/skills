#!/usr/bin/env python3
"""Verify the sample's sources and quotes against the live pages (how sources.verified.json was made).

For each source: fetch it with the skill's own fetcher (public hosts only, retries, PDFs via pdftotext), check that the
page title (or the PDF cover) matches the claimed title, and keep the visible text. For each quote the research agent gave
(claims, specs, chain, market): check that it really occurs in the visible text of one of the sources it is attributed to
(whitespace and punctuation ignored). A quote that is not found is not used in the report.

This only proves that the words are on the page. Whether they *support* the sentence written from them is a human's call.

    python3 verify_sources.py track_candidates.json -o sources.verified.json [--dump-texts DIR]

Needs network (and pdftotext for PDFs); the pages change over time, so a rerun on another day can differ.
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import verify_resources as vr  # noqa: E402


def fetch_text(url):
    """(state, title, text, note)"""
    meta = vr.meta_page(vr.default_fetch, url)
    if meta["state"] != vr.PASS:
        return meta["state"], "", "", meta.get("note", "")
    return vr.PASS, meta.get("title", ""), meta.get("text", ""), meta.get("note", "") + (" [pdf]" if meta.get("is_pdf") else "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("candidates", type=Path)
    ap.add_argument("-o", "--out", type=Path, required=True)
    ap.add_argument("--dump-texts", type=Path, help="write each source's visible text here for inspection")
    a = ap.parse_args()
    d = json.loads(a.candidates.read_text(encoding="utf-8"))
    today = dt.date.today().isoformat()
    texts, sources = {}, []
    for s in d["sources"]:
        err = vr.public_url_error(s["url"]) or vr.sensitive_param(s["url"]) or vr.banned_url(s["url"])
        if err:
            state, title, text, note = vr.UNREACHABLE, "", "", f"网址不合规：{err}"
        else:
            state, title, text, note = fetch_text(s["url"])
        claimed = s["title"]
        if state == vr.PASS:
            if "[pdf]" in note:
                title_ok = bool(vr.norm(claimed)) and vr.norm(claimed) in vr.norm(text[:5000])
                shown = "（PDF 封面）"
            else:
                t, c = vr.norm(title), vr.norm(claimed)
                title_ok = bool(t) and bool(c) and (c in t or t in c)
                shown = title
        else:
            title_ok, shown = False, ""
        texts[s["id"]] = text if state == vr.PASS else ""
        sources.append({"id": s["id"], "url": s["url"], "claimed_title": claimed, "page_title": shown, "state": state,
                        "title_ok": title_ok, "note": note, "tier": s["tier"], "origin": s.get("origin"),
                        "date": s.get("date"), "publisher": s.get("publisher"), "verified_at": today,
                        "text_len": len(texts[s["id"]])})
        print(f"{s['id']:>4} {state:11} title_ok={title_ok!s:5} len={len(texts[s['id']]):>7}  {claimed[:50]}  {note[:50]}")

    quotes = []

    def add(kind, ref, src_ids, quote):
        """A quote counts as found when it occurs in ANY of the sources it is attributed to."""
        if not quote:
            return
        ids = [x for x in (src_ids if isinstance(src_ids, list) else [src_ids]) if x]
        hit = [sid for sid in ids if vr.norm(quote) and vr.norm(quote) in vr.norm(texts.get(sid, ""))]
        quotes.append({"kind": kind, "ref": ref, "src": ids, "found_in": hit, "found": bool(hit), "quote": quote})

    for c in d.get("claims", []):
        add("claim", c["text"][:60], c.get("src", []), c.get("quote"))
    for sp in d.get("specs", []):
        add("spec", f"{sp['company']} {sp['model']} {sp['metric']}", sp.get("src"), sp.get("quote"))
    for ch in d.get("chain", []):
        for side in ("domestic", "foreign"):
            blk = ch.get(side) or {}
            add("chain", f"{ch['node']}/{side}", blk.get("src", []), blk.get("quote"))
    for m in d.get("market", []):
        add("market", f"{m['item']}", m.get("src"), m.get("quote"))
    if a.dump_texts:
        a.dump_texts.mkdir(parents=True, exist_ok=True)
        for sid, t in texts.items():
            (a.dump_texts / f"{sid}.txt").write_text(t, encoding="utf-8")
    print(f"\nquotes found in their source: {sum(q['found'] for q in quotes)}/{len(quotes)}")
    a.out.write_text(json.dumps({"verified_at": today, "sources": sources, "quotes": quotes}, ensure_ascii=False, indent=1) + "\n",
                     encoding="utf-8")


if __name__ == "__main__":
    main()
