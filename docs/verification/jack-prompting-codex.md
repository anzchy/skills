# jack-prompting dual-marketplace verification

Scope: [spec #41](https://github.com/anzchy/skills/issues/41), with installation
[#42](https://github.com/anzchy/skills/issues/42), upgrade
[#43](https://github.com/anzchy/skills/issues/43), and release validation
[#44](https://github.com/anzchy/skills/issues/44).

Tested on 2026-12-09 with macOS 27.0.1 (26A434), Codex CLI 0.174.0, and
Claude Code CLI 2.1.333. The CLI sessions ran from an empty directory outside
the source checkout. Each client's plugin installation used an isolated
configuration with no preinstalled copy of `iyow`.

## Install and invoke

Before the pilot, Codex CLI 0.174.0 read the Claude marketplace on the
repository's default branch. It listed all four Claude entries and could
install `jack-prompting` 0.1.6 through that compatibility path. The pilot
provides a dedicated Codex catalog with only the verified plugin and an
explicit-invocation policy for `iyow`.

| Check | Observed result |
| --- | --- |
| Codex install from the local checkout | The market listed exactly `jack-prompting@jack-cheng-marketplace`. Installation reported version 0.1.7. |
| Codex install from a Git market | A separate configuration installed version 0.1.7 from a bare Git repository served on loopback. The CLI identified the source as Git. |
| Codex explicit invocation | A fresh CLI session expanded `jack-prompting:iyow` from the installed 0.1.7 plugin cache. With a synthetic receipt-sorting prompt, it restated the goal and the month-end reconciliation problem. |
| Codex skill picker | A clean install from the GitHub PR branch listed `iyow (jack-prompting)` in the `$` picker. Selecting it inserted `$jack-prompting:iyow`, expanded the installed 0.1.7 skill, and returned a restatement in the interactive CLI. |
| Codex ordinary request | A separate fresh session gave two practical sorting and reconciliation steps. Its session record contained no `iyow` expansion. |
| Claude Code install and slash command | A clean CLI configuration installed version 0.1.7 through the Git market. The CLI registered `/jack-prompting:iyow`. The runtime probe below verifies command expansion. |

The Claude Code runtime probe used the installed plugin and the actual
`claude -p` CLI with a loopback Anthropic-compatible test endpoint. The
recorded request included the namespaced command, the one-sentence `iyow`
workflow instruction, and the supplied prompt. The CLI completed the turn with the
endpoint's canned response. The configured upstream returned HTTP 429 on the
initial live attempt, a retry after the reported cooldown, and an alternate
model on the same route. Real upstream delivery remains pending.

## Update in place

The same Git market served 0.1.7 (skill 0.1.1, fixture commit `3bc95a0`)
and then 0.1.8 (skill 0.1.2, fixture commit `4b98878`). The newer version was a disposable upgrade fixture. Its sole
workflow change instructed the skill to begin its response with
`IYOW-UPGRADE-018`, which was absent from the original version and the
test prompts.

1. Install 0.1.7 once with `codex plugin add jack-prompting@jack-cheng-marketplace`.
   Verify that its explicit invocation in a new session outside the checkout
   returns a restatement without the fixture marker.
2. Publish the second fixture commit to the same isolated Git source.
3. Run `codex plugin marketplace upgrade jack-cheng-marketplace --json` in
   the same configuration. The command reported no errors.
   `codex plugin list --marketplace jack-cheng-marketplace --json` showed
   0.1.8 installed and enabled. No second install was run.
4. In a fresh session outside the checkout, invoke `$jack-prompting:iyow` with
   the same input. The session expanded the skill from the 0.1.8 plugin cache
   and the response began with `IYOW-UPGRADE-018`. A new session with a
   comparable ordinary request emitted neither a skill expansion nor the
   marker.

To reproduce, use a temporary Git repository and an isolated Codex
configuration. Serve the Git repository from the same URL for both versions,
keep the plugin and marketplace IDs stable, and bump the mirrored plugin
versions in the second commit. Record the installed skill paths in both
sessions and the output marker in the second.

## Release validation

From the repository root:

```bash
claude plugin validate .
claude plugin validate ./plugins/jack-prompting
python3 scripts/validate_marketplaces.py
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

Both Claude validations exited zero. The plugin validation reported an
optional icon warning. The release validator accepted the repository and
ignored the three Claude-only plugins in the dual-marketplace comparison.
The CLI tests covered a wrong market ID, a wrong or missing plugin ID, a
wrong marketplace path, a version mismatch in each mirror, a separate
skill directory, and a missing or unexpected skill. Each invalid input
returned exit status 1 with a specific diagnostic. The release workflow runs
this same validator before committing version changes and checks the exact
published commit before tagging and pushing. Two tests ran the release skill's
pre-tag command with a working tree that disagreed with HEAD. An invalid
committed version could not be tagged even after the working tree had been
fixed. A valid commit was tagged even with a broken version in the working tree.
