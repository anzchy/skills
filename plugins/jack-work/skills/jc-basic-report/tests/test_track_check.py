"""Seam: scripts/track_check.py — the track-positioning part of a report (chain, pool, top, gap-compare, position,
substitution) as structured tables, checked row by row at build time.

Offline and pure: a report fragment goes in, a list of reasons comes out. A builder makes a valid report; every
rule has at least one counter-example. The script checks structure and traceability — whether a source really
supports a claim is a human's call, and the docs say so.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import track_check as tc  # noqa: E402

SOURCES = {
    "S1": ("primary", "", "厂商产品页，2026-11"),
    "S2": ("secondary", "", "券商研报，2026-09"),
    "S3": ("media", "S2", "媒体转载 S2，2026-09"),
    "S4": ("media", "", "新闻报道，2026-08"),
}


def chip(label, side="", src="S1", cls=None, scope=""):
    cls = cls or tc.STATUS.get(label, "st-gap")
    attrs = (f' data-side="{side}"' if side else "") + (f' data-src="{src}"' if src else "") + \
        (f' data-scope="{scope}"' if scope else "")
    return f'<span class="st {cls}"{attrs}>{label}</span>'


GAP = '<span class="gap">[DATA NEEDED: 缺一手证据]</span>'


def chain_rows(rows=None):
    rows = rows or [
        ("N2 芯片设计", "yes", "2026-11", chip("已送样/验证中", "domestic"), chip("已量产供货", "foreign", "S1")),
        ("N3 封装测试", "", "2026-11", chip("公开证据不足", "domestic", "") + GAP, chip("已披露研发", "foreign", "S2")),
    ]
    out = []
    for node, target, asof, dom, forn in rows:
        t = ' data-target="yes"' if target else ""
        out.append(f'<tr data-node="{node}"{t} data-asof="{asof}"><td>{node}</td><td>作用</td><td>为何关键</td>'
                   f'<td>{dom}</td><td>{forn}</td><td>2026-11</td><td>〔S1〕</td></tr>')
    return "".join(out)


def chain_table(rows=None, headers=None):
    h = headers or ["节点", "作用", "为何关键", "国内状态", "国外状态", "截至", "来源"]
    return ('<table class="compact" data-kind="chain"><thead><tr>' + "".join(f"<th>{x}</th>" for x in h) +
            f"</tr></thead><tbody>{rows if rows is not None else chain_rows()}</tbody></table>")


def pool_row(company, region="美国", role="独立公司", label="已量产供货", asof="2026-11", cite="〔S1〕", src="S1"):
    return (f'<tr data-company="{company}" data-asof="{asof}"><td>{company}</td><td>{region}</td><td>{role}</td>'
            f'<td>型号</td><td>{chip(label, "", src)}</td><td>{cite}</td></tr>')


def pool_table(rows):
    return ('<table class="compact" data-kind="pool"><thead><tr><th>公司</th><th>国别</th><th>主体角色</th>'
            '<th>核心产品</th><th>当前阶段</th><th>来源</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table>")


def follow_row(company, visit="观察", cite="〔S1〕"):
    return f'<tr data-company="{company}"><td>{company}</td><td>上市</td><td>{visit}</td><td>核实什么</td><td>{cite}</td></tr>'


def follow_table(rows):
    return ('<table class="compact" data-kind="pool-follow"><thead><tr><th>公司</th><th>融资或上市</th>'
            '<th>是否列入定向拜访池</th><th>下一步核实</th><th>来源</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table>")


SCOPE = ('<p data-kind="pool-scope">检索范围：厂商官网与交易所公告；截止 2026-11。排除代理商与无产品证据的概念公司。'
         "公开可查范围内尽列，非穷尽。</p>")


def top_row(company, rank, reason="入选理由", cite="〔S1〕"):
    r = f' data-rank="{rank}"' if rank is not None else ""
    return (f'<tr data-company="{company}"{r}><td>{rank if rank is not None else "—"}</td><td>{company}</td><td>型号与指标</td>'
            f"<td>阶段与客户</td><td>{reason}</td><td>{cite}</td></tr>")


def top_table(rows, mode="ranked"):
    return (f'<table class="compact" data-kind="top" data-mode="{mode}"><thead><tr><th>名次</th><th>公司</th>'
            "<th>型号与关键指标</th><th>阶段与客户</th><th>入选理由</th><th>来源</th></tr></thead><tbody>"
            + "".join(rows) + "</tbody></table>")


BASIS = ('<p data-kind="rank-basis">排序主轴：先看该细分产品的对外销售额或份额，其次量产与头部客户，再次核心指标档位；'
         "并列保留同名次。</p>")


def gap_row(metric="增益控制", lead="Ku 波段, 25°C", target="Ku 波段, 25°C", comparable="yes", diff="本公司低 3 dB", cite="〔S1〕"):
    return (f'<tr data-metric="{metric}" data-cond-lead="{lead}" data-cond-target="{target}" data-comparable="{comparable}">'
            f'<td>{metric}</td><td>{lead} / {target}</td><td>31 dB</td><td>28 dB</td><td data-col="diff">{diff}</td><td>{cite}</td></tr>')


def gap_table(rows, lead="厂商1"):
    return (f'<table class="compact" data-kind="gap-compare" data-lead-company="{lead}"><thead><tr><th>指标</th>'
            "<th>测试条件</th><th>龙头</th><th>本公司</th><th>差距</th><th>来源</th></tr></thead><tbody>"
            + "".join(rows) + "</tbody></table>")


def position_row(line="产品线 A", phase="正在突破", verdict="跟踪", field=None, cite="〔S1〕"):
    field = field if field is not None else "战略新兴产业·新一代信息技术"
    return (f'<tr data-line="{line}" data-phase="{phase}" data-verdict="{verdict}"><td>{line}</td><td>N2 芯片设计</td>'
            f"<td>{field}</td><td>{verdict}：依据</td><td>什么证据会改变判断</td><td>{cite}</td></tr>")


def position_table(rows, version="2026-11 版"):
    v = f' data-list-version="{version}"' if version else ""
    return (f'<table class="compact" data-kind="position"{v}><thead><tr><th>产品线</th><th>链条节点</th>'
            "<th>重点领域</th><th>结论</th><th>改变判断的证据</th><th>来源</th></tr></thead><tbody>"
            + "".join(rows) + "</tbody></table>")


def subst_row(step, scope="中国", level="芯片", year="2025", method="", layer="", value="12", unit="亿元", conv="", cite="〔S2〕"):
    m = f' data-method="{method}"' if method else ""
    ly = f' data-layer="{layer}"' if layer else ""
    v = value if value != "GAP" else GAP
    return (f'<tr data-step="{step}" data-scope="{scope}" data-level="{level}" data-year="{year}"{m}{ly}>'
            f'<td>{conv}步骤 {step}</td><td>输入</td><td data-col="value">{v}</td><td data-col="unit">{unit}</td>'
            f"<td>{year}</td><td>{scope}·{level}</td><td>{cite}</td></tr>")


def subst_rows_ok():
    return [
        subst_row(1, "全球", "芯片", method="top-down"),
        subst_row(2, "中国", "芯片", method="top-down", conv="换算：", cite="〔S2〕"),
        subst_row(3, "中国", "芯片", method="top-down", layer="cap", value="GAP", unit=""),
        subst_row(4, "中国", "芯片", method="bottom-up", layer="reachable", value="GAP", unit=""),
        subst_row(5, "中国", "芯片", method="reconcile", value="GAP", unit=""),
        subst_row(6, "中国", "芯片", method="sensitivity", value="GAP", unit=""),
        subst_row(7, "中国", "芯片", method="export-control", value="GAP", unit=""),
    ]


def subst_table(rows):
    return ('<table class="compact" data-kind="substitution"><thead><tr><th>步骤</th><th>输入或结果</th><th>数值</th>'
            "<th>单位</th><th>年份</th><th>口径</th><th>来源</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>")


def sources_html(drop=(), extra=""):
    lis = []
    for sid, (tier, origin, text) in SOURCES.items():
        if sid in drop:
            continue
        o = f' data-origin="{origin}"' if origin else ""
        lis.append(f'<li id="{sid}" data-tier="{tier}"{o}>〔{sid}〕{text}</li>')
    return '<ol class="sources">' + "".join(lis) + extra + "</ol>"


def report(chain=None, pool=None, follow=None, top=None, gap=None, position=None, subst=None, scope=SCOPE, basis=BASIS,
           echo=True, a1=6, report_date="2026-11-30", sources=None, extra_gaps=0):
    pool_rows = pool if pool is not None else [pool_row(f"厂商{i}") for i in range(1, 8)]
    parts = [f'<html><head><meta name="report-date" content="{report_date}"></head><body><main id="report">']
    parts.append('<h2 id="s0">〇、投资要点</h2>')
    if echo:
        parts.append('<p data-kind="position-echo">赛道定位：产品线 A 跟踪。</p>')
    parts.append("<h3>3.7 产业链</h3>" + (chain if chain is not None else chain_table()))
    parts.append('<h2 id="s4">四、市场与竞品</h2><h3>4.1 赛道定位</h3>' +
                 (position if position is not None else position_table([position_row()])))
    parts.append("<h3>4.2 市场规模</h3>" + (subst if subst is not None else subst_table(subst_rows_ok())))
    parts.append("<h3>4.3 竞争格局</h3>" + scope + pool_table(pool_rows))
    parts.append(follow if follow is not None else follow_table([follow_row("厂商1")]))
    parts.append(basis + (top if top is not None else top_table([top_row("厂商1", 1), top_row("厂商2", 2)])))
    parts.append("<h3>4.4 差距对照</h3>" + (gap if gap is not None else gap_table([gap_row()])))
    parts.append('<h2 id="sa">附录 A：访谈问题清单</h2><h3>A.1 管理层访谈</h3><ol class="qa">' +
                 "".join(f"<li>问题 {i}</li>" for i in range(a1)) + "</ol><h3>A.2 外部工艺专家访谈</h3><ol class=\"qa\"><li>x</li></ol>")
    parts.append('<h2 id="sb">附录 B：数据来源</h2>' + (sources if sources is not None else sources_html()))
    parts.append("</main></body></html>")
    return "".join(parts)


def errs(html):
    return tc.check_track(html)


def has(out, text):
    return any(text in e for e in out)


# ---------- 合格的报告与旧报告 ----------

def test_a_well_formed_report_passes():
    assert errs(report()) == []


def test_a_report_without_track_tables_is_left_alone():
    assert errs('<html><main id="report"><h2 id="s0">〇</h2><p>x</p><table><tr><td>表</td></tr></table></main></html>') == []


def test_unrelated_tables_and_data_kinds_do_not_trigger_the_checks():
    assert errs('<main><table data-kind="other"><tr><td>x</td></tr></table><p data-kind="note">x</p></main>') == []


# ---------- 每行必须有来源或缺口 ----------

def test_a_row_with_neither_a_source_nor_a_gap_is_reported():
    row = pool_row("厂商1", cite="", label="已披露研发", src="")  # a chip's data-src is a citation too, so drop it
    out = errs(report(pool=[row] + [pool_row(f"厂商{i}") for i in range(2, 5)]))
    assert has(out, "既没有来源编号") and has(out, "厂商1")


def test_a_row_with_only_a_gap_marker_is_allowed():
    out = errs(report(pool=[pool_row("厂商1", cite=GAP, src="S1")] + [pool_row(f"厂商{i}") for i in range(2, 5)]))
    assert not has(out, "既没有来源编号")


def test_a_citation_that_appendix_b_does_not_have_is_reported():
    assert has(errs(report(pool=[pool_row("厂商1", cite="〔S99〕")] + [pool_row("厂商2")])), "〔S99〕")


# ---------- 产业链：突破状态四档，国内外同一尺度 ----------

def test_the_four_status_labels_are_the_only_ones_accepted():
    out = errs(report(chain=chain_table(chain_rows([("N2 芯片设计", "yes", "2026-11", chip("基本突破", "domestic", cls="st-prod"),
                                                    chip("已量产供货", "foreign"))]))))
    assert has(out, "状态标签「基本突破」不在")


def test_a_label_must_use_its_own_style_class():
    out = errs(report(chain=chain_table(chain_rows([("N2 芯片设计", "yes", "2026-11", chip("已量产供货", "domestic", cls="st-gap"),
                                                    chip("已量产供货", "foreign"))]))))
    assert has(out, "应使用样式 st-prod")


def test_mass_production_needs_a_first_hand_source():
    """No delivery evidence from a primary source -> not 'mass production'."""
    out = errs(report(chain=chain_table(chain_rows([("N2 芯片设计", "yes", "2026-11", chip("已量产供货", "domestic", "S4"),
                                                    chip("已量产供货", "foreign", "S1"))]))))
    assert has(out, "「已量产供货」须有至少一条一手来源") and has(out, "N2 芯片设计")


def test_a_reprint_of_a_secondary_source_is_not_first_hand():
    """S3 is media reprinting S2 (secondary): counted as its origin, so it cannot back 'mass production'."""
    out = errs(report(chain=chain_table(chain_rows([("N2 芯片设计", "yes", "2026-11", chip("已量产供货", "domestic", "S3"),
                                                    chip("已量产供货", "foreign", "S1"))]))))
    assert has(out, "「已量产供货」须有至少一条一手来源")


def test_mass_production_backed_by_a_reprint_of_a_primary_source_counts_once_as_primary():
    srcs = sources_html().replace('<li id="S4" data-tier="media">', '<li id="S4" data-tier="media" data-origin="S1">')
    out = errs(report(sources=srcs, chain=chain_table(chain_rows([("N2 芯片设计", "yes", "2026-11", chip("已量产供货", "domestic", "S4"),
                                                                 chip("已量产供货", "foreign", "S1"))]))))
    assert not has(out, "一手来源")


def test_samples_and_research_need_a_named_source():
    out = errs(report(chain=chain_table(chain_rows([("N2 芯片设计", "yes", "2026-11", chip("已送样/验证中", "domestic", ""),
                                                    chip("已披露研发", "foreign", ""))]))))
    assert len([e for e in out if "须在 data-src 里指明依据" in e]) == 2


def test_insufficient_evidence_must_say_what_is_missing():
    out = errs(report(chain=chain_table(chain_rows([("N2 芯片设计", "yes", "2026-11", chip("公开证据不足", "domestic", ""),
                                                    chip("已量产供货", "foreign"))]))))
    assert has(out, "「公开证据不足」须同时写 [DATA NEEDED")


def test_not_broken_through_needs_a_stated_scope_and_a_supporting_source():
    """'Not found' is not 'not broken through': 未突破 only with an explicit scope and direct evidence."""
    base = ("N2 芯片设计", "yes", "2026-11")
    no_scope = errs(report(chain=chain_table(chain_rows([base + (chip("未突破", "domestic", "S1"), chip("已量产供货", "foreign"))]))))
    assert has(no_scope, "「未突破」只有范围明确、直接支撑否定的材料才能写")
    no_src = errs(report(chain=chain_table(chain_rows([base + (chip("未突破", "domestic", "", scope="国内 A 股公告 2026-11"),
                                                              chip("已量产供货", "foreign"))]))))
    assert has(no_src, "「未突破」只有范围明确")
    ok = errs(report(chain=chain_table(chain_rows([base + (chip("未突破", "domestic", "S1", scope="国内 A 股公告 2026-11"),
                                                          chip("已量产供货", "foreign"))]))))
    assert not has(ok, "未突破")


def test_each_node_needs_one_domestic_and_one_foreign_status():
    row = ("N2 芯片设计", "yes", "2026-11", chip("已送样/验证中", "domestic"), chip("已送样/验证中", "domestic"))
    out = errs(report(chain=chain_table(chain_rows([row]))))
    assert has(out, "国外状态须恰好有一个状态标签") and has(out, "国内状态须恰好有一个状态标签")


def test_the_target_node_must_be_marked():
    out = errs(report(chain=chain_table(chain_rows([("N2 芯片设计", "", "2026-11", chip("已送样/验证中", "domestic"),
                                                    chip("已量产供货", "foreign"))]))))
    assert has(out, "没有标出目标节点")


def test_every_status_carries_an_as_of_month_and_stale_ones_say_so():
    bad = errs(report(chain=chain_table(chain_rows([("N2 芯片设计", "yes", "202611", chip("已送样/验证中", "domestic"),
                                                    chip("已量产供货", "foreign"))]))))
    assert has(bad, "缺少 data-asof")
    old = chain_rows([("N2 芯片设计", "yes", "2025-01", chip("已送样/验证中", "domestic"), chip("已量产供货", "foreign"))])
    assert has(errs(report(chain=chain_table(old))), "超过 18 个月")
    assert not has(errs(report(chain=chain_table(old.replace("为何关键", "为何关键（信息较旧，需访谈核实）")))), "超过 18 个月")
    recent = chain_rows([("N2 芯片设计", "yes", "2025-06", chip("已送样/验证中", "domestic"), chip("已量产供货", "foreign"))])
    assert not has(errs(report(chain=chain_table(recent))), "超过 18 个月")


def test_the_report_date_is_required_for_the_staleness_rule():
    assert has(errs(report(report_date="")), "report-date")


def test_required_columns_are_checked_by_name():
    out = errs(report(chain=chain_table(headers=["节点", "作用", "为何关键", "状态", "截至", "来源"])))
    assert has(out, "缺少含「国内」的列") and has(out, "缺少含「国外」的列")


# ---------- 候选池：不设上限、尽列、留痕、拆表 ----------

def test_a_pool_of_only_seven_is_fine_and_the_top_table_does_not_pad():
    assert errs(report(pool=[pool_row(f"厂商{i}") for i in range(1, 8)],
                       top=top_table([top_row(f"厂商{i}", i) for i in range(1, 8)]))) == []


def test_a_top_table_longer_than_the_pool_is_padding():
    pool = [pool_row(f"厂商{i}") for i in range(1, 8)]
    out = errs(report(pool=pool, top=top_table([top_row(f"厂商{i}", i) for i in range(1, 9)])))
    assert has(out, "多于候选池的 7 家")


def test_the_sixth_foreign_company_can_make_the_global_top_ten():
    """The first implementation cut overseas to five before merging; the pool has no cap, so #6 can rank."""
    foreign = [pool_row(f"海外{i}", "美国") for i in range(1, 9)]
    domestic = [pool_row(f"国内{i}", "中国", "独立公司") for i in range(1, 5)]
    top = top_table([top_row("海外1", 1), top_row("国内1", 2), top_row("海外6", 3), top_row("海外2", 4)])
    out = errs(report(pool=foreign + domestic, top=top, follow=follow_table([follow_row("国内1")]),
                      gap=gap_table([gap_row()], lead="海外1")))
    assert out == []


def test_a_top_company_must_come_from_the_full_pool():
    out = errs(report(top=top_table([top_row("厂商1", 1), top_row("没进候选池的公司", 2)])))
    assert has(out, "不在候选池里：排名必须从完整候选池产生")


def test_a_pool_table_longer_than_twelve_rows_must_be_split():
    big = [pool_row(f"厂商{i}") for i in range(1, 22)]
    out = errs(report(pool=big, top=top_table([top_row("厂商1", 1)])))
    assert has(out, "pool 表有 21 行") and has(out, "拆成多张窄表")


def test_a_big_pool_split_into_several_tables_passes():
    """More than twenty companies, split by region: every table within the row limit, one pool overall."""
    html = report(pool=[pool_row(f"海外{i}") for i in range(1, 11)], top=top_table([top_row("海外1", 1)]),
                  follow=follow_table([follow_row("海外1")]), gap=gap_table([gap_row()], lead="海外1"))
    second = pool_table([pool_row(f"国内{i}", "中国") for i in range(1, 12)])
    html = html.replace(SCOPE, SCOPE + second)
    assert errs(html) == []
    assert not has(errs(html), "拆成多张窄表")


def test_a_company_listed_twice_in_the_pool_is_reported():
    assert has(errs(report(pool=[pool_row("厂商1"), pool_row("厂商1")])), "「厂商1」出现了 2 次")


def test_the_pool_must_state_its_search_scope_cutoff_exclusions_and_non_exhaustiveness():
    assert has(errs(report(scope="")), "缺少检索留痕")
    weak = '<p data-kind="pool-scope">我们搜过了。</p>'
    out = errs(report(scope=weak))
    assert has(out, "非穷尽") and has(out, "检索截止年月") and has(out, "排除了哪类主体")


def test_pool_rows_need_a_role_from_the_fixed_list_and_one_stage_chip():
    out = errs(report(pool=[pool_row("厂商1", role="某某公司"), pool_row("厂商2")]))
    assert has(out, "主体角色须以")
    two = pool_row("厂商1").replace("</td><td>〔S1〕</td></tr>", chip("已披露研发", "", "S1") + "</td><td>〔S1〕</td></tr>")
    assert has(errs(report(pool=[two, pool_row("厂商2")])), "当前阶段须恰好有一个状态标签")


def test_the_follow_up_table_only_follows_companies_in_the_pool_and_uses_the_fixed_visit_values():
    out = errs(report(follow=follow_table([follow_row("路人公司"), follow_row("厂商2", visit="也许")])))
    assert has(out, "不在候选池里，跟进表只能跟进池内的公司") and has(out, "是否列入定向拜访池须为 是 / 观察 / 否")


# ---------- Top 10：不做加权总分，并列保留同名次 ----------

def test_ranks_keep_ties_and_skip_like_competition_ranking():
    assert errs(report(top=top_table([top_row("厂商1", 1), top_row("厂商2", 2), top_row("厂商3", 2), top_row("厂商4", 4)]))) == []
    out = errs(report(top=top_table([top_row("厂商1", 1), top_row("厂商2", 2), top_row("厂商3", 2), top_row("厂商4", 3)])))
    assert has(out, "不符合“并列保留同名次”")


def test_ranks_must_start_at_one_and_not_run_past_ten():
    assert has(errs(report(top=top_table([top_row("厂商1", 2)]))), "不符合“并列保留同名次”")
    pool = [pool_row(f"厂商{i}") for i in range(1, 13)]
    top = top_table([top_row(f"厂商{i}", i) for i in range(1, 13)])
    assert has(errs(report(pool=pool, top=top)), "名次 11 超过 10")


def test_a_tie_for_tenth_place_lists_every_tied_company():
    pool = [pool_row(f"厂商{i}") for i in range(1, 13)]
    rows = [top_row(f"厂商{i}", i) for i in range(1, 10)] + [top_row("厂商10", 10), top_row("厂商11", 10)]
    assert errs(report(pool=pool, top=top_table(rows))) == []


def test_a_weighted_total_score_is_refused():
    out = errs(report(basis='<p data-kind="rank-basis">按加权总分排序，综合得分最高者第一。</p>'))
    assert has(out, "不得做加权总分，却出现了「加权」") and has(out, "「综合得分」")


def test_the_rank_basis_is_required():
    assert has(errs(report(basis="")), "缺少排序口径说明")


def test_every_top_row_needs_a_reason_and_a_source():
    out = errs(report(top=top_table([top_row("厂商1", 1, reason="", cite="")])))
    assert has(out, "缺少入选理由") and has(out, "既没有来源编号")


def test_when_data_is_not_enough_a_benchmark_list_is_unranked_and_says_so():
    ok = errs(report(top=top_table([top_row("厂商1", None), top_row("厂商2", None)], mode="benchmark"),
                     basis='<p data-kind="rank-basis">资料不足以判定名次，列为已核实的重点对标厂商，不排序。</p>'))
    assert ok == []
    bad = errs(report(top=top_table([top_row("厂商1", 1)], mode="benchmark")))
    assert has(bad, "不应有 data-rank") and has(bad, "须写明“不排序”")


def test_a_top_table_must_declare_its_mode():
    html = report().replace(' data-mode="ranked"', "")
    assert has(errs(html), "须声明 data-mode")


# ---------- 指标差距：同工况才算差距 ----------

def test_the_same_metric_under_different_conditions_is_marked_not_comparable():
    out = errs(report(gap=gap_table([gap_row(lead="Ku 波段, 25°C", target="X 波段, 85°C", comparable="yes", diff="低 3 dB")])))
    assert has(out, "两边工况不同") and has(out, "不得算出差距数字")


def test_not_comparable_rows_say_why_and_carry_the_flag():
    ok = errs(report(gap=gap_table([gap_row(lead="Ku 波段, 25°C", target="X 波段, 85°C", comparable="no",
                                            diff="不可比：频段与温度不同")])))
    assert ok == []


def test_the_same_conditions_are_comparable_and_flagged_so():
    assert has(errs(report(gap=gap_table([gap_row(comparable="no")]))), "工况相同，应标 data-comparable=\"yes\"")


def test_a_gap_table_needs_conditions_a_diff_cell_and_a_lead_in_the_pool():
    row = '<tr data-metric="增益"><td>增益</td><td>x</td><td>1</td><td>2</td><td data-col="diff">3</td><td>〔S1〕</td></tr>'
    assert has(errs(report(gap=gap_table([row]))), "缺少 data-cond-lead")
    assert has(errs(report(gap=gap_table([gap_row()], lead="不在池里的公司"))), "龙头「不在池里的公司」不在候选池里")


# ---------- 赛道定位 ----------

def test_the_position_verdict_is_one_of_three_and_the_phase_does_not_presuppose():
    assert errs(report(position=position_table([position_row(phase="未突破", verdict="暂缓"),
                                                position_row("产品线 B", "已红海量产", "观察")]))) == []
    out = errs(report(position=position_table([position_row(phase="还行", verdict="再看看")])))
    assert has(out, "data-phase 须为") and has(out, "data-verdict 须为")


def test_the_focus_area_list_needs_a_version_or_the_match_is_a_gap():
    assert has(errs(report(position=position_table([position_row()], version=""))), "重点领域清单须带版本")
    assert errs(report(position=position_table([position_row(field=GAP + " 待确认")], version=""))) == []


def test_the_position_conclusion_is_echoed_in_the_investment_points():
    assert has(errs(report(echo=False)), "没有在「〇、投资要点」里呼应")


def test_each_product_line_gets_its_own_row_with_a_source_or_gap():
    out = errs(report(position=position_table([position_row("产品线 A", cite=""), position_row("产品线 B")])))
    assert has(out, "既没有来源编号") and has(out, "产品线 A")


# ---------- 国产替代空间 ----------

def test_the_substitution_chain_needs_both_layers_and_every_method():
    short = subst_table(subst_rows_ok()[:2])
    out = errs(report(subst=short))
    assert has(out, "data-layer=\"cap\"") and has(out, "data-layer=\"reachable\"")
    for m in ("bottom-up", "reconcile", "sensitivity", "export-control"):
        assert has(out, f"data-method=\"{m}\""), m


def test_a_missing_input_may_be_a_gap_with_the_formula_but_not_silently_blank():
    rows = subst_rows_ok()
    rows[0] = subst_row(1, "全球", "芯片", method="top-down", value="")
    assert has(errs(report(subst=subst_table(rows))), "既没有数字也没有 [DATA NEEDED]")
    assert errs(report(subst=subst_table(subst_rows_ok()))) == []


def test_a_value_needs_a_unit():
    rows = subst_rows_ok()
    rows[0] = subst_row(1, "全球", "芯片", method="top-down", unit="")
    assert has(errs(report(subst=subst_table(rows))), "有数值就必须有单位")


def test_switching_scope_or_level_inside_a_chain_requires_a_conversion_note():
    rows = subst_rows_ok()
    rows[1] = subst_row(2, "中国", "芯片", method="top-down", conv="")
    assert has(errs(report(subst=subst_table(rows))), "须有“换算”说明")
    rows[1] = subst_row(2, "全球", "整机", method="top-down", conv="")
    assert has(errs(report(subst=subst_table(rows))), "不得混用全球与中国、整机与芯片、通道数与芯片数")


def test_scope_level_year_and_step_must_be_declared_and_valid():
    bad = subst_row(1, "亚洲", "器件", year="去年", method="top-down")
    out = errs(report(subst=subst_table([bad] + subst_rows_ok()[1:])))
    assert has(out, "data-scope 须为") and has(out, "data-level 须为") and has(out, "data-year 须为四位年份")
    dup = subst_rows_ok()
    dup[1] = subst_row(1, "中国", "芯片", method="top-down", conv="换算：")
    assert has(errs(report(subst=subst_table(dup))), "data-step 须为不重复的正整数")


# ---------- 缺口计入附录 A ----------

def two_gaps():
    return chain_table(chain_rows([
        ("N2 芯片设计", "yes", "2026-11", chip("公开证据不足", "domestic", "") + '<span class="gap">[DATA NEEDED: 甲]</span>',
         chip("公开证据不足", "foreign", "") + '<span class="gap">[DATA NEEDED: 乙]</span>')]))


def test_every_distinct_gap_needs_an_interview_question_in_appendix_a1():
    # two chain gaps + the substitution rows' shared gap text = 3 distinct gaps
    out = errs(report(chain=two_gaps(), a1=1))
    assert has(out, "有 3 个不同的 [DATA NEEDED] 缺口，附录 A.1 只有 1 条问题")
    assert errs(report(chain=two_gaps(), a1=3)) == []


def test_the_same_gap_text_repeated_counts_once():
    chain = chain_table(chain_rows([
        ("N2 芯片设计", "yes", "2026-11", chip("公开证据不足", "domestic", "") + GAP, chip("公开证据不足", "foreign", "") + GAP),
    ]))
    assert not has(errs(report(chain=chain, a1=6)), "附录 A.1")


# ---------- 拼写错误不能让表悄悄跳过检查 ----------

def test_a_misspelled_data_kind_next_to_real_track_tables_is_reported_not_skipped():
    typo = report().replace('data-kind="top"', 'data-kind="tpo"')
    out = errs(typo)
    assert has(out, 'data-kind="tpo" 不是赛道定位的表格种类')


def test_a_report_with_only_unknown_kinds_is_still_left_alone():
    assert errs('<main><table data-kind="chian"><tr><td>x</td></tr></table></main>') == []
