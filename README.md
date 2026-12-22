# jack-cheng-skills

[![Stars](https://img.shields.io/github/stars/anzchy/skills?style=flat&logo=github)](https://github.com/anzchy/skills/stargazers) [![Release](https://img.shields.io/github/v/release/anzchy/skills)](https://github.com/anzchy/skills/releases)

**English** | [中文](#中文)

Skills for thinking, writing and knowledge work, packaged as small plugins for Claude Code and Codex. Install only what you need.

## Plugins

| Plugin | Skills | Clients |
|---|---|---|
| [jack-prompting](./plugins/jack-prompting) | `4q`: think a matter through in four questions, keeping facts and opinions apart<br>`iyow`: restate your goal before work starts | Claude Code, Codex |
| [jack-work](./plugins/jack-work) | `interview-notes`: merge transcripts into one memo, only ever adding<br>`jc-basic-report`: VC basic-information report as a single HTML file<br>`expense-reimbursement`: receipts to filled claim forms<br>`word-formatting`: audit and fix Chinese typesetting in Word<br>`mechanism-walkthrough`: explain how a system works, for a given reader | Claude Code, Codex |
| [writing-truth](./plugins/writing-truth) | `dissect-author-mind`, `logic-template-lens`, `rhetoric-lens`: reading and writing methods from Li Xiaolai's 《写作的真相》 | Claude Code |
| [course-exporter](./plugins/course-exporter) | `songy-course-exporter`, `xvast-subtitle-capture`: save online courses as local notes. Disabled by default | Claude Code |

## Install and update

The examples use `jack-prompting`; substitute any plugin above. Skills update together with their plugin. Start a new session after either step.

**Claude Code**: call a skill with `/jack-prompting:4q <request>`.

```bash
# install
/plugin marketplace add anzchy/skills
/plugin install jack-prompting@jack-cheng-marketplace
# update
/plugin marketplace update jack-cheng-marketplace
/plugin update jack-prompting@jack-cheng-marketplace
```

**Codex CLI**: call a skill with `$jack-prompting:4q <request>`, or pick it from the `$` menu.

```bash
# install
codex plugin marketplace add anzchy/skills
codex plugin add jack-prompting@jack-cheng-marketplace
# update: also updates every plugin installed from this marketplace
codex plugin marketplace upgrade jack-cheng-marketplace
```

**Skills only, without the plugin system**

```bash
npx skills@latest add anzchy/skills/plugins/jack-prompting   # install
npx skills@latest update 4q                                  # update one skill; omit the name for all
```

## Contributing

- **Layout**: each plugin lives in `plugins/<plugin>/`, with its skills in `skills/<skill>/SKILL.md`.
- **New plugin**: add `.claude-plugin/plugin.json` and an entry in `.claude-plugin/marketplace.json`. For Codex, also add `.codex-plugin/plugin.json`, an entry in `.agents/plugins/marketplace.json`, and the skill list in `scripts/validate_marketplaces.py`.
- **Versions**: new skills and plugins start at `0.1.0`; every later bump adds `0.0.1`. Users receive an update only when the plugin version changes.
- **Check, then release**: run `claude plugin validate .` and `python3 scripts/validate_marketplaces.py`, then `/marketplace-release`.

See the [changelog](./CHANGELOG.md) and the Codex test notes for [jack-prompting](docs/verification/jack-prompting-codex.md) and [jack-work](docs/verification/jack-work-codex.md).

MIT License.

---

## 中文

一组用于思考、写作与知识工作的技能，拆成小插件，供 Claude Code 和 Codex 使用。各取所需，不必全装。

### 插件

| 插件 | 技能 | 适用 |
|---|---|---|
| [jack-prompting](./plugins/jack-prompting) | `4q`：四问理清一件事，事实与观点分明<br>`iyow`：动手之前，先复述你的目标 | Claude Code、Codex |
| [jack-work](./plugins/jack-work) | `interview-notes`：访谈原稿并入纪要，只增不改<br>`jc-basic-report`：生成单文件 HTML 项目基本信息报告<br>`expense-reimbursement`：依票据填好报销单<br>`word-formatting`：检查并修正 Word 中文排版<br>`mechanism-walkthrough`：因人而异，讲清系统如何运作 | Claude Code、Codex |
| [writing-truth](./plugins/writing-truth) | `dissect-author-mind`、`logic-template-lens`、`rhetoric-lens`：取法李笑来《写作的真相》的读写技能 | Claude Code |
| [course-exporter](./plugins/course-exporter) | `songy-course-exporter`、`xvast-subtitle-capture`：把网课存为本地笔记，默认不启用 | Claude Code |

### 安装与更新

下文以 `jack-prompting` 为例，换成所需插件名即可。技能随插件一同更新。安装或更新后，请开启新会话。

**Claude Code**：以 `/jack-prompting:4q <内容>` 调用技能。

```bash
# 安装
/plugin marketplace add anzchy/skills
/plugin install jack-prompting@jack-cheng-marketplace
# 更新
/plugin marketplace update jack-cheng-marketplace
/plugin update jack-prompting@jack-cheng-marketplace
```

**Codex CLI**：以 `$jack-prompting:4q <内容>` 调用技能，或从 `$` 菜单中选取。

```bash
# 安装
codex plugin marketplace add anzchy/skills
codex plugin add jack-prompting@jack-cheng-marketplace
# 更新：已从此市场安装的插件，一并更新
codex plugin marketplace upgrade jack-cheng-marketplace
```

**只装技能，不用插件系统**

```bash
npx skills@latest add anzchy/skills/plugins/jack-prompting   # 安装
npx skills@latest update 4q                                  # 更新单项技能；省略名称则全部更新
```

目录结构、版本规则与发布步骤，见 [Contributing](#contributing)。采用 MIT 许可。
