#!/usr/bin/env python3
"""Check the shared release contract for plugins listed in the Codex marketplace."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory


EXPECTED_SKILLS = {
    "jack-prompting": {"4q", "iyow"},
    "jack-work": {
        "expense-reimbursement",
        "interview-notes",
        "jc-basic-report",
        "mechanism-walkthrough",
        "word-formatting",
    },
    "writing-truth": {"dissect-author-mind", "logic-template-lens", "rhetoric-lens"},
}
CLAUDE_MARKETPLACE = ".claude-plugin/marketplace.json"
CODEX_MARKETPLACE = ".agents/plugins/marketplace.json"
PATCH_VERSION = re.compile(r"\d+\.\d+\.\d+\Z")
SKILL_NAME = re.compile(r"""^name:[ \t]*(?P<quote>["']?)(?P<name>[a-z0-9-]+)(?P=quote)[ \t]*$""", re.MULTILINE)
SKILL_DESCRIPTION = re.compile(r"^description:[ \t]*\S", re.MULTILINE)


def read_object(path, errors):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("expected a JSON object")
        return data
    except (OSError, ValueError) as exc:
        errors.append(f"{path}: {exc}")
        return {}


def catalog_entries(catalog, path, errors):
    entries = {}
    plugins = catalog.get("plugins")
    if not isinstance(plugins, list):
        errors.append(f"{path}: plugins must be a list")
        return entries
    for entry in plugins:
        name = entry.get("name") if isinstance(entry, dict) else None
        if not isinstance(name, str) or not name or name in entries:
            errors.append(f"{path}: invalid or duplicate plugin ID {name!r}")
        else:
            entries[name] = entry
    return entries


def skill_names(directory, errors):
    names = set()
    for path in sorted(directory.rglob("SKILL.md")):
        try:
            parts = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeError) as exc:
            errors.append(f"{path}: {exc}")
            continue
        if not parts or parts[0] != "---" or "---" not in parts[1:]:
            errors.append(f"{path}: missing skill frontmatter")
            continue
        frontmatter = "\n".join(parts[1:parts.index("---", 1)])
        match = SKILL_NAME.search(frontmatter)
        if not match or not SKILL_DESCRIPTION.search(frontmatter):
            errors.append(f"{path}: skill requires a name and description")
            continue
        name = match["name"]
        if name in names or name != path.parent.name:
            errors.append(f"{path}: duplicate skill name or directory mismatch for {name!r}")
        names.add(name)
    return names


def check_plugin(root, name, codex_entry, claude_entry, errors):
    location = f"./plugins/{name}"
    codex_source = codex_entry.get("source")
    if not isinstance(codex_source, dict) or (
        codex_source.get("source"), codex_source.get("path")
    ) != ("local", location):
        errors.append(f"{name}: Codex marketplace source must be local at {location}")
    if claude_entry is None:
        errors.append(f"{name}: plugin ID is missing from the Claude marketplace")
        claude_entry = {}
    elif claude_entry.get("source") != location:
        errors.append(f"{name}: Claude marketplace source must be {location}")

    plugin = root / location
    claude = read_object(plugin / ".claude-plugin/plugin.json", errors)
    codex = read_object(plugin / ".codex-plugin/plugin.json", errors)
    for label, manifest in (("Claude", claude), ("Codex", codex)):
        if manifest.get("name") != name:
            errors.append(f"{name}: {label} manifest plugin ID is {manifest.get('name')!r}")

    version = claude.get("version")
    if not isinstance(version, str) or not PATCH_VERSION.fullmatch(version):
        errors.append(f"{name}: Claude manifest must declare a numeric major.minor.patch version")
    for label, entry in (
        ("Codex manifest", codex),
        ("Claude marketplace", claude_entry),
        ("Codex marketplace", codex_entry),
    ):
        if entry.get("version") != version:
            errors.append(
                f"{name}: {label} version {entry.get('version')!r} "
                f"must match the Claude manifest version {version!r}"
            )

    if codex.get("skills") != "./skills/" or "skills" in claude:
        errors.append(f"{name}: manifests must share the default skills/ directory")
    actual = skill_names(plugin / "skills", errors)
    expected = EXPECTED_SKILLS[name]
    if actual != expected:
        errors.append(
            f"{name}: skill list mismatch (expected {', '.join(sorted(expected))}; "
            f"found {', '.join(sorted(actual)) or 'none'})"
        )


def validate(root):
    errors = []
    claude = read_object(root / CLAUDE_MARKETPLACE, errors)
    codex = read_object(root / CODEX_MARKETPLACE, errors)
    if not isinstance(claude.get("name"), str) or claude["name"] != codex.get("name"):
        errors.append("Codex marketplace ID must match the Claude marketplace ID")

    claude_entries = catalog_entries(claude, CLAUDE_MARKETPLACE, errors)
    codex_entries = catalog_entries(codex, CODEX_MARKETPLACE, errors)
    for name in sorted(EXPECTED_SKILLS.keys() - codex_entries.keys()):
        errors.append(f"{name}: plugin ID is missing from the Codex marketplace")
    for name, entry in sorted(codex_entries.items()):
        if name not in EXPECTED_SKILLS:
            errors.append(f"{name}: Codex marketplace plugin ID has no expected skill list")
            continue
        check_plugin(root, name, entry, claude_entries.get(name), errors)
    return errors


def validate_revision(root, revision):
    try:
        commit = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "--verify", "--end-of-options",
             f"{revision}^{{commit}}"],
            text=True, stderr=subprocess.PIPE,
        ).strip()
        with TemporaryDirectory() as temporary:
            snapshot = Path(temporary) / "tree"
            snapshot.mkdir()
            env = {
                **os.environ,
                "GIT_INDEX_FILE": str(Path(temporary) / "index"),
                "GIT_ATTR_SOURCE": commit,
            }
            git = ["git", "-C", str(root), f"--work-tree={snapshot}"]
            subprocess.run(git + ["read-tree", commit], env=env, check=True, capture_output=True)
            subprocess.run(
                git + ["checkout-index", "--all", f"--prefix={snapshot}/"],
                env=env, check=True, capture_output=True,
            )
            return validate(snapshot)
    except subprocess.CalledProcessError as exc:
        diagnostic = exc.stderr
        if isinstance(diagnostic, bytes):
            diagnostic = diagnostic.decode(errors="replace")
        return [f"Cannot inspect release commit {revision}: {diagnostic.strip()}"]
    except OSError as exc:
        return [f"Cannot inspect release commit {revision}: {exc}"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[1],
        help="Repository root (defaults to the repository containing this script).",
    )
    parser.add_argument("--revision", help="Check a Git commit instead of the working tree.")
    args = parser.parse_args()
    errors = validate_revision(args.root, args.revision) if args.revision else validate(args.root)
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1
    print("Marketplace validation passed for: " + ", ".join(sorted(EXPECTED_SKILLS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
