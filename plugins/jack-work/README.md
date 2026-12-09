# jack-work

## Install and invoke

**Claude Code CLI** · Use `/plugin marketplace add anzchy/skills` and
`/plugin install jack-work@jack-cheng-marketplace`. In a new session, use
`/jack-work:<skill>`.

**Codex CLI on macOS** · Add the marketplace and install the plugin.

```bash
codex plugin marketplace add anzchy/skills
codex plugin add jack-work@jack-cheng-marketplace
```

Start a new session in the directory containing your inputs. Select a skill
from the `$` picker or invoke it by name. For example,
`$jack-work:interview-notes 更新王磊的访谈纪要`.

| Skill | 调用方式与所需工具 |
| --- | --- |
| `$jack-work:interview-notes` | 在纪要和访谈原稿目录运行，一次指定一人。按提示确认路径后才会写入。 |
| `$jack-work:jc-basic-report` | 提供 BP 或已有报告源稿。构建需要 Python，浏览器测试需要 Playwright 和 Chrome。可编辑 DOCX 导出另需 Pandoc、LibreOffice 和相应 Python 依赖。 |
| `$jack-work:expense-reimbursement` | 提供票据目录和报销类型。按步骤准备 Python、PDF 工具及 Excel / Word 依赖。预检缺件时会先停下来。 |
| `$jack-work:mechanism-walkthrough` | 指定要解释的系统或部件和读者。构建 HTML 时使用 Python，从已安装的模板目录调用构建器。 |
| `$jack-work:word-formatting` | 提供 `.docx` 路径。审计和修复使用 Python 与 lxml，版面实测需要 LibreOffice 和 PyMuPDF。修复结果写入副本。 |

## Model-invoked

- **[interview-notes](./skills/interview-notes/SKILL.md)**: Incrementally sync raw interview transcripts into one consolidated Q&A memo. Strictly additive — every existing entry survives byte-for-byte, only what is missing gets appended, and additions keep the transcript's own wording. Two mechanisms enforce that: a snapshot-and-diff **non-destruction guarantee** that auto-restores the memo if any edit modifies or removes an existing line, and a **candidate ledger** that decides `new` / `thinner` / `equivalent` before writing, so a second run on the same inputs changes nothing. Chinese formatting conventions live in [`references/profile-zh.md`](./skills/interview-notes/references/profile-zh.md).

- **[jc-basic-report](./skills/jc-basic-report/SKILL.md)**: Turn a company BP plus public sources into a VC 项目基本信息报告 — one self-contained HTML following a fixed outline (投资要点 → 概念 → 公司概况与 BP 核验 → 产品与技术指标 → 市场与竞品 → 团队 → 经营 → 估值 → 风险 → 附录). Kami parchment design, charts from JSON specs, a collapsible sidebar TOC, and highlight / underline / note annotations stored in the reader's browser with JSON export/import. `scripts/build.py` refuses to build while `{{placeholders}}` remain and lists every `[DATA NEEDED]` gap; a Playwright test suite (`tests/`, run against a bundled listed-company sample or any built report via `--report`) checks the build, the TOC and the annotations.
- **[expense-reimbursement](./skills/expense-reimbursement/SKILL.md)**: Reimbursement assistant for three claim types — 市内交通, 出差, 招待. Preflights the attachments, parses ride-hailing trip reports, computes totals, meal subsidy, tax deduction and the RMB amount in words, and fills blank form templates (`templates/`, de-identified) next to the source receipts. Company-specific limits live in `references/rules-*.md`; adapt them and the templates to your own finance policy.
- **[mechanism-walkthrough](./skills/mechanism-walkthrough/SKILL.md)**: Explain how a system or one of its parts works, by tracing what flows through it and the role of the part you care about, and surface what a newcomer would not know to ask. It adapts to the reader (beginner, investor or customer, engineer): a short version with one picture first, then sections that are plain questions, with the evidence and the open items kept in an appendix. Ships a finished example (how a GPU and an LPU split prefill and decode) as the output template, plus a Markdown-to-HTML builder.

- **[word-formatting](./skills/word-formatting/SKILL.md)**: Audit Chinese Word typesetting, fix an output copy, and check the rendered result in LibreOffice.

See the [Codex verification notes](../../docs/verification/jack-work-codex.md) for tested environments and commands.

Fixtures for exercising the safety mechanisms by hand are in [`docs/fixtures/interview-notes/`](../../docs/fixtures/interview-notes/README.md).
