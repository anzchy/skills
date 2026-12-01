"""Seam: the `sample-track-position` fixture (issue #27) as a reader, an editor and the build checks meet it.

The subject is fictional; every vendor, model, figure and status comes from a page read on 2026-11-30. The research
agent's quotes were checked against the live pages (sources.verified.json); a quote that could not be found is not used.
Four layers, reported separately: the evidence, the build checks on the real artifact, the browser, the Word export.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

import pytest
from docx import Document

from conftest import export_docx, run_build
from test_pagination import open_report

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import track_check as tc  # noqa: E402

TP = Path(__file__).resolve().parent / "fixtures" / "sample-track-position"
ALL_THEMES = ("white", "black", "beige")


@pytest.fixture(scope="module")
def src_html() -> str:
    return (TP / "report.src.html").read_text("utf-8")


@pytest.fixture(scope="module")
def verified() -> dict:
    return json.loads((TP / "sources.verified.json").read_text("utf-8"))


@pytest.fixture(scope="module")
def doc(src_html):
    return tc.parse(src_html)


@pytest.fixture(scope="module")
def tp_report(tmp_path_factory) -> Path:
    d = tmp_path_factory.mktemp("tp") / "src"
    shutil.copytree(TP, d)
    out = d.parent / "report.html"
    res = run_build(d / "report.src.html", out)
    assert res.returncode == 0, res.stderr
    return out


def table(doc, kind):
    return [t for t in doc.tables if t.kind == kind]


# ---------- 证据层：来源与引文 ----------

def test_every_source_in_appendix_b_was_checked_against_its_live_page(doc, verified):
    by_report = {s["report_id"]: s for s in verified["sources"] if s.get("report_id")}
    li_ids = [i for i in doc.sources if i != "S1"]
    assert li_ids and set(li_ids) == set(by_report), "appendix B and the verified list describe the same sources"
    for sid in li_ids:
        s, li = by_report[sid], doc.sources[sid]
        assert s["state"] == "pass" and s["title_ok"], f"{sid} did not verify: {s['note']}"
        assert s["url"] in li["text"], f"{sid}: appendix B must show the verified URL"
        assert li["tier"] == s["tier"], f"{sid}: tier in the report differs from the research record"


def test_sources_that_failed_or_were_left_out_are_not_cited(src_html, verified):
    unused = [s for s in verified["sources"] if not s.get("report_id")]
    assert any(s["state"] != "pass" for s in unused), "the sample keeps its failed checks (a 404 page, a blocked page)"
    for s in unused:
        assert s["url"] not in src_html, f"{s['id']} was not used but is linked"


KEY_QUOTES = [("T3", "In Production"), ("T13", "按计划批量交付"), ("T15", "批量提供有源相控阵 T/R 组件"), ("T1", "2.8° phase resolution"),
              ("T3", "6-bit phase control"), ("T22", "22.9亿元"), ("T23", "1.64 billion"), ("T21", "200 至 400"),
              ("T14", "定型了窄带波束成型器"), ("T10", "general availability"), ("T20", "进入千帆"), ("T21", "暂未形成规模化收入"),
              ("T7", "6-bit resolution"), ("T9", "6-bit full-360° Phase Shifting"), ("T16", "FCBGA 6.1mmX4.9mm")]


@pytest.mark.parametrize("t_id,part", KEY_QUOTES)
def test_the_statements_the_report_leans_on_rest_on_quotes_found_on_the_page(verified, t_id, part):
    hits = [q for q in verified["quotes"] if q["found"] and t_id in q["found_in"] and part in q["quote"]]
    assert hits, f"no quote containing {part!r} was found in {t_id}"


def test_claims_that_could_not_be_verified_were_left_out(doc, src_html, verified):
    missing = {q["quote"] for q in verified["quotes"] if not q["found"]}
    assert "88-terminal, 7 mm × 7 mm, LGA package" in missing, "the ADAR1000 package claim failed its check"
    assert "LGA" not in src_html and "88 端子" not in src_html, "so the report does not repeat it"
    adi = next(r for r in table(doc, "pool")[0].rows if r.attrs["data-company"] == "Analog Devices")
    assert "位移相" not in adi.t and "6 位" not in adi.t, "the page gives 2.8° resolution, not a bit count"
    pool = {r.attrs["data-company"] for t in table(doc, "pool") for r in t.rows}
    assert not any(x in " ".join(pool) for x in ("NXP", "ST", "SpaceX", "Movandi")), "dropped sources do not become vendors"


# ---------- 构建层：检查器在真实样例上 ----------

def test_the_real_sample_passes_the_track_checks(src_html):
    assert tc.check_track(src_html) == []


def test_all_four_tiers_appear_and_not_broken_through_is_never_claimed(doc):
    classes = {c for t in doc.tables for r in t.rows for ch in r.chips for c in ch["classes"]}
    assert {"st-prod", "st-sample", "st-rd", "st-gap"} <= classes
    assert "st-none" not in classes, "no scoped, directly supporting denial was found, so no node is called 未突破"


def test_a_media_only_company_is_downgraded_not_called_mass_production(doc):
    kx = next(r for t in table(doc, "pool") for r in t.rows if r.attrs["data-company"].startswith("康希"))
    assert [c["classes"] for c in kx.chips] == [["st-sample"]]
    cited = {s for s in kx.cites}
    assert cited and all(doc.sources[s]["tier"] == "media" for s in cited)


def test_the_top_table_is_an_unranked_benchmark_because_no_one_has_share_data(doc):
    top = table(doc, "top")[0]
    assert top.attrs["data-mode"] == "benchmark" and not any("data-rank" in r.attrs for r in top.rows)
    pool = {tc._norm(r.attrs["data-company"]) for t in table(doc, "pool") for r in t.rows}
    assert all(tc._norm(r.attrs["data-company"]) in pool for r in top.rows) and len(top.rows) <= len(pool)


def mutate(src_html, old, new, count=1):
    assert src_html.count(old) == count, f"{old[:50]!r}: expected {count}, got {src_html.count(old)}"
    return src_html.replace(old, new)


def test_calling_the_media_only_company_mass_production_fails(src_html):
    bad = mutate(src_html, '<span class="st st-sample" data-src="S16">已送样/验证中</span>',
                 '<span class="st st-prod" data-src="S16">已量产供货</span>')
    assert any("须有至少一条一手来源" in e for e in tc.check_track(bad))


def test_a_label_that_does_not_match_its_style_fails(src_html):
    bad = mutate(src_html, '<span class="st st-sample" data-src="S16">已送样/验证中</span>',
                 '<span class="st st-prod" data-src="S16">已送样/验证中</span>')
    assert any("应使用样式 st-sample" in e for e in tc.check_track(bad))


def test_dropping_a_source_the_table_cites_fails(src_html):
    bad = re.sub(r'  <li id="S11"[^\n]*</li>\n', "", src_html)
    assert bad != src_html and any("〔S11〕，附录 B 里没有对应条目" in e or "S11 在附录 B 里没有对应条目" in e
                                  for e in tc.check_track(bad))


def test_a_chain_row_without_its_as_of_month_fails(src_html):
    bad = mutate(src_html, '<tr data-node="封装测试" data-asof="2026-11">', '<tr data-node="封装测试">')
    assert any("缺少 data-asof" in e for e in tc.check_track(bad))


def test_ranking_a_company_that_is_not_in_the_pool_fails(src_html):
    bad = mutate(src_html, '<tr data-company="浙江铖昌科技"><td>—</td>', '<tr data-company="没进池的公司"><td>—</td>')
    assert any("排名必须从完整候选池产生" in e for e in tc.check_track(bad))


def test_a_comparison_under_different_conditions_that_computes_a_gap_fails(src_html):
    bad = mutate(src_html, 'data-cond-target="Ku 波段（BP 未给出具体频段）" data-comparable="no"><td>移相位数',
                 'data-cond-target="Ku 波段（BP 未给出具体频段）" data-comparable="yes"><td>移相位数')
    assert any("两边工况不同" in e for e in tc.check_track(bad))


def test_a_new_gap_without_an_interview_question_fails(src_html):
    bad = mutate(src_html, "<h3>4.6 竞争格局判断</h3>",
                 '<p class="note"><span class="gap">[DATA NEEDED: 一个新增的、没有访谈问题对应的缺口]</span></p>\n<h3>4.6 竞争格局判断</h3>')
    assert any("附录 A.1 只有" in e for e in tc.check_track(bad))


# ---------- 浏览器层 ----------

def test_no_oversized_warning_and_the_new_sections_are_in_the_toc(context, tp_report):
    page = context.new_page()
    warnings = []
    page.on("console", lambda m: warnings.append(m.text) if m.type == "warning" else None)
    page.goto(tp_report.as_uri(), wait_until="domcontentloaded")
    page.wait_for_selector("html[data-pagination='done']", state="attached", timeout=10000)
    assert not any("Oversized" in w for w in warnings), warnings
    assert page.locator("[role='alert']", has_text="Oversized table").count() == 0
    toc = "\n".join(t.strip() for t in page.locator(".js-toc a").all_inner_texts())
    for want in ("3.7 产业链", "4.1 赛道定位", "4.2 市场规模与国产替代空间", "4.3 竞争格局：候选池", "4.3.1 国外厂商", "4.3.2 国内厂商",
                 "4.4 竞争格局：Top 10 重点标注", "4.5 本公司与龙头的差距对照", "4.6 竞争格局判断"):
        assert want in toc, (want, toc)


def test_toc_jumps_to_the_position_section(context, tp_report):
    """Sub-sections stay collapsed until their section is opened, as for any reader: open 四 first, then 4.1."""
    page = open_report(context, tp_report)
    page.locator(".js-toc a", has_text="四、赛道定位、市场与竞品").first.click()
    page.wait_for_timeout(900)
    page.locator(".js-toc a", has_text="4.1 赛道定位").first.click()
    page.wait_for_timeout(900)
    top = page.evaluate("""() => [...document.querySelectorAll('#report h3')].find(h => h.textContent.includes('4.1 赛道定位'))
                                  .getBoundingClientRect().top""")
    assert 0 <= top < 700


def test_no_table_is_wider_than_its_sheet_and_none_is_oversized(context, tp_report):
    page = open_report(context, tp_report)
    got = page.evaluate("""() => ({
        overflow: [...document.querySelectorAll('#report table')].map(t => t.getBoundingClientRect().right
                    - t.closest('.sheet-body').getBoundingClientRect().right),
        oversized: document.querySelectorAll('#report .sheet--oversized').length})""")
    assert got["oversized"] == 0 and all(o <= 1 for o in got["overflow"]), got


CONTRAST = """() => {
    const rgb = s => s.match(/[\\d.]+/g).slice(0, 3).map(Number);
    const lum = c => { const [r, g, b] = c.map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
                       return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
    const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
    return {rgb, ratio}; }"""


@pytest.mark.parametrize("theme", ALL_THEMES)
def test_every_status_tag_is_legible_in_every_theme(context, tp_report, theme):
    """The label text is the meaning and colour is only a hint, but the label still has to be readable."""
    page = open_report(context, tp_report)
    page.evaluate("t => { document.documentElement.dataset.theme = t; }", theme)
    got = page.evaluate("""() => {
        const rgb = s => s.match(/[\\d.]+/g).slice(0, 3).map(Number);
        const lum = c => { const [r, g, b] = c.map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
                           return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
        const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
        const seen = {};
        for (const el of document.querySelectorAll('#report .st')) {
            const cls = [...el.classList].find(c => c.startsWith('st-'));
            const cs = getComputedStyle(el);
            seen[cls] = {label: el.textContent.trim(), ratio: ratio(rgb(cs.color), rgb(cs.backgroundColor))};
        }
        return seen; }""")
    assert set(got) == {"st-prod", "st-sample", "st-rd", "st-gap"}, got
    for cls, v in got.items():
        assert v["ratio"] >= 4.5, f"{theme} {cls} 「{v['label']}」 contrast {v['ratio']:.2f}"
    assert len({v["label"] for v in got.values()}) == 4, "each tier has its own wording"


@pytest.mark.parametrize("theme", ALL_THEMES)
def test_the_chain_diagram_is_legible_in_every_theme(context, tp_report, theme):
    page = open_report(context, tp_report)
    page.evaluate("t => { document.documentElement.dataset.theme = t; }", theme)
    got = page.evaluate("""() => {
        const svg = document.querySelector('#report figure svg');
        const rects = [...svg.querySelectorAll('rect')];
        const rgb = s => s.match(/[\\d.]+/g).slice(0, 3).map(Number);
        const lum = c => { const [r, g, b] = c.map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
                           return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
        const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
        return [...svg.querySelectorAll('text')].map(t => {
            const b = t.getBoundingClientRect(), cx = (b.left + b.right) / 2, cy = (b.top + b.bottom) / 2;
            const under = rects.filter(r => { const q = r.getBoundingClientRect();
                                              return q.left <= cx && cx <= q.right && q.top <= cy && cy <= q.bottom; });
            const bg = under[under.length - 1];
            return {text: t.textContent, size: parseFloat(getComputedStyle(t).fontSize),
                    ratio: ratio(rgb(getComputedStyle(t).fill), rgb(getComputedStyle(bg).fill))}; }); }""")
    assert len(got) >= 30, "every label was measured"
    for t in got:
        need = 4.5 if t["size"] >= 12 else 3.0
        assert t["ratio"] >= need, f"{theme}: 「{t['text']}」 contrast {t['ratio']:.2f} < {need}"


def test_the_diagram_says_the_same_as_the_chain_table_and_uses_theme_colours_only(src_html, doc):
    svg = src_html.split("<svg", 1)[1].split("</svg>", 1)[0]
    assert "foreignObject" not in svg and not re.findall(r'(?:fill|stroke)="(#[0-9A-Fa-f]{3,8})"', svg)
    texts = re.findall(r"<text[^>]*>([^<]*)</text>", svg)
    from_svg = [(texts[i + 1], texts[i + 3]) for i, t in enumerate(texts) if t == "国内"]
    from_table = [(r.chips[0]["label"], r.chips[1]["label"]) for r in table(doc, "chain")[0].rows]
    assert from_svg == from_table, (from_svg, from_table)
    for r in table(doc, "chain")[0].rows:
        assert r.attrs["data-node"].split("：")[0] in svg, r.attrs["data-node"]


# ---------- Word 层 ----------

@pytest.fixture(scope="module")
def tp_docx(tp_report, tmp_path_factory) -> Document:
    return Document(str(export_docx(tp_report, tmp_path_factory.mktemp("tpdocx"))))


def test_word_keeps_the_status_tags_as_named_character_styles_with_their_text(tp_docx):
    used = {}
    for t in tp_docx.tables:
        for r in t.rows:
            for c in r.cells:
                for p in c.paragraphs:
                    for run in p.runs:
                        if run.style is not None and run.style.name.startswith("St") and run.style.name != "String":
                            used.setdefault(run.style.name, set()).add(run.text.strip())
    assert used == {"StProd": {"已量产供货"}, "StSample": {"已送样/验证中"}, "StRd": {"已披露研发"}, "StGap": {"公开证据不足"}}, used


def test_word_chain_rows_carry_the_node_both_statuses_and_the_sources(tp_docx, doc):
    chain = next(t for t in tp_docx.tables if "国内状态" in " ".join(c.text for c in t.rows[0].cells))
    rows = [(r.cells[0].text, " | ".join(c.text for c in r.cells)) for r in chain.rows[1:]]
    for r in table(doc, "chain")[0].rows:
        # match on the node column, not anywhere in the row: another row's text may mention the node's name
        row = next((full for first, full in rows if r.attrs["data-node"].split("：")[0] in first), None)
        assert row is not None, r.attrs["data-node"]
        assert all(c["label"] in row for c in r.chips) and r.attrs["data-asof"] in row
        for cite in re.findall(r"〔S\d+〕", r.cells[-1].t):
            assert cite in row, (r.attrs["data-node"], cite)


def test_word_has_every_new_table_as_editable_text_and_the_diagram_as_a_picture(tp_docx, doc):
    assert len(tp_docx.tables) == len(doc.tables) + 1, "the new tables plus the title block"
    text = "\n".join(c.text for t in tp_docx.tables for r in t.rows for c in r.cells)
    for want in ("浙江铖昌科技", "Qorvo（原 Anokiwave）", "不可比", "公开证据不足", "已披露研发", "[DATA NEEDED"):
        assert want in text, want
    assert len(tp_docx.inline_shapes) >= 1
    body = "\n".join(p.text for p in tp_docx.paragraphs)
    assert "data-" not in body and "class=" not in body, "no markup leaks into the document"
    for want in ("3.7 产业链", "4.1 赛道定位", "4.3.1 国外厂商", "4.4 竞争格局：Top 10 重点标注", "A.1 管理层访谈"):
        assert want in body, want


# ---------- 批注与打印 ----------

def test_evidence_in_the_new_sections_can_be_annotated_in_prose_and_in_a_table_cell(context, tp_report):
    from conftest import Reader
    r = Reader(context.new_page(), tp_report.as_uri()).open()
    r.select_text("#report p:has-text('示例公司卡在')", 0)
    r.toolbar("yellow")
    r.select_text("#report table[data-kind='chain'] tbody tr:nth-child(2) td:nth-child(3)", 0)
    r.write_note("为什么是这个环节？")
    items = r.note_items()
    # the list follows document order, not creation order: the table cell sits in 3.7, before the 4.1 paragraph
    assert len(items) == 2 and {i["note"] for i in items} == {"", "为什么是这个环节？"}
    quotes = [i["quote"] for i in items]
    r.reopen()
    assert [i["quote"] for i in r.note_items()] == quotes, "positions survive a reload"
    assert not r.errors


def test_printing_in_the_black_theme_is_white_and_keeps_both_sides_of_every_status_readable(context, tp_report, tmp_path):
    import pymupdf
    page = open_report(context, tp_report)
    page.evaluate("() => { document.documentElement.dataset.theme = 'black'; }")
    page.wait_for_timeout(300)
    page.pdf(path=str(tmp_path / "track.pdf"), print_background=True, prefer_css_page_size=True)
    pdf = pymupdf.open(str(tmp_path / "track.pdf"))
    assert pdf.page_count == page.locator("#report .sheet").count()
    pix = pdf[0].get_pixmap(dpi=36)
    assert all(abs(a - 255) <= 2 for a in pix.pixel(3, 3)[:3]), "printed on the white print palette"
    text = "\n".join(p.get_text() for p in pdf)
    for label in ("已量产供货", "公开证据不足", "已披露研发", "已送样/验证中"):
        assert label in text, label
    for want in ("国内", "国外", "芯片设计：幅相控制", "不可比"):
        assert want in text, want
