#!/usr/bin/env python3
"""赛道定位部分（产业链、竞争格局、赛道定位、国产替代空间）的构建期结构检查。

报告源文件用 `data-kind` 标出结构化表格，本脚本用 HTML 解析器逐行检查（不靠子串）：

  chain          产业链节点 × 国内/国外突破状态
  pool           候选池（识别表）
  pool-follow    候选池（跟进表）
  top            Top 10 重点标注（或不排序的重点对标）
  gap-compare    本公司与龙头的指标差距对照
  position       赛道定位小节
  substitution   国产替代空间（公式链）

设计原则（见 references/outline.md 与 SKILL.md「赛道定位」）：

* 没有这些表的旧报告完全不受影响。
* 脚本只检查**结构与可追溯性**：每行有来源编号或缺口标记、状态标签与证据档位相符、名次口径自洽、
  工况不同的指标标“不可比”。**原文是否真的支撑结论，脚本无法判断**，需要人工回查来源。
* “查不到”不等于“未突破”：`公开证据不足` 是默认档位，`未突破` 只能带明确的检索范围与证据。
* 数字的算术（分项合计、比例、倍数）仍靠作者自查，本脚本不替你算。
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

TRACK_KINDS = ("chain", "pool", "pool-follow", "top", "gap-compare", "position", "substitution")

# 突破状态：标签文字 -> 样式类（标签文字始终显示，颜色只是冗余提示）
STATUS = {
    "已量产供货": "st-prod",
    "已送样/验证中": "st-sample",
    "已披露研发": "st-rd",
    "公开证据不足": "st-gap",
    "未突破": "st-none",
}
STATUS_CLASSES = set(STATUS.values())
ROLES = ("独立公司", "上市集团业务线", "自用厂商", "客户兼潜在自研方")
VERDICTS = ("跟踪", "观察", "暂缓")
PHASES = ("未突破", "正在突破", "已红海量产")
SCOPES = ("全球", "中国")
LEVELS = ("芯片", "模块", "整机")
POOL_MAX_ROWS = 12  # 单张候选池表的行数上限：超过就按“国内/国外 × 档位”拆表
STALE_MONTHS = 18
REQUIRED_METHODS = ("top-down", "bottom-up", "reconcile", "sensitivity", "export-control")
REQUIRED_HEADERS = {
    "chain": ("节点", "国内", "国外", "来源"),
    "pool": ("公司", "国别", "角色", "产品", "阶段", "来源"),
    "pool-follow": ("公司", "融资", "拜访", "核实", "来源"),
    "top": ("公司", "理由", "来源"),
    "gap-compare": ("指标", "条件", "差距", "来源"),
    "position": ("产品线", "节点", "重点领域", "结论", "改变判断"),
    "substitution": ("步骤", "数值", "单位", "年份", "来源"),
}
FORBIDDEN_RANK_WORDS = ("加权", "总分", "综合得分", "综合评分")

SRC_REF = re.compile(r"〔(S\d+)〕")
ASOF = re.compile(r"^\d{4}-(?:0[1-9]|1[0-2])$")
YEAR = re.compile(r"^\d{4}$")
GAP_TEXT = re.compile(r"\[DATA NEEDED")


# ---------- 解析 ----------

class _Cell:
    def __init__(self, tag: str, attrs: dict):
        self.tag, self.attrs = tag, attrs
        self.text: list[str] = []
        self.chips: list[dict] = []
        self.gaps: list[str] = []

    @property
    def t(self) -> str:
        return re.sub(r"\s+", " ", "".join(self.text)).strip()

    @property
    def cites(self) -> "set[str]":
        return set(SRC_REF.findall("".join(self.text)))


class _Row:
    def __init__(self, attrs: dict, head: bool):
        self.attrs, self.head = attrs, head
        self.cells: list[_Cell] = []

    @property
    def t(self) -> str:
        return " ".join(c.t for c in self.cells)

    @property
    def cites(self) -> "set[str]":
        s: set[str] = set()
        for c in self.cells:
            s |= c.cites
            for chip in c.chips:
                s |= set(chip["src"])
        return s

    @property
    def gaps(self) -> "list[str]":
        return [g for c in self.cells for g in c.gaps]

    @property
    def chips(self) -> "list[dict]":
        return [ch for c in self.cells for ch in c.chips]


class _Table:
    def __init__(self, attrs: dict, section: str, h2: str):
        self.attrs, self.section, self.h2 = attrs, section, h2
        self.kind = attrs.get("data-kind", "")
        self.headers: list[str] = []
        self.rows: list[_Row] = []


class _Doc(HTMLParser):
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables: list[_Table] = []
        self.unknown_kinds: list[str] = []    # top-level tables whose data-kind is not a track kind (usually a typo)
        self.blocks: list[dict] = []          # non-table elements carrying data-kind
        self.sources: dict[str, dict] = {}
        self.meta: dict[str, str] = {}
        self.gap_texts: list[str] = []
        self.a1_questions = 0
        self.h2 = ""
        self.h3 = ""
        self._table: "_Table | None" = None
        self._table_depth = 0
        self._row: "_Row | None" = None
        self._cell: "_Cell | None" = None
        self._in_thead = False
        self._span_stack: list["str | None"] = []
        self._chip: "dict | None" = None
        self._gap: "list[str] | None" = None
        self._ol: list[str] = []
        self._li: "dict | None" = None
        self._block_stack: list[dict] = []
        self._heading: "tuple[str, list[str]] | None" = None

    # -- helpers
    def _cur(self) -> "_Cell | None":
        return self._cell if self._table is not None else None

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        cls = a.get("class", "").split()
        if tag == "meta" and a.get("name"):
            self.meta[a["name"]] = a.get("content", "")
        if tag in ("h2", "h3"):
            self._heading = (tag, [])
            if tag == "h2":
                self.h2 = a.get("id", "")
        if tag == "table":
            if self._table is None and a.get("data-kind") in TRACK_KINDS:
                self._table = _Table(a, self.h3, self.h2)
                self.tables.append(self._table)
                self._table_depth = 1
            elif self._table is not None:
                self._table_depth += 1
            elif a.get("data-kind"):
                self.unknown_kinds.append(a["data-kind"])
        elif self._table is not None and self._table_depth == 1:
            if tag == "thead":
                self._in_thead = True
            elif tag == "tr":
                self._row = _Row(a, self._in_thead)
                if not self._in_thead:
                    self._table.rows.append(self._row)
            elif tag in ("td", "th") and self._row is not None:
                self._cell = _Cell(tag, a)
                self._row.cells.append(self._cell)
        if tag == "span":
            kind = None
            if "st" in cls and any(c in STATUS_CLASSES for c in cls):
                kind = "chip"
                self._chip = {"classes": [c for c in cls if c in STATUS_CLASSES], "text": [], "attrs": a,
                              "src": [s for s in re.split(r"[,\s]+", a.get("data-src", "")) if s]}
            elif "gap" in cls and "legend" not in cls:
                kind = "gap"
                self._gap = []
            self._span_stack.append(kind)
        elif tag not in self.VOID:
            pass
        if tag == "ol":
            self._ol.append("sources" if "sources" in cls else "qa" if "qa" in cls else "")
        if tag == "li":
            if self._ol and self._ol[-1] == "sources" and a.get("id"):
                self._li = {"id": a["id"], "tier": a.get("data-tier", ""), "origin": a.get("data-origin", ""), "text": []}
            elif self._ol and self._ol[-1] == "qa" and self.h3.strip().startswith("A.1"):
                self.a1_questions += 1
        if a.get("data-kind") and tag != "table" and tag not in self.VOID:
            rec = {"tag": tag, "kind": a["data-kind"], "attrs": a, "text": [], "h2": self.h2, "depth": 0}
            self._block_stack.append(rec)
            self.blocks.append(rec)
        elif self._block_stack and tag == self._block_stack[-1]["tag"]:
            self._block_stack[-1]["depth"] += 1

    def handle_endtag(self, tag):
        if tag in ("h2", "h3") and self._heading and self._heading[0] == tag:
            text = re.sub(r"\s+", " ", "".join(self._heading[1])).strip()
            if tag == "h3":
                self.h3 = text
            self._heading = None
        if tag == "span" and self._span_stack:
            kind = self._span_stack.pop()
            if kind == "chip" and self._chip is not None:
                chip = self._chip
                chip["label"] = re.sub(r"\s+", " ", "".join(chip["text"])).strip()
                if self._cur() is not None:
                    self._cur().chips.append(chip)
                self._chip = None
            elif kind == "gap" and self._gap is not None:
                text = re.sub(r"\s+", " ", "".join(self._gap)).strip()
                self.gap_texts.append(text)
                if self._cur() is not None:
                    self._cur().gaps.append(text)
                self._gap = None
        if tag == "ol" and self._ol:
            self._ol.pop()
        if tag == "li" and self._li is not None:
            self._li["text"] = "".join(self._li["text"])
            self.sources[self._li["id"]] = self._li
            self._li = None
        if self._table is not None:
            if tag == "table":
                self._table_depth -= 1
                if self._table_depth == 0:
                    self._table = None
                    self._row = self._cell = None
            elif self._table_depth == 1:
                if tag == "thead":
                    self._in_thead = False
                elif tag == "tr":
                    if self._row is not None and self._row.head:
                        self._table.headers = [c.t for c in self._row.cells]
                    self._row = self._cell = None
                elif tag in ("td", "th"):
                    self._cell = None
        if self._block_stack and tag == self._block_stack[-1]["tag"]:
            if self._block_stack[-1]["depth"] > 0:
                self._block_stack[-1]["depth"] -= 1
            else:
                self._block_stack.pop()

    def handle_data(self, data):
        if self._heading:
            self._heading[1].append(data)
        if self._li is not None:
            self._li["text"].append(data)
        if self._chip is not None:
            self._chip["text"].append(data)
        if self._gap is not None:
            self._gap.append(data)
        c = self._cur()
        if c is not None:
            c.text.append(data)
        for b in self._block_stack:
            b["text"].append(data)


def parse(html: str) -> _Doc:
    d = _Doc()
    d.feed(html)
    d.close()
    return d


def has_track_tables(html: str) -> bool:
    return bool(parse(html).tables)


# ---------- 检查 ----------

def _months_between(a: str, b: dt.date) -> int:
    y, m = int(a[:4]), int(a[5:7])
    return (b.year - y) * 12 + (b.month - m)


def _resolve(doc: _Doc, sid: str) -> "tuple[str, str]":
    """沿 data-origin 追到原始来源，返回 (原始来源 id, 档位)。互相转载按同一原始来源处理。"""
    seen = set()
    while sid in doc.sources and doc.sources[sid]["origin"] and sid not in seen:
        seen.add(sid)
        sid = doc.sources[sid]["origin"]
    return sid, doc.sources.get(sid, {}).get("tier", "")


def _qual(table: _Table, row: _Row) -> str:
    n = table.rows.index(row) + 1
    name = row.attrs.get("data-node") or row.attrs.get("data-company") or row.attrs.get("data-metric") or \
        row.attrs.get("data-line") or row.attrs.get("data-step") or ""
    return f"{table.kind} 表第 {n} 行" + (f"（{name}）" if name else "")


def check_track(html: str) -> "list[str]":
    doc = parse(html)
    if not doc.tables:
        return []
    errs: list[str] = []
    kinds = {t.kind for t in doc.tables}
    for k in doc.unknown_kinds:
        # once a report uses the track tables, a table with another data-kind is almost surely a typo and would
        # silently skip every check
        errs.append(f"表格的 data-kind=\"{k}\" 不是赛道定位的表格种类（{' / '.join(TRACK_KINDS)}）：拼写错误会让这张表不被检查")

    report_date = None
    rd = doc.meta.get("report-date", "")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", rd):
        try:
            report_date = dt.date.fromisoformat(rd)
        except ValueError:
            report_date = None
    if report_date is None:
        errs.append("缺少 <meta name=\"report-date\" content=\"YYYY-MM-DD\">（信息时效检查要用）")

    pool_companies: dict[str, int] = {}
    for t in doc.tables:
        if t.kind == "pool":
            for r in t.rows:
                key = _norm(r.attrs.get("data-company", ""))
                if key:
                    pool_companies[key] = pool_companies.get(key, 0) + 1

    for t in doc.tables:
        for need in REQUIRED_HEADERS[t.kind]:
            if not any(need in h for h in t.headers):
                errs.append(f"{t.kind} 表缺少含「{need}」的列")
        if not t.rows:
            errs.append(f"{t.kind} 表没有数据行")
        for r in t.rows:
            where = _qual(t, r)
            for c in r.cites:
                if c not in doc.sources:
                    errs.append(f"{where}：引用〔{c}〕，附录 B 里没有对应条目")
            if not r.cites and not r.gaps:
                errs.append(f"{where}：既没有来源编号〔Sx〕也没有 [DATA NEEDED] 缺口标记")
            _check_stale(errs, where, r, report_date)
        {"chain": _chain, "pool": _pool, "pool-follow": _follow, "top": _top, "gap-compare": _gapcmp,
         "position": _position, "substitution": _subst}[t.kind](doc, t, pool_companies, errs)

    if "pool" in kinds:
        dup = [k for k, n in pool_companies.items() if n > 1]
        for k in dup:
            errs.append(f"候选池里「{k}」出现了 {pool_companies[k]} 次")
        scopes = [b for b in doc.blocks if b["kind"] == "pool-scope"]
        if not scopes:
            errs.append("候选池缺少检索留痕（data-kind=\"pool-scope\"：检索范围、截止年月、排除主体及理由、“非穷尽”声明）")
        for b in scopes:
            txt = re.sub(r"\s+", "", "".join(b["text"]))
            if "非穷尽" not in txt:
                errs.append("pool-scope 必须声明“公开可查范围内尽列，非穷尽”")
            if not re.search(r"\d{4}-\d{2}|\d{4}年\d{1,2}月", txt):
                errs.append("pool-scope 必须写明检索截止年月")
            if "排除" not in txt:
                errs.append("pool-scope 必须写明排除了哪类主体及理由（没有排除也要写“未排除”）")
    if "position" in kinds and not any(b["kind"] == "position-echo" and b["h2"] == "s0" for b in doc.blocks):
        errs.append("赛道定位结论没有在「〇、投资要点」里呼应（data-kind=\"position-echo\"，放在 id=\"s0\" 的章节内）")
    if doc.tables:
        distinct = {g for g in doc.gap_texts if g}
        if doc.a1_questions < len(distinct):
            errs.append(f"报告有 {len(distinct)} 个不同的 [DATA NEEDED] 缺口，附录 A.1 只有 {doc.a1_questions} 条问题："
                        "每个缺口都应对应一个访谈问题")
    return errs


def _norm(s: str) -> str:
    return re.sub(r"[\s\W_]+", "", s).casefold()


def _check_stale(errs, where, row, report_date):
    asof = row.attrs.get("data-asof", "")
    if "data-asof" in row.attrs and not ASOF.match(asof):
        errs.append(f"{where}：data-asof 须为 YYYY-MM，实际 {asof!r}")
    elif asof and report_date is not None and _months_between(asof, report_date) > STALE_MONTHS \
            and "信息较旧" not in row.t:
        errs.append(f"{where}：截至 {asof} 距报告日期超过 {STALE_MONTHS} 个月，须标“信息较旧，需访谈核实”")


def _check_chip(doc, errs, where, chip, cell_gaps):
    label, classes = chip["label"], chip["classes"]
    if label not in STATUS:
        errs.append(f"{where}：状态标签「{label}」不在 {' / '.join(STATUS)} 之内")
        return
    if STATUS[label] not in classes:
        errs.append(f"{where}：标签「{label}」应使用样式 {STATUS[label]}，实际 {classes}")
    for s in chip["src"]:
        if s not in doc.sources:
            errs.append(f"{where}：状态「{label}」引用的来源 {s} 在附录 B 里没有对应条目")
    resolved = {_resolve(doc, s) for s in chip["src"] if s in doc.sources}
    if label == "已量产供货":
        if not any(tier == "primary" for _, tier in resolved):
            errs.append(f"{where}：「已量产供货」须有至少一条一手来源（附录 B 条目标 data-tier=\"primary\"；"
                        "转载按原始来源计）。没有一手证据的，降级为「已送样/验证中」或「公开证据不足」")
    elif label in ("已送样/验证中", "已披露研发"):
        if not resolved:
            errs.append(f"{where}：「{label}」须在 data-src 里指明依据的来源")
    elif label == "公开证据不足":
        if not cell_gaps:
            errs.append(f"{where}：「公开证据不足」须同时写 [DATA NEEDED: 缺什么证据，检索范围与截止日期]")
    elif label == "未突破":
        if not chip["attrs"].get("data-scope", "").strip() or not resolved:
            errs.append(f"{where}：「未突破」只有范围明确、直接支撑否定的材料才能写：须有 data-scope（检索或否定的范围）"
                        "和 data-src（直接支撑的来源）；查不到不等于未突破，应写「公开证据不足」")


def _chain(doc, t, pool, errs):
    if not any(r.attrs.get("data-target") == "yes" for r in t.rows):
        errs.append("chain 表里没有标出目标节点（某一行 data-target=\"yes\"）")
    for r in t.rows:
        where = _qual(t, r)
        if not r.attrs.get("data-node", "").strip():
            errs.append(f"{where}：缺少 data-node")
        if not ASOF.match(r.attrs.get("data-asof", "")):
            errs.append(f"{where}：缺少 data-asof（截至年月，YYYY-MM）")
        sides = {}
        for cell in r.cells:
            for chip in cell.chips:
                side = chip["attrs"].get("data-side", "")
                sides.setdefault(side, []).append(chip)
                _check_chip(doc, errs, where, chip, cell.gaps)
        for side, label in (("domestic", "国内"), ("foreign", "国外")):
            if len(sides.get(side, [])) != 1:
                errs.append(f"{where}：{label}状态须恰好有一个状态标签（data-side=\"{side}\"），实际 {len(sides.get(side, []))} 个")


def _pool(doc, t, pool, errs):
    if len(t.rows) > POOL_MAX_ROWS:
        errs.append(f"pool 表有 {len(t.rows)} 行，超过 {POOL_MAX_ROWS} 行：请按“国内/国外 × 突破档位”拆成多张窄表")
    role_col = next((i for i, h in enumerate(t.headers) if "角色" in h), None)
    for r in t.rows:
        where = _qual(t, r)
        if not r.attrs.get("data-company", "").strip():
            errs.append(f"{where}：缺少 data-company")
        if not ASOF.match(r.attrs.get("data-asof", "")):
            errs.append(f"{where}：缺少 data-asof（截至年月，YYYY-MM）")
        if role_col is not None and role_col < len(r.cells):
            if not any(r.cells[role_col].t.startswith(x) for x in ROLES):
                errs.append(f"{where}：主体角色须以 {' / '.join(ROLES)} 之一开头，实际「{r.cells[role_col].t[:12]}」")
        chips = r.chips
        if len(chips) != 1:
            errs.append(f"{where}：当前阶段须恰好有一个状态标签，实际 {len(chips)} 个")
        for cell in r.cells:
            for chip in cell.chips:
                _check_chip(doc, errs, where, chip, cell.gaps)


def _follow(doc, t, pool, errs):
    visit_col = next((i for i, h in enumerate(t.headers) if "拜访" in h), None)
    for r in t.rows:
        where = _qual(t, r)
        key = _norm(r.attrs.get("data-company", ""))
        if not key:
            errs.append(f"{where}：缺少 data-company")
        elif key not in pool:
            errs.append(f"{where}：「{r.attrs.get('data-company')}」不在候选池里，跟进表只能跟进池内的公司")
        if visit_col is not None and visit_col < len(r.cells) and r.cells[visit_col].t not in ("是", "观察", "否"):
            errs.append(f"{where}：是否列入定向拜访池须为 是 / 观察 / 否，实际「{r.cells[visit_col].t[:8]}」")


def _top(doc, t, pool, errs):
    mode = t.attrs.get("data-mode", "")
    if mode not in ("ranked", "benchmark"):
        errs.append("top 表须声明 data-mode=\"ranked\"（排名）或 \"benchmark\"（资料不足，不排序的重点对标）")
        return
    basis = [b for b in doc.blocks if b["kind"] == "rank-basis"]
    text = re.sub(r"\s+", "", "".join(x for b in basis for x in b["text"]))
    if not basis:
        errs.append("top 表缺少排序口径说明（data-kind=\"rank-basis\"）")
    for w in FORBIDDEN_RANK_WORDS:
        if w in text:
            errs.append(f"排序口径不得做加权总分，却出现了「{w}」：改用统一排序主轴加分档加证据")
    if mode == "benchmark" and basis and "不排序" not in text:
        errs.append("benchmark 模式的口径说明须写明“不排序”")
    if "pool" in {x.kind for x in doc.tables} or pool:
        if len(t.rows) > max(len(pool), 0) and pool:
            errs.append(f"top 表有 {len(t.rows)} 行，多于候选池的 {len(pool)} 家：数据不足就少列，不要凑数")
    ranks = []
    for i, r in enumerate(t.rows, 1):
        where = _qual(t, r)
        key = _norm(r.attrs.get("data-company", ""))
        if not key:
            errs.append(f"{where}：缺少 data-company")
        elif pool and key not in pool:
            errs.append(f"{where}：「{r.attrs.get('data-company')}」不在候选池里：排名必须从完整候选池产生")
        reason = next((c for h, c in zip(t.headers, r.cells) if "理由" in h), None)
        if reason is None or not reason.t:
            errs.append(f"{where}：缺少入选理由")
        if mode == "ranked":
            raw = r.attrs.get("data-rank", "")
            if not raw.isdigit() or int(raw) < 1:
                errs.append(f"{where}：ranked 模式的 data-rank 须为正整数，实际 {raw!r}")
                continue
            ranks.append((i, int(raw)))
        elif r.attrs.get("data-rank"):
            errs.append(f"{where}：benchmark 模式不排名，不应有 data-rank")
    prev_rank = 0
    for i, rk in ranks:
        expected = prev_rank if (prev_rank and rk == prev_rank) else i
        if rk != expected:
            errs.append(f"top 表第 {i} 行名次 {rk} 不符合“并列保留同名次”（与上一行并列应同为 {prev_rank}，否则应为 {i}）")
        if rk > 10:
            errs.append(f"top 表第 {i} 行名次 {rk} 超过 10：只重点标注前十（第十名并列时并列者全部列明）")
        prev_rank = rk
    if mode == "benchmark" and len(t.rows) > 10:
        errs.append("benchmark 模式最多十家")


def _gapcmp(doc, t, pool, errs):
    lead = _norm(t.attrs.get("data-lead-company", ""))
    if not lead:
        errs.append("gap-compare 表须声明 data-lead-company（对照的龙头）")
    elif pool and lead not in pool:
        errs.append(f"gap-compare 的龙头「{t.attrs.get('data-lead-company')}」不在候选池里")
    for r in t.rows:
        where = _qual(t, r)
        a, b = _norm(r.attrs.get("data-cond-lead", "")), _norm(r.attrs.get("data-cond-target", ""))
        if not a or not b:
            errs.append(f"{where}：缺少 data-cond-lead / data-cond-target（测试条件、频段、档位）")
            continue
        diff = next((c for c in r.cells if c.attrs.get("data-col") == "diff"), None)
        if diff is None:
            errs.append(f"{where}：缺少差距单元格（data-col=\"diff\"）")
            continue
        comparable = r.attrs.get("data-comparable", "")
        if a != b:
            if "不可比" not in diff.t or comparable != "no":
                errs.append(f"{where}：两边工况不同（{r.attrs['data-cond-lead']} vs {r.attrs['data-cond-target']}），"
                            "差距栏须写“不可比”及原因，且标 data-comparable=\"no\"，不得算出差距数字")
        elif comparable != "yes":
            errs.append(f"{where}：工况相同，应标 data-comparable=\"yes\"")


def _position(doc, t, pool, errs):
    version = t.attrs.get("data-list-version", "").strip()
    for r in t.rows:
        where = _qual(t, r)
        if not r.attrs.get("data-line", "").strip():
            errs.append(f"{where}：缺少 data-line（产品线）")
        if r.attrs.get("data-phase") not in PHASES:
            errs.append(f"{where}：data-phase 须为 {' / '.join(PHASES)}，实际 {r.attrs.get('data-phase')!r}")
        if r.attrs.get("data-verdict") not in VERDICTS:
            errs.append(f"{where}：data-verdict 须为 {' / '.join(VERDICTS)}，实际 {r.attrs.get('data-verdict')!r}")
        else:
            cell = next((c for h, c in zip(t.headers, r.cells) if "结论" in h), None)
            if cell is None or not cell.t.startswith(r.attrs["data-verdict"]):
                errs.append(f"{where}：结论栏须以“{r.attrs['data-verdict']}”开头")
        field = next((c for h, c in zip(t.headers, r.cells) if "重点领域" in h), None)
        if field is not None and not field.gaps and not version:
            errs.append(f"{where}：重点领域清单须带版本或日期（表上 data-list-version），否则基金匹配写 [DATA NEEDED: 待确认]")


def _subst(doc, t, pool, errs):
    prev = None
    steps: set[str] = set()
    methods, layers = set(), set()
    for r in t.rows:
        where = _qual(t, r)
        step = r.attrs.get("data-step", "")
        if not step.isdigit() or step in steps:
            errs.append(f"{where}：data-step 须为不重复的正整数，实际 {step!r}")
        steps.add(step)
        scope, level, year = r.attrs.get("data-scope", ""), r.attrs.get("data-level", ""), r.attrs.get("data-year", "")
        if scope not in SCOPES:
            errs.append(f"{where}：data-scope 须为 {' / '.join(SCOPES)}，实际 {scope!r}")
        if level not in LEVELS:
            errs.append(f"{where}：data-level 须为 {' / '.join(LEVELS)}，实际 {level!r}")
        if not YEAR.match(year):
            errs.append(f"{where}：data-year 须为四位年份，实际 {year!r}")
        method, layer = r.attrs.get("data-method", ""), r.attrs.get("data-layer", "")
        if method and method not in REQUIRED_METHODS:
            errs.append(f"{where}：data-method 须为 {' / '.join(REQUIRED_METHODS)}，实际 {method!r}")
        methods.add(method)
        if layer and layer not in ("cap", "reachable"):
            errs.append(f"{where}：data-layer 须为 cap（存量替代上限）或 reachable（期限内可争取空间），实际 {layer!r}")
        layers.add(layer)
        value = next((c for c in r.cells if c.attrs.get("data-col") == "value"), None)
        unit = next((c for c in r.cells if c.attrs.get("data-col") == "unit"), None)
        if value is None or unit is None:
            errs.append(f"{where}：缺少数值单元格或单位单元格（data-col=\"value\" / \"unit\"）")
        else:
            if not value.gaps and not re.search(r"\d", value.t):
                errs.append(f"{where}：数值栏既没有数字也没有 [DATA NEEDED]（缺关键输入时交付公式加缺口）")
            if not value.gaps and not unit.t:
                errs.append(f"{where}：有数值就必须有单位")
        if prev is not None and prev[2] == method and (prev[0], prev[1]) != (scope, level) and "换算" not in r.t:
            errs.append(f"{where}：口径从（{prev[0]}·{prev[1]}）换成（{scope}·{level}），须有“换算”说明，"
                        "不得混用全球与中国、整机与芯片、通道数与芯片数")
        prev = (scope, level, method)
    for need in ("cap", "reachable"):
        if need not in layers:
            errs.append(f"substitution 表缺少 data-layer=\"{need}\" 的行：国产替代空间要分“存量上限”与“期限内可争取”两层")
    for need in REQUIRED_METHODS:
        if need not in methods:
            errs.append(f"substitution 表缺少 data-method=\"{need}\" 的行（自上而下、自下而上、差异原因、敏感性、出口管制都要有，"
                        "缺数据时写公式加 [DATA NEEDED]）")


# ---------- 命令行 ----------

def main(argv: "list[str]") -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html", type=Path, help="报告源文件")
    a = ap.parse_args(argv)
    html = a.html.read_text(encoding="utf-8")
    n = len(parse(html).tables)
    if n == 0:
        print("未检查：没有找到带 data-kind 的赛道定位表（chain / pool / pool-follow / top / gap-compare / position / substitution）；"
              "若本应有，多半是 data-kind 拼错了", file=sys.stderr)
        return 2
    errs = check_track(html)
    for e in errs:
        print("ERROR: " + e, file=sys.stderr)
    print(f"OK（检查了 {n} 张赛道表）" if not errs else f"FAIL {len(errs)}")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
