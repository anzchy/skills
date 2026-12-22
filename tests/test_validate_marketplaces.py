"""Exercise the release validator through its command-line entry point."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = ROOT / "scripts/validate_marketplaces.py"
CLAUDE_MARKETPLACE = ".claude-plugin/marketplace.json"
CODEX_MARKETPLACE = ".agents/plugins/marketplace.json"
CLAUDE_MANIFEST = "plugins/jack-prompting/.claude-plugin/plugin.json"
CODEX_MANIFEST = "plugins/jack-prompting/.codex-plugin/plugin.json"
RELEASE_SKILL = ROOT / ".claude/skills/marketplace-release/SKILL.md"
SKILL = "plugins/jack-prompting/skills/iyow/SKILL.md"


class MarketplaceValidation(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.fixture = Path(temporary.name)
        catalog = json.loads((ROOT / CODEX_MARKETPLACE).read_text(encoding="utf-8"))
        for entry in catalog["plugins"]:
            location = entry["source"]["path"]
            shutil.copytree(ROOT / location, self.fixture / location)
        for relative in (CLAUDE_MARKETPLACE, CODEX_MARKETPLACE):
            destination = self.fixture / relative
            destination.parent.mkdir(parents=True)
            shutil.copy(ROOT / relative, destination)

    def run_validator(self):
        return subprocess.run(
            [sys.executable, str(VALIDATOR), "--root", str(self.fixture)],
            capture_output=True, text=True, check=False,
        )

    def edit_json(self, relative, edit):
        path = self.fixture / relative
        data = json.loads(path.read_text(encoding="utf-8"))
        edit(data)
        path.write_text(json.dumps(data), encoding="utf-8")

    def assert_rejected(self, diagnostic):
        result = self.run_validator()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(diagnostic, result.stderr)

    def test_current_pilot_ignores_claude_only_plugins(self):
        result = self.run_validator()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("passed for: jack-prompting, jack-work", result.stdout)

    def test_rejects_wrong_plugin_id(self):
        self.edit_json(CODEX_MANIFEST, lambda doc: doc.update(name="different"))
        self.assert_rejected("Codex manifest plugin ID")

    def test_rejects_wrong_marketplace_id(self):
        self.edit_json(CODEX_MARKETPLACE, lambda doc: doc.update(name="different"))
        self.assert_rejected("Codex marketplace ID")

    def test_rejects_missing_pilot(self):
        self.edit_json(CODEX_MARKETPLACE, lambda doc: doc.update(plugins=[]))
        self.assert_rejected("plugin ID is missing from the Codex marketplace")

    def test_rejects_wrong_market_source(self):
        self.edit_json(
            CODEX_MARKETPLACE,
            lambda doc: doc["plugins"][0]["source"].update(path="./plugins/jack-work"),
        )
        self.assert_rejected("Codex marketplace source")

    def test_rejects_each_version_mirror_mismatch(self):
        for manifest, label in (
            (CODEX_MANIFEST, "Codex manifest"),
            (CLAUDE_MARKETPLACE, "Claude marketplace"),
            (CODEX_MARKETPLACE, "Codex marketplace"),
        ):
            with self.subTest(label=label):
                if manifest == CODEX_MANIFEST:
                    self.edit_json(manifest, lambda doc: doc.update(version="0.0.0"))
                else:
                    self.edit_json(
                        manifest,
                        lambda doc: next(
                            entry for entry in doc["plugins"] if entry["name"] == "jack-prompting"
                        ).update(version="0.0.0"),
                    )
                self.assert_rejected(f"{label} version '0.0.0'")
                shutil.copy(ROOT / manifest, self.fixture / manifest)

    def test_rejects_missing_skill(self):
        (self.fixture / SKILL).unlink()
        self.assert_rejected("skill list mismatch (expected four-questions, iyow; found four-questions)")

    def test_rejects_unexpected_skill(self):
        path = self.fixture / "plugins/jack-prompting/skills/extra/SKILL.md"
        path.parent.mkdir()
        path.write_text("---\nname: extra\ndescription: Unexpected skill\n---\n")
        self.assert_rejected("skill list mismatch (expected four-questions, iyow; found extra, four-questions, iyow)")

    def tag_fixture(self, *, invalid_commit):
        (self.fixture / "scripts").mkdir()
        shutil.copy(VALIDATOR, self.fixture / "scripts")
        git = ["git", "-C", str(self.fixture)]
        subprocess.run(git + ["init", "--quiet"], check=True)
        original = (self.fixture / CODEX_MARKETPLACE).read_text()
        if invalid_commit:
            self.edit_json(CODEX_MARKETPLACE, lambda doc: doc["plugins"][0].update(version="9.9.9"))
        subprocess.run(git + ["add", "."], check=True)
        identity = ["-c", "user.name=Release test", "-c", "user.email=test@example.invalid"]
        subprocess.run(
            git + identity + ["-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "fixture"],
            check=True,
        )
        if invalid_commit:
            (self.fixture / CODEX_MARKETPLACE).write_text(original)
        else:
            self.edit_json(CODEX_MARKETPLACE, lambda doc: doc["plugins"][0].update(version="9.9.9"))
        step = RELEASE_SKILL.read_text().split("**Step 6a", 1)[1].split("**Step 6b", 1)[0]
        command = step.split("```bash", 1)[1].split("```", 1)[0].strip()
        result = subprocess.run(
            ["/bin/sh", "-c", command.replace("<version>", "v1.0.0")], cwd=self.fixture,
            capture_output=True, text=True, check=False,
        )
        tags = subprocess.check_output(git + ["tag", "--list"], text=True).splitlines()
        return result, tags

    def test_release_tag_rejects_invalid_commit_even_if_working_copy_passes(self):
        result, tags = self.tag_fixture(invalid_commit=True)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("Codex marketplace version '9.9.9'", result.stderr)
        self.assertEqual(tags, [])

    def test_release_tag_uses_valid_commit_even_if_working_copy_fails(self):
        result, tags = self.tag_fixture(invalid_commit=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Marketplace validation passed", result.stdout)
        self.assertEqual(tags, ["v1.0.0"])

    def test_committed_check_includes_files_marked_export_ignore(self):
        relative = Path("plugins/jack-prompting/skills/extra/SKILL.md")
        path = self.fixture / relative
        path.parent.mkdir()
        path.write_text("---\nname: extra\ndescription: Unexpected skill\n---\n")
        (self.fixture / ".gitattributes").write_text(f"{relative} export-ignore\n")
        result, tags = self.tag_fixture(invalid_commit=False)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("skill list mismatch (expected four-questions, iyow; found extra, four-questions, iyow)", result.stderr)
        self.assertEqual(tags, [])

    def test_rejects_a_separate_skill_directory(self):
        self.edit_json(CODEX_MANIFEST, lambda doc: doc.update(skills="./other-skills/"))
        self.assert_rejected("manifests must share the default skills/ directory")


if __name__ == "__main__":
    unittest.main()
