# Changelog

All notable changes to this project are documented here.
Format based on [Keep a Changelog](https://keepachangelog.com/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Add `writing-truth` 0.1.2 to the Codex marketplace. All three skills share the existing writing workflows, and the part-of-speech annotator generates standalone HTML in Codex.
- Add `jack-work` 0.1.10 to the Codex CLI marketplace with shared skills, portable script paths, and interview confirmation on both clients.
- Add the Codex CLI marketplace entry for `jack-prompting` 0.1.7, with shared `iyow` behavior, explicit invocation, and macOS installation instructions. (#42)
- Verify in-place marketplace updates from one Git source across two test versions. (#43)
- Validate dual-marketplace plugin IDs, source paths, versions, and skill lists before release. (#44)

## [0.2.19] - 2026-12-21

### Added

- **jack-prompting 0.1.8 · 4q 0.1.0** thinks a matter through with four questions: 是什么 / 怎么样 / 为什么 / 怎么办. The second question is split into labelled 【事实】 and 【观点】, and unchecked facts are marked 【事实·待核实】.
- Scenario rules cover news reading, current-affairs discussion, research, reporting to a manager and nonviolent communication. Anything else gets the general four-question analysis.
- Runs only when invoked: `/jack-prompting:4q` in Claude Code, `$jack-prompting:4q` in Codex. Installation and invocation were checked in Codex CLI 0.179.0; answer quality on OpenAI models has not been tested. ([#51](https://github.com/anzchy/skills/pull/51))

---

## [0.2.18] - 2026-12-13

### Added

- **jack-work 0.1.11 · jc-basic-report 0.1.7** derives measurable technical indicators from customer tasks and failure modes. Reports now assess early-stage competitors’ research, engineering and commercial progress separately and identify evidence that could overturn a BP claim.
- Cite investor podcast episodes in Appendix B with speaker roles, affiliations, source links and timestamps or transcript locations. HTML and Word reports distinguish investor statements, interview questions and episode summaries.
- A humanoid robotics example pairs fictional company data with two real podcast episodes to illustrate how to test competing explanations and prioritize founder interview questions. ([#49](https://github.com/anzchy/skills/issues/49), [#50](https://github.com/anzchy/skills/pull/50))

---

## [0.2.17] - 2026-12-09

### Added

- **jack-prompting 0.1.7** is available through the Codex marketplace with explicit `iyow` invocation, interactive selection and a verified in-place test upgrade. (#45)
- **jack-work 0.1.10** is available through the Codex marketplace with all five shared skills. Interview notes keep the confirmation step and preserve existing text during repeat runs. (#46)

### Changed

- Validate marketplace IDs, paths, versions and skill lists against the actual release commit before publishing. (#44)

---

## [0.2.16] - 2026-12-04

### Added
- **jack-work 0.1.9 — `mechanism-walkthrough` 0.1.0: explain how a system or one of its parts works** (#37). Traces what flows through the system and the role of the part the reader cares about, and surfaces what a newcomer would not know to ask. Invoke as `/jack-work:mechanism-walkthrough`.
  - Seven stages: orient, gather evidence, trace the flows, find the key relation, place the component and classify the variables, stress the edges, harvest / check / deliver.
  - Three reader tiers (beginner, investor or customer, engineer) set length, vocabulary, diagrams and how much evidence shows in the text. The claim ledger moves to an appendix; the text carries plain caveats and a light origin marker (实测 / 厂商自述 / 推算 / 示意).
  - `templates/` holds a finished example (how a GPU and an LPU split prefill and decode) as Markdown and as one self-contained HTML page, plus `build_html.py` to regenerate the page from the Markdown. `references/` holds the plain-language vocabulary, related concepts, test scenarios and the worked example the method came from.
  - Not tested with real readers yet; `references/testing.md` lists the scenarios to run.

### Documentation
- The root README tables and the jack-work README, `plugin.json` and `marketplace.json` descriptions and keywords list the new skill.

---

## [0.2.15] - 2026-12-04

### Added
- **jack-work 0.1.8 — `word-formatting` 0.1.0: audit and fix the Chinese typesetting of a Word (.docx) file** (#35, #36). Follows 公文 conventions (GB/T 9704-2012 layout, GB/T 15834 punctuation, GB/T 15835 numbers). Report first, then a copy, then a render:
  - `audit_docx.py` is read-only and lists findings, marking which are auto-fixable.
  - `fix_docx.py` writes the fixes to a copy with a change log. It never overwrites the input (not through a hard link or symlink either), copies every other package part byte for byte, and leaves tracked changes, fields, content controls, the table of contents and signed packages alone. Opt-in: `--text` (spaces inside date and quantity phrases), `--indent-missing`. `--track` writes the fixes as Word format revisions so you can accept or reject them one by one in the Review pane.
  - `render_check.py` renders with LibreOffice and measures the first-line indent in characters, the page count and each page's orientation.
  - What it fixes: a first-line indent of exactly two characters of the paragraph's own font size (a `firstLine=480` indent on 16pt text is 1.5 characters, not 2), the body's fixed line spacing leaking into table cells and picture paragraphs, table header repeat and rows that must not split, caption binding. What it only reports: table width and font size, caption size and position, spacer paragraphs, page margins, and spaces / ranges / punctuation around numbers. See the skill's `README.md` for the full list and for what it does not cover (fonts, heading numbering, headers and footers, the table of contents).
  - 126 tests on synthetic documents. Only LibreOffice renders were checked; nothing was confirmed in Word or WPS, in particular how Word shows the table-row revisions that `--track` writes.

### Changed
- `main` now carries the v0.2.14 version bump and changelog entry. v0.2.14 was published from its release branch, but that release PR (#34) was never merged and had come to conflict with `main`; this release merges that branch, so the v0.2.14 tag is reachable from `main`.

---

## [0.2.14] - 2026-12-01

### Added
- **jack-work 0.1.7 — `jc-basic-report` 0.1.6: 赛道定位 (track positioning)** (closes #27). The industry part now answers which link of the chain a company is stuck at, whether anyone at home or abroad has broken through, who leads, how big the gap is and how big the import-substitution space is (outline V 0.0.4).
  - 3.7 carries the chain facts: every node gets a domestic and a foreign status on one four-tier scale (已量产供货 / 已送样/验证中 / 已披露研发 / 公开证据不足) with an as-of month. "Not found" is never written as "not broken through".
  - Chapter 4 becomes 4.1 track position, 4.2 market and substitution space (two layers, formula chain, no mixed scopes), 4.3 candidate pool (domestic and foreign, no cap, inclusion criteria and search trail), 4.4 Top 10 (ranked from the full pool, no weighted score, an unranked benchmark list when share data is missing), 4.5 gap comparison (same conditions only), 4.6 judgement.
  - `scripts/track_check.py`, run by the build, checks the structured tables row by row: every row has a source number or a `[DATA NEEDED]`; "mass production" needs a first-hand source; ranks keep ties; the same metric under different conditions must say 不可比; a change of scope or level needs a 换算; every gap has an interview question. Reports without these tables build as before.
  - Status tags keep their text in Word (named character styles) and are legible in all three themes and in print.
  - New sample `sample-track-position` (the same fictional company) with real vendors and pages. Its sources were checked against the live pages by script: 23 of 25 sources verified and 56 of 70 quotes found; anything not found is not used.

### Fixed
- **Correction to the v0.2.13 `sample-product-form` sample: it said more about ADI's ADAR1000 than its product page does.** The sample described it as "6 位移相、6 位增益调节、LGA 封装" and pointed at a block diagram; none of that is on the cited page, which gives 8–16 GHz, 4 channels, a 360° phase range, 2.8° phase resolution (about 7 bits, not 6), a ≥31 dB gain range and ≤0.5 dB gain resolution. The sample, its research record and its evidence list now say only what the page says. The Qorvo video claims in that sample were not touched; they come from subtitles that were not machine-checked.
- **`jc-basic-report`: a sentence-long `[DATA NEEDED]` inside a table cell no longer widens the table past the page.** It wraps now (the `nowrap` rule added in 0.2.13 was the cause).
- **`jc-basic-report` Word export: tables that carry `data-kind` are laid out like any other data table** instead of as an unknown kind.

---

## [0.2.13] - 2026-12-01

### Added
- **jack-work 0.1.6 — `jc-basic-report` 0.1.5: 「产品形态与工艺流程」and appendix C 「直观认知资源」** (closes #26).
  - 3.1 is expanded in place (outline V 0.0.3): the figure and a same-source table say what the product looks like, where it sits in the system or line, and what it works with. Diagram rules: list nodes first, solid = disclosed for the target, dashed = industry-typical, redraw rather than embed.
  - New appendix C lists videos and creators, scholars and their works, and process figures and official material (prospectuses, patents, manuals). Every entry is verified, fail-closed: only entries whose identity and purpose both have evidence are written, and a category may honestly have none.
  - `scripts/verify_resources.py` checks identity over the network (YouTube, Bilibili, Crossref, web pages, PDFs) and records an accountable review (who, when, which excerpt) for the purpose. It cannot judge whether the content supports the recommendation; it only requires a named reviewer.
  - The build requires a passing `evidence.json` when the report has appendix C, and checks the report against it row by row (the real link target, the source number, the matching appendix B entry). Reports without appendix C build as before.
  - New sample `sample-product-form` (a fictional company on the 幅相控制芯片 track) with real, verified resources and the full candidate run.

### Fixed
- **`jc-basic-report`: long `[DATA NEEDED]` markers were clipped at the page edge.** They now wrap in running text and stay on one line in table cells.
- **`jc-basic-report` tests: header and footer assertions are no longer hard-coded to one company**, so `--report` works for any report.

### Changed
- The verifier was hardened after an independent Codex audit and real runs: outbound requests only go to public hosts, login pages are rejected even when title and keywords match, multi-author papers and PDF prospectuses are handled, rate limits and timeouts are retried, and proxy fake-IP environments work.

---

## [0.2.12] - 2026-11-30

### Fixed
- **jack-work 0.1.5 — `jc-basic-report` 0.1.4: no blank Sheet after a page break; wide pictures scale instead of clipping** (#25). A forced page break no longer leaves an empty Sheet, and a picture wider than the Sheet is scaled down to fit rather than cut off.

### Changed
- Tests: the 沐曦 sample is enriched with more charts and content, and a new `sample-edge` fixture covers the extreme cases (long labels, wide pictures) (#23).

---

## [0.2.11] - 2026-11-26

### Added
- **jack-work 0.1.4 — `jc-basic-report` 0.1.3: themes, A4 pages and page numbers** (closes #11–#21).
  - Three switchable themes (white, black, beige) from a control at the top of the sidebar; the choice is remembered, and chart colours follow the theme.
  - The body is laid out as strict A4 Sheets with a header and a centred "第 X 页 共 Y 页" footer (the first Sheet has no header but counts as page 1). Blocks are never split across Sheets; a table taller than a Sheet gets its own Sheet and a warning, so split long tables yourself.
  - The sidebar TOC shows each section's page number and still jumps on click.
  - Printing and PDF always use the Print palette (white by default), one Sheet per page, whatever theme is on screen.
  - docx export now has a first-page-different header and centred `PAGE`/`NUMPAGES` footer fields, with the page colour taken from the Print palette.
  - One settings file for all of it: defaults ship with the skill, a `settings.json` beside the report overrides any key, and the build fails with every reason listed if it is invalid.
- **jack-work 0.1.4 — `expense-reimbursement`:** refreshed official templates and form/pre-check scripts, plus new scripts to scan reimbursement materials, render ticket PDFs, insert ticket screenshots and extract the weekly plan.

### Fixed
- **`jc-basic-report`: annotations no longer drift onto the wrong text.** Saved or imported highlights are re-anchored by their quote; ones whose quote is gone are listed as 「未定位」 instead of being painted over unrelated text, and are still exported. If pagination ever fails, the report falls back to continuous scroll instead of leaving a dead sidebar.

### Changed
- Docs: added a `CONTEXT.md` glossary and ADR 0001 (why a block paginator, not paged.js) for `jc-basic-report`; the project `CLAUDE.md` now pins implementer subagents to Opus for `/mattpocock-skills:implement-spec`.
- `expense-reimbursement` has no `version:` frontmatter, so no skill-level version changed for it; the `jack-work` plugin version (0.1.4) carries this release to users.

---

## [0.2.10] - 2026-11-22

### Added
- **course-exporter 0.1.1 — `xvast-subtitle-capture` 0.0.1.** Captures an authorized Xvast video's full burned-in subtitles and PPT slides into one Markdown with one screenshot per logical slide followed by its original subtitle text (images flat in `assets/`). Capture uses the bundled Swift tool `xvast-capture` (macOS Accessibility to read and drive the player, plus `screencapture -l` for raw window frames); a Python pipeline handles slide-change detection, clean-frame selection, Vision/PaddleOCR/Baidu OCR, cue review sheets, segment merging and crop audits, with a pytest suite. Not for one-off screenshots, subtitle summaries or bypassing DRM.

### Changed
- **Plugin `songy-course-exporter` renamed to `course-exporter`** (directory `plugins/course-exporter/`). It now holds both `songy-course-exporter` (unchanged) and `xvast-subtitle-capture`. If you installed the old plugin, switch: `/plugin uninstall songy-course-exporter@jack-cheng-marketplace` then `/plugin install course-exporter@jack-cheng-marketplace`.

---

## [0.2.9] - 2026-11-21

### Fixed
- **jack-work 0.1.3 — `jc-basic-report` 0.1.2: docx export pictures.** Body styles (`Normal`, `Body Text`, `First Paragraph`, `Compact`) now use an *at least* 15pt line instead of *exactly* 15pt. In Word, text keeps its 15pt line, and a picture a reader pastes into the docx (Word inserts pictures inline) now shows in full instead of being cropped to a 15pt strip. The cropping is what pushed readers to floating pictures, which drift away from their text when it is edited. `build.py` now embeds local `<img>` files as data URIs, so the built report is truly one file; before, a relative `<img>` was dropped from the docx and `build_docx.py` aborted with "table count mismatch". The sample fixture gains three `<img>` figures (relative PNG, data URI, tall JPG), with tests for embedding, inline in-order pictures, the line rule and a LibreOffice render of a pasted picture. The `html_pages` test fixture now blocks the CDN web font, as the other browser tests do, so `test_page_count_tracks_the_html` no longer times out (closes #6).

---

## [0.2.8] - 2026-11-19

### Added
- **jack-work 0.1.2 — `jc-basic-report` 0.1.1: docx export.** `scripts/docx/` converts a built report HTML into an editable docx with pandoc + python-docx, styled from `report.css` (TsangerJinKai02 body at a fixed 15pt line, compact tables at 11.2pt that never split across pages, centred captions, a flush-right rating badge, side-by-side `.two-col` charts). Ships `render.py` (LibreOffice with a `fonts.conf` so CJK text survives headless rendering) and `compare.py` (page-by-page HTML vs docx sheets). New tests cover the docx and its rendering; the sample fixture gains a `.two-col` block with a 2023–2025 revenue chart. Docs in `references/docx.md` (closes #4).

---

## [0.2.7] - 2026-11-19

### Removed
- **Plugins `jack-engineering`, `jack-git` and `jack-html-preview` retired** — removed from the repo and the marketplace. Uninstall with `/plugin uninstall <name>@jack-cheng-marketplace`. `writing-truth`'s `dissect-author-mind` already falls back to writing the HTML directly when `jack-html-preview` is absent.
- **jack-prompting: `jack-ask`, `jack-loop-prompt`, `jack-meta-think` and `jack-prompt-master` retired.**

### Added
- **jack-prompting 0.1.6 — `iyow` 0.1.0.** User-invoked skill that restates the user's goal and the problem behind it in its own words before work starts; now the plugin's only skill.
- **jack-work 0.1.1 — `jc-basic-report` 0.1.0.** Builds a VC basic-information report as one self-contained HTML from a BP: Kami-derived design, JSON chart specs, sidebar TOC, highlight/underline/note annotations, a build script that blocks on unfilled placeholders and lists data gaps, and a Playwright test suite with a listed-company sample fixture.
- **jack-work 0.1.1 — `expense-reimbursement` 0.1.0.** Receipts → filled reimbursement forms (市内交通 / 出差 / 招待) with preflight, calculators and rule checks. Templates are de-identified (no company name, author metadata or sample personal data).

---

## [0.2.6] - 2026-08-25

### Changed
- **jack-prompt-master 0.1.4 — faster startup.** Removed the Phase 0 "Agent tool probe" (the pre-flight subagent that replied `ok` before every run); if the Agent tool is unavailable, the Round 2 grill now fails loudly instead. `jack-prompting` plugin 0.1.4 → 0.1.5.
- **Trigger-first skill descriptions.** Rewrote the `description` frontmatter of `jack-meta-think` (0.2.1), `jack-html-preview` (0.1.1), `jack-audit-fable` and `jack-review-plan-fable` to lead with when-to-use triggers so auto-invocation matches more reliably. `jack-engineering` plugin 0.1.0 → 0.1.1, `jack-html-preview` plugin 0.1.0 → 0.1.1.

---

## [0.2.5] - 2026-08-23

### Added
- **jack-work plugin 0.1.0 — `interview-notes`.** New plugin for knowledge-work output: incrementally syncs raw interview transcripts into one consolidated Q&A memo, strictly additively (never rewrites existing entries). Ships a Chinese profile (`references/profile-zh.md`) and zh fixtures under `docs/fixtures/interview-notes/`. Install with `/plugin install jack-work@jack-cheng-marketplace`.

### Changed
- **jack-prompt-master 0.1.3 — self-contained.** Phase 2 intent extraction no longer invokes the user-scope `~/.claude/skills/prompt-master` skill; the 9-dimension intent table now ships inside the plugin as `references/intent-dimensions.md`, so the skill works wherever the `jack-prompting` plugin is installed. `jack-prompting` plugin 0.1.2 → 0.1.3.
- `.gitignore` now excludes `.prompts/` run checkpoints and nlpm history.

---

## [0.2.4] - 2026-08-23

### Added
- **jack-prompt-master 0.1.2 — task classification, reconnaissance and an interview gate.** Phase 2 now classifies the draft as *implementation* (7 rubric criteria) or *diagnosis* (9 criteria), runs bounded project-local reconnaissance on the paths the draft names, and opens a decision-impact-gated interview (`JPM_INTERVIEW=ask|auto`) only when an answer would change the prompt.
- Reference material under `docs/references/`: the 和菜头 article on directing AI repair work, and a comparison of its questioning approach against Claude Code prompt best practices. Plan notes for the jack-loop-prompt refinement under `docs/plans/`.

### Changed
- jack-prompt-master Round 1 enforces a hard **provenance rule** — no invented defaults; every concrete fact in the rewritten prompt must be one the recon step observed.
- jack-prompt-master Round 2 adds an **intent gate** (`intent_drift`), and the `jq` envelope check is parametrised on the criterion count so it works for both task classes.
- Rubric reworked: `provenance` replaces `role_clarity`; `timeline_repro` and `ruled_out` apply to diagnosis prompts; `verifiability` now requires an actually-observed test command.
- jack-prompting plugin 0.1.2 — bump so `/plugin update` delivers the new jack-prompt-master.

### Documentation
- The jack-prompting plugin description, its README skill blurb, and jack-meta-think's two cross-references all described jack-prompt-master as a "tournament" with parallel Claude + Codex candidates. They now describe the two-round self-refinement flow with the optional Codex round.

---

## [0.2.3] - 2026-08-23

### Changed
- **Breaking (jack-prompt-master 0.1.1):** the Claude↔Codex tournament is replaced by a 2+1 self-refinement flow. Round 1 is an inline Claude rewrite against the 9-dimension intent block and 7-criterion rubric; Round 2 is a mandatory "Grill yourself" adversarial review in an isolated Fable subagent that quotes evidence per criterion and rewrites to v2 (strict JSON validated with `jq`, one retry then degrade); Round 3 is an optional, user-gated Codex critique plus inline synthesis (`JPM_CODEX_ROUND`). The `MAX_ITER`, `PASS_THRESHOLD`, `JUDGE_RETRY` and synthesizer knobs are gone. Typical cost drops to ~12k–28k tokens when stopping at v2, versus ~40k–125k before.
- jack-prompting plugin 0.1.1 — bump so `/plugin update` delivers the new jack-prompt-master.

### Added
- `CLAUDE.md` at the repo root: all version bumps in this repo move the number by `0.0.1` only, regardless of change class.
- jack-prompt-master: `references/grill-prompt.md`.

### Removed
- jack-prompt-master: `references/judge-prompt.md`, `references/heuristic.sh`, `references/fallback-voice.md` — no longer dispatched by the new flow.

---

## [0.2.2] - 2026-08-22

### Changed
- **Breaking:** the single `anzchy-skills` plugin is split into install-what-you-need plugins under `plugins/`: `jack-prompting`, `jack-engineering`, `jack-git`, `jack-html-preview`, `songy-course-exporter` (disabled by default); `writing-truth` moves to `plugins/writing-truth`. Skill namespaces change from `/anzchy-skills:<skill>` to `/<plugin>:<skill>` — reinstall with `/plugin install <plugin>@jack-cheng-marketplace`.
- `marketplace.json` now sets `metadata.pluginRoot` and carries a marketplace `version` (= repo tag). New plugins start at 0.1.0.
- jack-ask 0.2.0: routes across all jack-* plugins, prints the namespaced command plus an install hint when the plugin is missing.
- writing-truth 0.1.1 / dissect-author-mind 0.1.1: call `/jack-html-preview:jack-html-preview` instead of the old namespace.

### Documentation
- README rewritten for the multi-plugin layout; per-plugin READMEs; marketplace-release skill updated.

---

## [0.2.1] - 2026-08-22

### Changed
- anzchy-skills plugin version 0.2.0 → 0.2.1 in `plugin.json` and `marketplace.json`, so `/plugin` users receive the jack-meta-think 0.2.0 update; the repo tag now tracks the plugin version.
- anzchy-skills: `songy-course-exporter` registered in the `plugin.json` skills list; marketplace description updated to thirteen skills.

### Documentation
- marketplace-release skill: release flow now bumps plugin manifest versions per the official Claude Code plugin docs.

---

## [0.1.0] - 2026-08-22

First tagged release of the skills hub (`npx skills@latest add anzchy/skills`).

### Added
- Repo converted to a Claude Code plugin marketplace with two plugins: `anzchy-skills` and `writing-truth`.
- jack-meta-think 0.2.0: diagnose the question before writing the prompt; new investment / M&A domain case library (`references/case-investment-cross-border-ma.md`) with a domain 追问库.
- jack-ask, jack-prompt-master (with README pointing upstream to jack-meta-think), jack-loop-prompt 0.1.2 (close-the-loop improvements from a real run + model routing).
- Engineering skills: jack-audit-fable, jack-review-plan-fable, jack-auto-fix, jack-audit-branches, gh-commit, gh-pr, gh-release.
- Productivity: jack-html-preview (one-file interactive HTML explainers); misc: songy-course-exporter.
- writing-truth plugin: dissect-author-mind, logic-template-lens, rhetoric-lens.

### Changed
- anzchy-skills: skills grouped into buckets (prompting / engineering / productivity / misc) with a router README; plugin manifest metadata completed.

### Documentation
- Added the reference text jack-meta-think derives from under `docs/references/`.

---

[Unreleased]: https://github.com/anzchy/skills/compare/v0.2.19...HEAD
[0.2.19]: https://github.com/anzchy/skills/compare/v0.2.18...v0.2.19
[0.2.18]: https://github.com/anzchy/skills/compare/v0.2.17...v0.2.18
[0.2.17]: https://github.com/anzchy/skills/compare/v0.2.16...v0.2.17
[0.2.16]: https://github.com/anzchy/skills/compare/v0.2.15...v0.2.16
[0.2.15]: https://github.com/anzchy/skills/compare/v0.2.14...v0.2.15
[0.2.14]: https://github.com/anzchy/skills/compare/v0.2.13...v0.2.14
[0.2.13]: https://github.com/anzchy/skills/compare/v0.2.12...v0.2.13
[0.2.12]: https://github.com/anzchy/skills/compare/v0.2.11...v0.2.12
[0.2.11]: https://github.com/anzchy/skills/compare/v0.2.10...v0.2.11
[0.2.10]: https://github.com/anzchy/skills/compare/v0.2.9...v0.2.10
[0.2.9]: https://github.com/anzchy/skills/compare/v0.2.8...v0.2.9
[0.2.8]: https://github.com/anzchy/skills/compare/v0.2.7...v0.2.8
[0.2.7]: https://github.com/anzchy/skills/compare/v0.2.3...v0.2.7
[0.2.6]: https://github.com/anzchy/skills/compare/v0.2.5...v0.2.6
[0.2.5]: https://github.com/anzchy/skills/compare/v0.2.4...v0.2.5
[0.2.4]: https://github.com/anzchy/skills/compare/v0.2.3...v0.2.4
[0.2.3]: https://github.com/anzchy/skills/compare/v0.2.2...v0.2.3
[0.2.2]: https://github.com/anzchy/skills/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/anzchy/skills/compare/v0.1.0...v0.2.1
[0.1.0]: https://github.com/anzchy/skills/releases/tag/v0.1.0
