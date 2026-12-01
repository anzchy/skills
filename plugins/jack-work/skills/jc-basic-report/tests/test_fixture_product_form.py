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


def test_the_sample_keeps_a_rejected_candidate_with_its_reason_and_an_unreachable_one(evidence):
    rejected = [r for r in evidence["records"] if r["status"] == "rejected"]
    assert rejected and all(r["reject_reason"] for r in rejected)
    assert any(r["identity"] == "unreachable" for r in rejected), "environment failure is recorded, never passed"
    assert any("字幕或章节" in r["reject_reason"] for r in rejected), "a video known only by its description"
    assert any("发布日期" in r["reject_reason"] for r in rejected), "an official page with no date"


def test_included_records_were_verified_on_identity_and_on_content(evidence):
    for r in (r for r in evidence["records"] if r["status"] == "included"):
        assert r["identity"] == "pass" and r["content"] == "pass" and r["content_basis"], r["id"]
        assert r["verified_at"] == "2026-11-30" and r["locator"] and r["source_id"], r["id"]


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


def test_a_gap_inside_a_table_cell_stays_on_one_line(context, pf_report):
    page = open_report(context, pf_report)
    got = page.evaluate("""() => [...document.querySelectorAll('#report td .gap')].map(
        g => getComputedStyle(g).whiteSpace)""")
    assert got and set(got) == {"nowrap"}, got


@pytest.mark.parametrize("theme", ALL_THEMES)
def test_the_diagram_is_legible_in_every_theme(context, pf_report, theme):
    page = open_report(context, pf_report)
    page.evaluate("t => { document.documentElement.dataset.theme = t; }", theme)
    got = page.evaluate("""() => {
        const svg = document.querySelector('#report figure svg');
        const bg = getComputedStyle(svg.querySelector('rect')).fill;
        const brand = [...svg.querySelectorAll('rect')].find(r => /chart-brand/.test(r.getAttribute('fill') || ''));
        const text = [...svg.querySelectorAll('text')].find(t => t.textContent.includes('幅相控制芯片'));
        return {bg, brandFill: getComputedStyle(brand).fill, textFill: getComputedStyle(text).fill}; }""")
    assert got["brandFill"] != got["textFill"], (theme, got)
    assert got["bg"] != got["brandFill"], (theme, got)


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


def test_word_resource_tables_carry_locators_dates_and_source_numbers(pf_docx, evidence):
    cells = "\n".join(c.text for t in pf_docx.tables for r in t.rows for c in r.cells)
    for r in (r for r in evidence["records"] if r["status"] == "included"):
        assert f"〔{r['source_id']}〕" in cells, r["id"]
        assert r["verified_at"] in cells, r["id"]


def test_word_external_links_point_at_the_verified_urls(pf_docx, evidence):
    targets = {rel.target_ref for rel in pf_docx.part.rels.values() if rel.is_external}
    for r in (r for r in evidence["records"] if r["status"] == "included"):
        assert r["url"] in targets, f"{r['id']} link lost in Word: {r['url']}"


def test_word_has_the_diagram_as_a_picture(pf_docx):
    assert len(pf_docx.inline_shapes) >= 1
    assert pf_docx.element.body.find(f".//{qn('w:drawing')}") is not None
