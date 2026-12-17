import sys
import unittest
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "scripts"))
from yb_search import parse_snapshot  # noqa: E402


def fixture(name):
    return (HERE / "fixtures" / name).read_text(encoding="utf-8")


class ParseSnapshotResults(unittest.TestCase):
    def test_results_page_yields_all_articles_with_fields(self):
        out = parse_snapshot(fixture("results_imu.yml"))
        self.assertEqual(out["state"], "results")
        self.assertEqual(len(out["items"]), 27)
        first = out["items"][0]
        self.assertEqual(first["date"], "2025-02-26")
        self.assertEqual(first["account"], "好股研习所")
        self.assertEqual(first["title"], "芯动联科---机器人IMU芯片龙头")
        self.assertTrue(
            first["url"].startswith("http://mp.weixin.qq.com/s?__biz=MzU4Nzg5NjAyNg==")
        )
        self.assertEqual(out["items"][-1]["account"], "遠行观察")


class ParseSnapshotLoginWall(unittest.TestCase):
    def test_login_wall_page_is_reported_with_no_items(self):
        out = parse_snapshot(fixture("login_wall.yml"))
        self.assertEqual(out["state"], "login_wall")
        self.assertEqual(out["items"], [])

    def test_page_with_neither_results_nor_wall_is_empty(self):
        out = parse_snapshot("- generic [ref=e1]:\n  - main [ref=e2]\n")
        self.assertEqual(out["state"], "empty")
        self.assertEqual(out["items"], [])


if __name__ == "__main__":
    unittest.main()
