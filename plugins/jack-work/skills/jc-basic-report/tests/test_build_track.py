"""Seam: scripts/build.py × track_check — the track-positioning tables stand or fall at build time (issue #27)."""
from __future__ import annotations

from pathlib import Path

from conftest import run_build
from test_track_check import (chain_rows, chain_table, chip, pool_row, report, top_row, top_table)


def build_html(tmp_path: Path, html: str, *extra: str):
    src = tmp_path / "report.src.html"
    src.write_text(html, encoding="utf-8")
    return run_build(src, tmp_path / "report.html", *extra)


def test_a_well_formed_track_report_builds(tmp_path):
    res = build_html(tmp_path, report())
    assert res.returncode == 0, res.stderr


def test_a_report_without_track_tables_builds_as_before(tmp_path):
    res = build_html(tmp_path, '<html><head><title>T · R</title></head><body><main id="report"><h2 id="s0">〇</h2><p>x</p>'
                     "</main></body></html>")
    assert res.returncode == 0, res.stderr


def test_a_violation_fails_the_build_and_lists_every_reason(tmp_path):
    bad = report(chain=chain_table(chain_rows([("N2 芯片设计", "yes", "2026-11", chip("已量产供货", "domestic", "S4"),
                                               chip("已量产供货", "foreign", "S1"))])),
                 top=top_table([top_row("路人公司", 1)]))
    res = build_html(tmp_path, bad)
    assert res.returncode == 1
    assert "赛道定位部分检查失败" in res.stderr
    assert "「已量产供货」须有至少一条一手来源" in res.stderr
    assert "排名必须从完整候选池产生" in res.stderr


def test_draft_mode_skips_the_track_check_for_previews(tmp_path):
    res = build_html(tmp_path, report(pool=[pool_row("厂商1")], top=top_table([top_row("路人公司", 1)])), "--draft")
    assert res.returncode == 0, res.stderr


def test_the_track_check_also_runs_from_the_command_line(tmp_path):
    import subprocess
    import sys
    from conftest import SKILL
    src = tmp_path / "r.src.html"
    src.write_text(report(top=top_table([top_row("路人公司", 1)])), encoding="utf-8")
    res = subprocess.run([sys.executable, str(SKILL / "scripts" / "track_check.py"), str(src)], capture_output=True, text=True)
    assert res.returncode == 1 and "FAIL" in res.stdout and "排名必须从完整候选池产生" in res.stderr
    src.write_text(report(), encoding="utf-8")
    ok = subprocess.run([sys.executable, str(SKILL / "scripts" / "track_check.py"), str(src)], capture_output=True, text=True)
    assert ok.returncode == 0 and ok.stdout.strip() == "OK（检查了 7 张赛道表）"
    src.write_text('<main><table data-kind="chian"><tr><td>x</td></tr></table></main>', encoding="utf-8")
    none = subprocess.run([sys.executable, str(SKILL / "scripts" / "track_check.py"), str(src)], capture_output=True, text=True)
    assert none.returncode == 2 and "未检查" in none.stderr and "OK" not in none.stdout, "nothing checked is not a pass"
