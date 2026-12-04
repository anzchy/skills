---
name: word-formatting
description: 'Audit and fix the Chinese typesetting of a Word (.docx) document against 公文 conventions (GB/T 9704-2012 layout, GB/T 15834 punctuation, GB/T 15835 numbers): first-line indent of exactly two characters, body line spacing kept out of table cells and picture paragraphs, table header repeat / row split / column balance / font size, caption style and binding, spacer paragraphs, spaces and punctuation around numbers and dates. Report-first: a read-only audit, then fixes written to a COPY with a change log, then a LibreOffice render to confirm. Use when asked to 排版、调整格式、公文格式、中文排版规范、检查 Word 格式、首行缩进、表格排版、修饰 docx/Word 文档, or when a draft .docx needs to look like a finished official document.'
version: 0.1.0
---

# word-formatting

把一份中文 Word 文档（.docx）按公文排版习惯检查并修好。默认依据 **GB/T 9704-2012《党政机关公文格式》**（A4，页边距上 37 / 下 35 / 左 28 / 右 26 mm，仿宋_GB2312 三号正文，黑体、楷体标题），加上 GB/T 15834（标点）和 GB/T 15835（数字）。不是公文时用 `--profile generic` 跳过页面这一项。

路径均相对本 skill 目录（下称 `<skill>`）。命令里的 `<skill>` 是占位符：请换成 skill 目录的完整路径，例如先 `SKILL_DIR="/path/to/word-formatting"`，再用 `"$SKILL_DIR/scripts/audit_docx.py"`。

## 原则：先报告，再改副本，最后实测

1. **只读审计**：`audit_docx.py` 不碰文件，列出发现，并标明哪些能自动修。
2. **改副本**：`fix_docx.py` 写到新文件：输出和 `.changes.json` 日志都不允许是原件或原件的硬链接/符号链接，已存在的文件需 `--force` 才替换；其余 zip 部件逐字节原样复制，`document.xml` 只在确有改动时才重新序列化；每处改动记入 `<输出>.changes.json`；二次运行零改动。
3. **渲染实测**：`render_check.py` 用 LibreOffice 渲染并量首行缩进、页数、方向。规则只有被渲染结果印证才算数。
4. **交付时说清楚**：改了什么、没改什么（以及为什么）、仍需人决定的项。

## 流程

### 1. 审计

```bash
uv run --with lxml python <skill>/scripts/audit_docx.py 文档.docx            # 给人看
uv run --with lxml python <skill>/scripts/audit_docx.py 文档.docx --json     # 机器可读
```

按严重度和是否可自动修，把发现分三组汇报给用户：

| 组 | 含义 | 例 |
|---|---|---|
| 可自动修（默认会改） | 版式缺陷，不动文字 | `body-indent`、`table-cell-spacing`、`figure-paragraph`、`table-row-split`、`table-header-row`、`caption-keepnext` |
| 需用户确认（opt-in） | 改措辞或补格式 | `text-unit-spaces`（`--text`）、`body-no-indent`（`--indent-missing`） |
| 只提示 | 取决于文体或模板，无法替人决定 | `text-cjk-digit-spaces`、`text-thousands`、`text-range-hyphen`、`text-ascii-punct`、`table-width`、`table-equal-columns`、`table-wide`、`table-font-size`、`caption-style`、`caption-position`、`blank-paragraphs`、`page-geometry` |

### 2. 修复（写到新文件）

```bash
uv run --with lxml python <skill>/scripts/fix_docx.py 文档.docx -o 文档-排版后.docx
# 用户同意后，可加：--text（去掉日期/数量短语里的空格）  --indent-missing（给漏缩进的正文补上）
```

`--only indent,table-spacing,...` 可只跑指定修复（选择器、发现项、日志标识的对照见 `references/rules.md` §10），`--text`、`--indent-missing` 与 `--only` 同用时叠加。已存在的输出需 `--force`；已数字签名的文档拒绝修改。

**修订模式 `--track`**：把每处格式改动写成 Word 的格式修订（`w:pPrChange` / `w:trPrChange`，里面存着改之前的旧属性），在 Word「审阅」窗格里显示为「已设置格式」，可逐条接受或拒绝。适合让人先看效果再决定。全部接受 = 不带 `--track` 的结果（有测试守着）。**`--track` 目前只覆盖版式修复，不能和 `--text` 同用**（文字改动要用 `w:ins`/`w:del`，尚未实现，会直接报错退出）。

### 3. 复核

```bash
uv run --with lxml --with pymupdf python <skill>/scripts/audit_docx.py 文档-排版后.docx
uv run --with pymupdf python <skill>/scripts/render_check.py 文档-排版后.docx --body-pt 16
```

期望：`body-indent` 消失，`indent_histogram` 只有 `{"2.0": n}`，表格不再被撑高（页数通常下降）。需要 LibreOffice（`soffice`）和 pymupdf；缺 LibreOffice 时说明「未实测」，不要声称已验证。

### 4. 交付

给用户：新文件路径、改动统计（来自 `.changes.json`）、复核结果、没有处理的提示项。

## 必须做对的规则（详见 `references/rules.md`）

1. **首行缩进 = 2 个字符（容差 ±0.05 字），按每段实际字号算**：16pt（三号）= **640 twips**，14pt = 560。**`firstLine="480"` 是 12pt 下的 2 字，套在 16pt 上只有 1.5 字**，这是最常见的暗坑（案例里的草稿和终稿都犯了）。默认写 twips，不依赖 `firstLineChars`（它的“字”按段落标记字号算，各软件实现不一，LibreOffice 25.8 之前还会忽略）。
2. **正文的固定行距不能漏进表格和图片段落**：单元格用 `line=240 auto`、段前段后 0；图片段落用单倍行距、无缩进（不强制居中）。固定行距会把图片裁成一条，把 10.5pt 的单元格撑成 28pt 的行。
3. **表格**：表头行 `tblHeader`，行 `cantSplit`，宽度等于版心（A4 公文 8845 twips），列宽按内容分配，表格字号不低于 10.5pt（低于 9pt 报错）；列很多的表单独放横向分节，并保持与其他表格同一套字体和边框。
4. **题注**：同类题注字号统一；表题在表上、图题在图下（GB/T 7713.3，公文标准未规定，仅提示）；题注与它的表/图用 `keepNext` 绑在一起。
5. **文字**：日期、数量短语里的数字与单位之间不留空格（“2031年3月”“2800万元”）；千分位全文统一；起止范围用“至”或“—”“～”，不用短横线；汉字旁用全角标点。**只自动改上述明确的短语，其余只提示。**
6. **不用空段落撑间距**：改用段前/段后。只报告不自动删（空段落可能承载分节符、书签）。

## 已知限制（审计和修复都不覆盖，需要时手工处理）

- 只读取 `word/document.xml`：页眉页脚、脚注、尾注、批注里的段落不处理。
- 嵌套表格的行不做表级检查；合并单元格不参与列宽判断；被内容控件（`w:sdt`）包住的行会被跳过。
- 已有待处理格式修订的段落/行、位于修订标记或内容控件里的内容：跳过并记入日志（`fix: skipped`）。
- 域结果（含跨段的目录）、内容控件、目录样式的段落：`--text` 不改。
- 已数字签名的包：拒绝修改。ZIP 的压缩包注释等元数据不保留（部件内容保留）。
- 文字类检查（千分位、范围、标点）是**提示**，按上下文才成立，不自动改。

## 不要做的事

- 不要覆盖原件，也不要用 Word/LibreOffice 另存来“修”文件（会重写整个包）。
- 不要改修订标记（`w:ins`/`w:del`）、域代码（`TOC`、`PAGE`）、内容控件、批注、分节符、嵌入图表。
- 不要用 `paragraph.text = ...` 之类整体重写（会丢掉 run 级格式）。
- 不要为了“好看”改用户的措辞、数字写法或标题层级；只提示。
- 不要把 `firstLineChars` 当成万能解：不同软件对“字”的解释不同。
- 不要把终稿当标准答案：人工修饰过的终稿自己也可能有缺陷（见 `references/case-study.md`）。

## 文件

| 路径 | 作用 |
|---|---|
| `README.md` | 给人看的一览：在哪些方面排版、哪些没覆盖、怎么用 |
| `scripts/audit_docx.py` | 只读审计，输出发现项（JSON 或文本） |
| `scripts/fix_docx.py` | 白名单修复，写到新文件并记变更日志 |
| `scripts/render_check.py` | LibreOffice 渲染并实测缩进、页数、方向 |
| `scripts/wf_common.py` | 共享：读 docx、有效字号/缩进/行距、段落角色识别 |
| `scripts/fonts.conf` | 让无头 LibreOffice 在 macOS 上认得中文字体 |
| `references/rules.md` | 规则的完整依据、OOXML 数值、已知不确定项 |
| `references/case-study.md` | 一份真实文档“草稿 → 终稿”的脱敏对比 |
| `tests/` | 用合成文档的测试（`uv run --with pytest --with lxml --with pymupdf python -m pytest <skill>/tests`） |
