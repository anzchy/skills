import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "scripts"))
from yb_search import StateStore  # noqa: E402


class StateStoreTests(unittest.TestCase):
    def test_no_state_file_means_no_reuse(self):
        with tempfile.TemporaryDirectory() as d:
            store = StateStore(Path(d))
            self.assertFalse(store.has_state())

    def test_existing_nonempty_state_file_is_reusable(self):
        with tempfile.TemporaryDirectory() as d:
            store = StateStore(Path(d))
            store.path.write_text('{"cookies": []}', encoding="utf-8")
            self.assertTrue(store.has_state())

    def test_empty_state_file_is_not_reusable(self):
        with tempfile.TemporaryDirectory() as d:
            store = StateStore(Path(d))
            store.path.write_text("", encoding="utf-8")
            self.assertFalse(store.has_state())

    def test_discard_removes_a_stale_state_file(self):
        with tempfile.TemporaryDirectory() as d:
            store = StateStore(Path(d))
            store.path.write_text('{"cookies": []}', encoding="utf-8")
            store.discard()
            self.assertFalse(store.has_state())

    def test_default_home_honours_env_override(self):
        with tempfile.TemporaryDirectory() as d:
            os.environ["YB_SEARCH_HOME"] = d
            try:
                store = StateStore()
            finally:
                del os.environ["YB_SEARCH_HOME"]
            self.assertEqual(store.path.parent, Path(d))

    def test_default_home_is_outside_any_repo(self):
        store = StateStore()
        self.assertEqual(store.path.name, "state.json")
        self.assertIn(".cache", store.path.parts)


if __name__ == "__main__":
    unittest.main()
