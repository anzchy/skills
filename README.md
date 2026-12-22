# jack-cheng-skills

A **plugin marketplace** for Claude Code and Codex by [@anzchy](https://github.com/anzchy) — productivity skills for AI-assisted coding, plus reading & writing skills distilled from Li Xiaolai's 《写作的真相》.

<p align="center">
  <a href="https://github.com/anzchy/skills/stargazers"><img alt="Stars" src="https://img.shields.io/github/stars/anzchy/skills?style=for-the-badge&logo=github" /></a>
  <a href="https://github.com/anzchy/skills/network/members"><img alt="Forks" src="https://img.shields.io/github/forks/anzchy/skills?style=for-the-badge&logo=github" /></a>
  <a href="https://github.com/anzchy/skills/issues"><img alt="Issues" src="https://img.shields.io/github/issues/anzchy/skills?style=for-the-badge&logo=github" /></a>
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-MIT-blue.svg?style=for-the-badge" /></a>
</p>

**English** | [中文](#中文)

## Plugins

| Plugin | Category | What's inside |
|--------|----------|---------------|
| [jack-prompting](./plugins/jack-prompting) | productivity | `iyow` — restate the user's goal in your own words before any work starts · `4q` — think a matter through with 是什么 / 怎么样 / 为什么 / 怎么办: analysis, news, current affairs, research, reporting up, nonviolent communication |
| [songy-course-exporter](./plugins/songy-course-exporter) | utility | export a Songy course (personal tool, installed disabled by default) |
| [writing-truth](./plugins/writing-truth) | writing | `dissect-author-mind` (L1) · `logic-template-lens` (L4) · `rhetoric-lens` (L5) — from 《写作的真相》 |
| [jack-work](./plugins/jack-work) | productivity | `interview-notes` — sync raw interview transcripts into one consolidated Q&A memo, additively · `jc-basic-report` — VC basic-information report as one self-contained HTML, with TOC, annotations and browser tests · `expense-reimbursement` — receipts → filled reimbursement forms with rule checks · `word-formatting` — audit and fix the Chinese typesetting of a .docx (2-character indent, table and caption rules), report-first and on a copy · `mechanism-walkthrough` — explain how a system or part works for a given reader, surfacing what a newcomer would not know to ask |

Plugins are small on purpose — install only the ones you want. Skills are namespaced as `/<plugin>:<skill>`, e.g. `/jack-prompting:iyow`, `/writing-truth:rhetoric-lens`.

## Install

### Claude Code CLI

Marketplace install and slash-command compatibility were checked with Claude
Code CLI 2.1.333 on macOS 27.0.1.

```bash
# add this repo as a marketplace, then install the plugin(s) you want
/plugin marketplace add anzchy/skills
/plugin install jack-prompting@jack-cheng-marketplace
/plugin install writing-truth@jack-cheng-marketplace
/plugin install jack-work@jack-cheng-marketplace
```

Or, without the plugin system: `npx skills@latest add anzchy/skills` installs every skill as plain skills.

After install, start a new Claude Code session and enter
`/jack-prompting:iyow <request>` to invoke the skill. See the
[CLI verification notes](docs/verification/jack-prompting-codex.md).

### Codex CLI on macOS

The Codex marketplace offers `jack-prompting`, `jack-work`, and `writing-truth`. Verified with Codex CLI 0.174.0 on macOS 27.0.1.

```bash
codex plugin marketplace add anzchy/skills
codex plugin add jack-prompting@jack-cheng-marketplace
codex plugin add jack-work@jack-cheng-marketplace
codex plugin add writing-truth@jack-cheng-marketplace
```

Start a new Codex session in any working directory. Type `$jack-prompting:iyow` followed by your request, or select `iyow` from the `$` picker. The skill runs on explicit invocation. See the [pilot verification notes](docs/verification/jack-prompting-codex.md) and the [jack-work invocation guide](plugins/jack-work/README.md).

## Repository structure

```
.agents/plugins/marketplace.json  # Codex catalog
.claude-plugin/
  marketplace.json       # marketplace manifest; metadata.pluginRoot = ./plugins
plugins/
  jack-prompting/        # both plugin manifests + shared skills/{iyow,4q}
  songy-course-exporter/ # skills/songy-course-exporter (defaultEnabled: false)
  writing-truth/         # skills/{dissect-author-mind,logic-template-lens,rhetoric-lens} + knowledge/
  jack-work/             # skills/interview-notes, jc-basic-report, expense-reimbursement, word-formatting, mechanism-walkthrough
docs/                    # planning docs and reference texts (not installed)
CHANGELOG.md
```

## Design

- **One plugin per install intent.** A plugin is the smallest unit a user can enable, so each plugin groups skills someone would want together and nothing else. A personal tool (`songy-course-exporter`) ships as its own plugin, disabled by default.
- **Skills are auto-discovered** from each plugin's `skills/` directory (recursively); `plugin.json` carries `name`, `version` and metadata only.
- **Three version layers**, bumped independently: each skill's `version:` frontmatter, each plugin's `plugin.json` `version` (mirrored in `marketplace.json` — this is what gates `/plugin` updates), and the marketplace `version` / repo tag.

## Adding a new plugin

1. Create `plugins/<plugin-name>/.claude-plugin/plugin.json` (`name`, `version: 0.1.0`, `description`) and a `skills/<skill>/SKILL.md` (or put a single `SKILL.md` at the plugin root).
2. Append the plugin to `.claude-plugin/marketplace.json` with `source: ./plugins/<plugin-name>` and the same `version`.
3. `claude plugin validate . && claude plugin validate ./plugins/<plugin-name>`, then release with `/marketplace-release`.

## License

MIT

---

## 中文

[@anzchy](https://github.com/anzchy) 的 Claude Code 和 Codex **插件市场**：AI 辅助编程的生产力技能，外加一组提炼自李笑来《写作的真相》的阅读/写作技能。

### 插件列表

| 插件 | 类别 | 内含 |
|------|------|------|
| [jack-prompting](./plugins/jack-prompting) | 生产力 | `iyow` —— 动手前用自己的话复述用户的目标和要解决的问题 · `4q` —— 用「是什么、怎么样、为什么、怎么办」把事情想清楚：分析问题、读新闻、讨论时事、研究、向上级汇报、非暴力沟通 |
| [songy-course-exporter](./plugins/songy-course-exporter) | 工具 | 导出 Songy 课程（个人工具，默认不启用） |
| [writing-truth](./plugins/writing-truth) | 写作 | `dissect-author-mind`（第一课）、`logic-template-lens`（第四课）、`rhetoric-lens`（第五课） |
| [jack-work](./plugins/jack-work) | 生产力 | `interview-notes` —— 把访谈原始记录增量并入一份汇总问答纪要，只增不改 · `jc-basic-report` —— 生成单文件 HTML 项目基本信息报告（侧栏目录、批注、浏览器测试） · `expense-reimbursement` —— 从票据填好报销单并按规则校验 · `word-formatting` —— 检查并修好 Word 文档的中文排版（首行缩进 2 字、表格与题注规范），先报告、改副本 · `mechanism-walkthrough` —— 按读者水平讲清一个系统或部件的运作原理，并揭示新手想不到要问的问题 |

插件刻意拆得很小，只装你需要的。skill 以 `/<插件>:<skill>` 调用，如 `/jack-prompting:iyow`、`/writing-truth:rhetoric-lens`。

### 安装

#### Claude Code CLI

已在 macOS 27.0.1 上用 Claude Code CLI 2.1.333 检查市场安装和斜杠命令兼容性。

```bash
/plugin marketplace add anzchy/skills
/plugin install jack-prompting@jack-cheng-marketplace
/plugin install writing-truth@jack-cheng-marketplace
/plugin install jack-work@jack-cheng-marketplace
```

不用插件系统也可以：`npx skills@latest add anzchy/skills` 会把所有 skill 作为普通 skill 安装。

安装后开启新的 Claude Code 会话，输入 `/jack-prompting:iyow <请求>` 调用技能。
参见 [试点验证记录](docs/verification/jack-prompting-codex.md)和 [jack-work 调用说明](plugins/jack-work/README.md)。


#### macOS 上的 Codex CLI

Codex 市场提供 `jack-prompting`、`jack-work` 和 `writing-truth`。已在 macOS 27.0.1 上用 Codex CLI 0.174.0 验证。

```bash
codex plugin marketplace add anzchy/skills
codex plugin add jack-prompting@jack-cheng-marketplace
codex plugin add jack-work@jack-cheng-marketplace
codex plugin add writing-truth@jack-cheng-marketplace
```

在任意工作目录开启新的 Codex 会话，输入 `$jack-prompting:iyow` 加上你的请求，或从 `$` 选择器选中 `iyow`。该技能只在用户明确调用时运行。参见 [试点验证记录](docs/verification/jack-prompting-codex.md)和 [jack-work 调用说明](plugins/jack-work/README.md)。
