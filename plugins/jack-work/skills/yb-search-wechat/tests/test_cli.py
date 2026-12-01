import os
import stat
import subprocess
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path

HERE = Path(__file__).parent
SCRIPT = HERE.parent / "scripts" / "yb_search.py"
FIXTURES = HERE / "fixtures"
FAKE = HERE / "fake_playwright_cli.py"


class Run:
    """Run the CLI against the fake playwright-cli and expose what it did."""

    def __init__(self, args, seq, state=None, inline=False):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        bin_dir = root / "bin"
        bin_dir.mkdir()
        shim = bin_dir / "playwright-cli"
        shim.write_text(f"#!/bin/sh\nexec {sys.executable} {FAKE} \"$@\"\n")
        shim.chmod(shim.stat().st_mode | stat.S_IEXEC)
        self.home = root / "home"
        self.home.mkdir()
        self.state_file = self.home / "state.json"
        if state is not None:
            self.state_file.write_text(state, encoding="utf-8")
        self.log = root / "calls.log"
        work = root / "work"
        work.mkdir()
        env = dict(
            os.environ,
            PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            YB_SEARCH_HOME=str(self.home),
            FAKE_PW_LOG=str(self.log),
            FAKE_PW_SEQ=seq,
            FAKE_PW_FIXTURES=str(FIXTURES),
            YB_SEARCH_NO_SLEEP="1",
        )
        if inline:
            env["FAKE_PW_INLINE"] = "1"
        self.proc = subprocess.run(
            [sys.executable, "-I", str(SCRIPT), *args],
            cwd=work, env=env, capture_output=True, text=True, timeout=60,
        )

    @property
    def calls(self):
        return self.log.read_text(encoding="utf-8").splitlines() if self.log.exists() else []

    def close(self):
        self.tmp.cleanup()


class SearchResultsTests(unittest.TestCase):
    def test_default_run_is_headed_and_prints_numbered_results(self):
        r = Run(["芯动联科 IMU"], seq="results_imu.yml")
        self.addCleanup(r.close)
        self.assertEqual(r.proc.returncode, 0, r.proc.stderr)
        opens = [c for c in r.calls if c.startswith("open")]
        self.assertEqual(len(opens), 1)
        self.assertIn("--headed", opens[0])
        self.assertIn("1. [2025-02-26] 好股研习所 | 芯动联科---机器人IMU芯片龙头", r.proc.stdout)
        self.assertIn("27. [", r.proc.stdout)
        self.assertIn("query=" + urllib.parse.quote("芯动联科 IMU"), opens[0])
        self.assertFalse(any(c.startswith("fill") for c in r.calls))

    def test_inline_snapshot_output_is_understood(self):
        r = Run(["光纤陀螺"], seq="results_imu.yml", inline=True)
        self.addCleanup(r.close)
        self.assertEqual(r.proc.returncode, 0, r.proc.stderr)
        self.assertIn("1. [2025-02-26] 好股研习所", r.proc.stdout)

    def test_wall_on_first_load_is_retried_once_through_the_search_box(self):
        r = Run(["光纤陀螺"], seq="login_wall.yml,results_imu.yml")
        self.addCleanup(r.close)
        self.assertEqual(r.proc.returncode, 0, r.proc.stderr)
        fills = [c for c in r.calls if c.startswith("fill")]
        self.assertEqual(len(fills), 1)
        self.assertIn("光纤陀螺", fills[0])
        self.assertIn("1. [2025-02-26]", r.proc.stdout)

    def test_headless_flag_opts_out_of_headed(self):
        r = Run(["--headless", "光纤陀螺"], seq="results_imu.yml")
        self.addCleanup(r.close)
        opens = [c for c in r.calls if c.startswith("open")]
        self.assertNotIn("--headed", opens[0])


class CookieReuseTests(unittest.TestCase):
    def test_saved_state_is_loaded_before_searching(self):
        r = Run(["光纤陀螺"], seq="results_imu.yml", state='{"cookies": []}')
        self.addCleanup(r.close)
        self.assertEqual(r.proc.returncode, 0, r.proc.stderr)
        loads = [i for i, c in enumerate(r.calls) if c.startswith("state-load")]
        self.assertEqual(len(loads), 1)
        self.assertIn(str(r.state_file), r.calls[loads[0]])
        first_snapshot = next(i for i, c in enumerate(r.calls) if c == "snapshot")
        self.assertLess(loads[0], first_snapshot)

    def test_no_saved_state_means_no_state_load(self):
        r = Run(["光纤陀螺"], seq="results_imu.yml")
        self.addCleanup(r.close)
        self.assertFalse(any(c.startswith("state-load") for c in r.calls))


class LoginWallTests(unittest.TestCase):
    def test_wall_stops_with_exit_3_and_leaves_browser_open(self):
        r = Run(["光纤陀螺"], seq="login_wall.yml")
        self.addCleanup(r.close)
        self.assertEqual(r.proc.returncode, 3)
        self.assertIn("登录", r.proc.stderr)
        self.assertIn("--after-login", r.proc.stderr)
        self.assertFalse(any(c.startswith("close") for c in r.calls))
        self.assertFalse(any(c.startswith("state-save") for c in r.calls))

    def test_wall_with_stale_state_discards_it(self):
        r = Run(["光纤陀螺"], seq="login_wall.yml", state='{"cookies": [{"stale": 1}]}')
        self.addCleanup(r.close)
        self.assertEqual(r.proc.returncode, 3)
        self.assertFalse(r.state_file.exists())


class AfterLoginTests(unittest.TestCase):
    def test_after_login_reuses_open_browser_saves_state_then_searches(self):
        r = Run(["--after-login", "光纤陀螺"], seq="results_imu.yml")
        self.addCleanup(r.close)
        self.assertEqual(r.proc.returncode, 0, r.proc.stderr)
        self.assertFalse(any(c.startswith("open") for c in r.calls))
        saves = [i for i, c in enumerate(r.calls) if c.startswith("state-save")]
        self.assertEqual(len(saves), 1)
        self.assertIn(str(r.state_file), r.calls[saves[0]])
        last_snapshot = max(i for i, c in enumerate(r.calls) if c == "snapshot")
        self.assertLess(saves[0], last_snapshot)
        self.assertIn("1. [2025-02-26]", r.proc.stdout)

    def test_after_login_while_still_walled_does_not_save_state(self):
        r = Run(["--after-login", "光纤陀螺"], seq="login_wall.yml")
        self.addCleanup(r.close)
        self.assertEqual(r.proc.returncode, 3)
        self.assertFalse(any(c.startswith("state-save") for c in r.calls))


if __name__ == "__main__":
    unittest.main()
