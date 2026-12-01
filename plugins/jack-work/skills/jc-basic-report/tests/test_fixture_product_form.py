"""Seam: the `sample-product-form` fixture (issue #26) — 3.1 and appendix C as a reader and an editor meet them.

The subject is fictional (a mock BP); every appendix C resource is real and was verified with
scripts/verify_resources.py on 2026-11-30 (evidence.json beside the source, candidates.json for the full run).
Four layers, reported separately: the evidence list, the HTML build, the browser, the Word export.
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest
from docx import Document
from docx.oxml.ns import qn

from conftest import export_docx, run_build
from test_pagination import open_report

PF = Path(__file__).resolve().parent / "fixtures" / "sample-product-form"
ALL_THEMES = ("white", "black", "beige")


@pytest.fixture(scope="module")
def src_dir(tmp_path_factory) -> Path:
    d = tmp_path_factory.mktemp("pf") / "src"
    shutil.copytree(PF, d)
    return d


@pytest.fixture(scope="module")
def pf_report(src_dir) -> Path:
    out = src_dir.parent / "report.html"
    res = run_build(src_dir / "report.src.html", out)
    assert res.returncode == 0, res.stderr
    return out


@pytest.fixture(scope="module")
def evidence() -> dict:
    return json.loads((PF / "evidence.json").read_text("utf-8"))


@pytest.fixture(scope="module")
def source_html() -> str:
    return (PF / "report.src.html").read_text("utf-8")


# ---------- 证据层 ----------

def test_every_category_has_a_verified_recommendation(evidence):
    included = {r["category"] for r in evidence["records"] if r["status"] == "included"}
    assert included == {"video", "scholar", "official"}


def test_the_sample_keeps_rejected_candidates_with_their_reasons(evidence):
    """Environment failures (`unreachable`) are covered by unit tests; a real run decides whether the sample has one."""
    rejected = [r for r in evidence["records"] if r["status"] == "rejected"]
    assert rejected and all(r["reject_reason"] for r in rejected)
    assert any("字幕或章节" in r["reject_reason"] for r in rejected), "a video known only by its description"
    assert any("发布日期" in r["reject_reason"] for r in rejected), "an official page with no date"
    assert all(r["identity"] != "pass" or "审核" in r["reject_reason"] or r["content"] == "pending" or r["reject_reason"]
               for r in rejected)


def test_included_records_were_verified_on_identity_and_carry_an_accountable_review(evidence):
    for r in (r for r in evidence["records"] if r["status"] == "included"):
        assert r["identity"] == "pass" and r["content"] == "pass" and r["content_basis"], r["id"]
        assert r["verified_at"] == "2026-11-30" and r["locator"] and r["source_id"], r["id"]
        assert r["reviewed_by"] and r["reviewed_at"] == "2026-11-30", r["id"]
        assert "未经第二人复核" in r["reviewed_by"], "the sample says plainly that no second person reviewed it"


def test_every_included_resource_has_a_stable_identity_reference_where_the_platform_gives_one(evidence):
    by_kind = {k: [r for r in evidence["records"] if r["status"] == "included" and r["kind"] == k]
               for k in ("youtube", "bilibili", "doi", "page")}
    assert by_kind["youtube"] and all(r["author_ref"].startswith("https://www.youtube.com/") for r in by_kind["youtube"])


def test_the_sample_wording_stays_inside_what_the_evidence_says(evidence, source_html):
    """Audit #13: claims in 3.1 must not go beyond the cited material."""
    assert "直接贴在" not in source_html, "S12 says 'easy installation in planar phased array antennas', not 'attached directly'"
    s15 = next(r for r in evidence["records"] if r.get("source_id") == "S15")
    assert "数据手册 PDF 未读" in s15["locator"] and "数据手册 PDF 未读" in source_html
    s14 = next(r for r in evidence["records"] if r.get("source_id") == "S14")
    assert "摘要" in s14["locator"] and "依据摘要" in source_html, "only the abstract was read, and the report says so"


def test_what_the_report_says_about_adar1000_is_what_its_product_page_says(evidence, source_html):
    """The ADI page gives band, channels, 360° phase range, 2.8° phase resolution, >=31 dB gain range and <=0.5 dB gain
    resolution. It does not give a phase bit count (360/2.8 is about 7 bits, not 6), a package or a block diagram, and
    an earlier version of this sample said '6 位移相、6 位增益调节、LGA 封装' for it. A quote check against the live page
    found those three unsupported (see sample-track-position/sources.verified.json)."""
    assert "LGA" not in source_html
    for m in re.finditer(r"ADAR1000[^〕]*〔S15〕", source_html):
        assert "6 位" not in m.group(0) and "LGA" not in m.group(0), m.group(0)
    s15 = next(r for r in evidence["records"] if r.get("source_id") == "S15")
    for bad in ("LGA", "每通道 6 位", "88 端子", "Functional Block Diagram", "功能框图"):
        assert bad not in s15["content_basis"] + s15["learn"] + s15["locator"], bad
    assert "2.8° 相位分辨率" in s15["learn"] and "≥31 dB 增益调节范围" in s15["content_basis"]


def test_no_rejected_resource_leaks_into_the_report_as_a_link(evidence, source_html):
    for r in (r for r in evidence["records"] if r["status"] == "rejected" and r["url"]):
        assert r["url"] not in source_html, f"{r['id']} was not verified but is linked: {r['url']}"


def test_every_gap_in_scope_has_a_matching_gap_marker_in_the_report(evidence, source_html):
    assert source_html.count('class="gap">[DATA NEEDED') >= 3
    for cat, label in (("video", "C.1"), ("scholar", "C.2"), ("official", "C.3")):
        assert evidence["scope"][cat]["gaps"], cat
        section = source_html.split(f"<h3>{label}")[1].split("<h3>")[0].split('<h2 id="sb"')[0]
        assert "[DATA NEEDED" in section, label


# ---------- HTML 构建层 ----------

def test_the_fixture_builds_offline_from_its_evidence_list(pf_report):
    html = pf_report.read_text("utf-8")
    assert '<h2 id="sr">附录 C：直观认知资源</h2>' in html and "3.1 产品形态与工艺流程" in html


def test_the_built_report_makes_no_request_to_a_video_platform(pf_report):
    html = pf_report.read_text("utf-8")
    assert not re.search(r"<(?:iframe|video|embed|object)\b", html)
    assert not re.search(r"<img[^>]+src=[\"']https?://", html)


def test_the_diagram_uses_theme_variables_only(source_html):
    svg = source_html.split("<svg", 1)[1].split("</svg>", 1)[0]
    assert "foreignObject" not in svg
    bare = re.findall(r'(?:fill|stroke)="(#[0-9A-Fa-f]{3,8})"', svg)
    assert not bare, f"bare colours break the dark theme: {bare}"
    assert "var(--chart-brand" in svg and 'stroke-dasharray' in svg, "target solid, industry-typical dashed"


def test_the_splitter_is_drawn_inside_the_chip_boundary_as_the_table_and_the_cited_diagram_say(source_html):
    """Audit #13: the table says the splitter is integrated in the chip, so the figure must draw it inside."""
    svg = source_html.split("<svg", 1)[1].split("</svg>", 1)[0]
    rects = [tuple(float(re.search(rf'{k}="([\d.]+)"', m).group(1)) for k in ("x", "y", "width", "height")) + (m,)
             for m in re.findall(r"<rect [^>]*>", svg) if 'width="660"' not in m]
    chip = next(r for r in rects if "chart-brand" in r[4] and r[2] > 200)
    split = next(r for r in rects if "stroke-dasharray" in r[4] and r[0] < chip[0] + chip[2])
    assert chip[0] <= split[0] and split[0] + split[2] <= chip[0] + chip[2], "inside the chip horizontally"
    assert chip[1] <= split[1] and split[1] + split[3] <= chip[1] + chip[3], "inside the chip vertically"
    assert "芯片边界之内" in source_html and "同类商用器件内集成" in source_html


def test_every_diagram_node_has_a_source_and_a_row_in_the_table(source_html):
    svg = source_html.split("<svg", 1)[1].split("</svg>", 1)[0]
    table = source_html.split("<figure>", 1)[1].split("</figure>", 1)[1].split("</table>", 1)[0]
    for node in ("分路 / 合路", "幅相控制芯片", "前端芯片", "天线单元"):
        assert node in svg and node in table, node
    assert len(re.findall(r"〔S\d+〕", svg)) >= 4, "each node cites a source (or BP口径)"


# ---------- 浏览器层 ----------

def test_no_oversized_warning_and_the_new_sections_are_in_the_toc(context, pf_report):
    page = context.new_page()
    warnings = []
    page.on("console", lambda m: warnings.append(m.text) if m.type == "warning" else None)
    page.goto(pf_report.as_uri(), wait_until="domcontentloaded")
    page.wait_for_selector("html[data-pagination='done']", state="attached", timeout=10000)

    assert not any("Oversized" in w for w in warnings), warnings
    assert page.locator("[role='alert']", has_text="Oversized table").count() == 0
    labels = [t.strip() for t in page.locator(".js-toc a").all_inner_texts()]
    joined = "\n".join(labels)
    for want in ("3.1 产品形态与工艺流程", "附录 C：直观认知资源", "C.1 视频与博主", "C.2 学者与代表作", "C.3 工艺图与官方资料"):
        assert want in joined, (want, labels)


def test_toc_jumps_to_appendix_c_and_the_resource_tables_fit_their_sheets(context, pf_report):
    page = open_report(context, pf_report)
    page.locator(".js-toc a", has_text="附录 C：直观认知资源").first.click()
    page.wait_for_timeout(300)
    got = page.evaluate("""() => {
        const r = document.getElementById('sr').getBoundingClientRect();
        const c = document.getElementById('sr').closest('.sheet');
        const own = [...document.querySelectorAll('#report .sheet')].slice(
            [...document.querySelectorAll('#report .sheet')].indexOf(c));
        return {visible: r.top < innerHeight && r.bottom > 0,
                oversized: document.querySelectorAll('#report .sheet--oversized').length,
                resourceTables: own.reduce((n, s) => n + s.querySelectorAll('table').length, 0)}; }""")
    assert got["visible"], got
    assert got["oversized"] == 0, "every appendix C table fits on one Sheet"
    assert got["resourceTables"] == 3, "C.1, C.2 and C.3 each stay one narrow table"


def test_a_long_gap_marker_in_running_text_wraps_instead_of_running_off_the_sheet(context, pf_report):
    """Gaps now carry search keywords and platform entries, so they are long; `nowrap` used to clip them."""
    page = open_report(context, pf_report)
    got = page.evaluate("""() => [...document.querySelectorAll('#report p .gap')].map(g => {
        const body = g.closest('.sheet-body').getBoundingClientRect();
        const rects = [...g.getClientRects()];
        return {len: g.textContent.length, lines: rects.length,
                overflow: Math.max(...rects.map(r => r.right)) - body.right}; })""")
    long_gaps = [g for g in got if g["len"] > 60]
    assert long_gaps, "the sample carries long gap markers"
    for g in long_gaps:
        # the wash's own 4pt side padding may reach into the page margin (~5px); clipped text is tens of px
        assert g["overflow"] <= 8, f"a long gap runs {g['overflow']:.0f}px past the Sheet body: {g}"
        assert g["lines"] >= 2, "and it wraps onto more than one line"


def test_a_gap_inside_a_table_cell_wraps_and_never_widens_the_table_past_the_sheet(context, pf_report):
    """A sentence-long gap in a cell used to stay on one line (nowrap) and push later columns off the page."""
    page = open_report(context, pf_report)
    got = page.evaluate("""() => ({
        gaps: [...document.querySelectorAll('#report td .gap')].map(g => getComputedStyle(g).whiteSpace),
        overflow: [...document.querySelectorAll('#report table')].map(t => {
            const body = t.closest('.sheet-body').getBoundingClientRect();
            return t.getBoundingClientRect().right - body.right; })})""")
    assert got["gaps"] and "nowrap" not in set(got["gaps"]), got["gaps"]
    assert all(o <= 1 for o in got["overflow"]), got["overflow"]


@pytest.mark.parametrize("theme", ALL_THEMES)
def test_the_diagram_is_legible_in_every_theme(context, pf_report, theme):
    page = open_report(context, pf_report)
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
    assert len(got) >= 12, "every label was measured"
    for t in got:
        # WCAG: 4.5:1 for body-size text, 3:1 for the small captions
        need = 4.5 if t["size"] >= 13 else 3.0
        assert t["ratio"] >= need, f"{theme}: 「{t['text']}」 contrast {t['ratio']:.2f} < {need}"


# ---------- Word 层 ----------

@pytest.fixture(scope="module")
def pf_docx(pf_report, tmp_path_factory) -> Document:
    return Document(str(export_docx(pf_report, tmp_path_factory.mktemp("pfdocx"))))


def test_word_has_the_new_headings_and_editable_text(pf_docx):
    text = "\n".join(p.text for p in pf_docx.paragraphs)
    for want in ("3.1 产品形态与工艺流程", "附录 C：直观认知资源", "C.1 视频与博主", "C.2 学者与代表作",
                 "C.3 工艺图与官方资料", "A.2 外部工艺专家访谈"):
        assert want in text, want
    assert "图 3-1" in text and "示意图，依据" in text, "the caption keeps its basis"


def test_word_keeps_the_relationships_as_an_editable_table_not_only_in_the_picture(pf_docx):
    cells = [c.text for t in pf_docx.tables for r in t.rows for c in r.cells]
    for want in ("幅相控制芯片", "前端芯片", "天线单元", "〔S10〕07:28", "〔S11〕01:32"):
        assert any(want in c for c in cells), want


LOCATOR_TOKEN = {"S10": "03:10", "S11": "01:32", "S12": "00:19", "S13": "281", "S14": "摘要", "S15": "2.8°",
                 "S16": "第 74 页", "S17": "FIG. 1A"}


def test_word_resource_rows_carry_their_own_locator_date_and_source_number(pf_docx, evidence):
    """Each resource row, read back from Word, has its source number, its locator and the verification date together."""
    resource_tables = [t for t in pf_docx.tables if "核验" in " ".join(c.text for c in t.rows[0].cells)]
    assert len(resource_tables) == 3, "C.1, C.2 and C.3"
    rows = [" | ".join(c.text for c in r.cells) for t in resource_tables for r in t.rows[1:]]
    for r in (r for r in evidence["records"] if r["status"] == "included"):
        row = next((x for x in rows if f"〔{r['source_id']}〕" in x), None)
        assert row is not None, f"{r['id']} has no row of its own in Word"
        assert LOCATOR_TOKEN[r["source_id"]] in row, f"{r['id']}: locator {LOCATOR_TOKEN[r['source_id']]!r} missing in {row[:80]}"
        assert r["verified_at"] in row, r["id"]


def test_every_included_record_is_covered_by_the_locator_table(evidence):
    ids = {r["source_id"] for r in evidence["records"] if r["status"] == "included"}
    assert ids == set(LOCATOR_TOKEN), "a new or removed resource needs its Word locator checked here"


def test_word_external_links_point_at_the_verified_urls(pf_docx, evidence):
    targets = {rel.target_ref for rel in pf_docx.part.rels.values() if rel.is_external}
    for r in (r for r in evidence["records"] if r["status"] == "included"):
        assert r["url"] in targets, f"{r['id']} link lost in Word: {r['url']}"


def test_word_has_the_diagram_as_a_picture(pf_docx):
    assert len(pf_docx.inline_shapes) >= 1
    assert pf_docx.element.body.find(f".//{qn('w:drawing')}") is not None
