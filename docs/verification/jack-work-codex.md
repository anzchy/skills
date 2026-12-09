# jack-work on Codex CLI

Verified on macOS 27.0.1 with Codex CLI 0.174.0 and Python 3.12. The
marketplace and skill checks ran from outside the repository with a fresh
Codex configuration. The CLI discovered all five namespaced skills in the
installed jack-work 0.1.10 cache. A separate fresh configuration installed
the same version from the GitHub feature branch. The testing libraries,
Chrome and LibreOffice were the host's existing tools.

| Skill | Representative check |
| --- | --- |
| interview-notes | A real Codex session detected the two sanitized files and ended the turn for path confirmation with the memo unchanged. After confirmation it inserted two Q&A entries, retained all 744 original bytes in order, and preserved the heading-number gap. A repeat run marked all four candidates equivalent and left the file's SHA-256 unchanged. |
| jc-basic-report | 419 tests passed from the installed skill, including the HTML builder, Playwright/Chrome browser checks, DOCX export, and render comparisons. |
| expense-reimbursement | All 12 standalone test scripts passed from the installed skill, covering workbook filling, calculation, parsing and attachment handling. A travel preflight with missing attachments returned status 2, listed the required documents and produced no form. |
| mechanism-walkthrough | The installed builder regenerated the bundled example. A headless Chrome check found 3 visible SVG diagrams, 14 navigation links and no page errors. |
| word-formatting | 126 tests passed from the installed skill, including read-only audit, copy-only fixes, and LibreOffice render checks. |

The release validator and its 12 tests passed. Claude Code's static marketplace
and plugin validation also passed. No live Claude model request was used for
this migration.

## Re-run from an isolated configuration

Add the checked-out catalog or a Git market in a disposable Codex configuration.
Install `jack-work@jack-cheng-marketplace`. After installation, start the
client outside the repository and use the installed skill paths for the
following checks:

- Run the existing pytest suites for the report and Word skills with their
  documented Python dependencies. Use local Chrome and LibreOffice for render
  tests.
- Run the expense skill's `test_*.py` files as individual Python scripts.
- From the installed mechanism skill, run the bundled HTML builder against
  its example Markdown and inspect the result in Chrome.
- On a scratch copy of the interview fixture, invoke
  `$jack-work:interview-notes`, record the original memo before confirming
  paths, and compare bytes after the write and after a repeat run.
