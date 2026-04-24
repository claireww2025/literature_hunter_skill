# literature-hunter (v0.1)

🌍 *[English Version](#english-version) | [中文版](#中文版)*

---

<a id="english-version"></a>
# 🇺🇸 English Version

Claude Skills-based literature retrieval workflow. Turns "research questions" into a "cross-database deduplicated reviewable literature table + Zotero import".

**v0.1 Completed.** 15 skills + 5 runnable scripts + 1 orchestration agent. The entire pipeline has passed end-to-end smoke testing.

## 7-Step Workflow

```text
Research Question
  ↓ lit-query-builder       [Confirm concept groups → Edit Boolean queries]
Multi-database Dialect Boolean Expressions
  ↓
  ↓ lit-search-* (Execute per DB) [Asks to continue after each DB]
Raw Results (Unified Schema)
  ↓ lit-enrich               (Auto: Quartiles + OA + Missing Abstracts)
Enriched Records
  ↓ lit-merge-dedupe         (Auto: DOI / Triples / Jaro-Winkler)
Deduplicated Main Table
  ↓ lit-review-table         [HTML Table Checkbox or Text Shortcuts]
Selected Subset
  ↓ lit-export-zotero        (Push to Zotero or fallback to RIS+BibTeX)
→ Zotero collection
```

Orchestrated by `agents/lit-hunter.md`. Claude automatically detects the environment (Claude Code vs Desktop) upon entering the workflow and automatically degrades on unsupported skills.

## Compatibility Matrix

| Skill | Claude Code | Claude Desktop | Dependencies |
|---|:---:|:---:|---|
| lit-query-builder | ✓ | ✓ | Pure Logic |
| lit-search-openalex | ✓ | ✓ | requests |
| lit-search-semantic-scholar | ✓ | ✓ | requests |
| lit-search-arxiv | ✓ | ✓ | feedparser |
| lit-search-crossref | ✓ | ✓ | requests |
| lit-search-gs | ✓ | ✗ | Chrome DevTools MCP + cookjohn/gs-skills |
| lit-search-wos | ✓ | ✗ | As above + cookjohn/wos-skills + WoS Subscription |
| lit-search-cnki | ✓ | ✗ | As above + cookjohn/cnki-skills |
| lit-search-scopus | ✓ | ✓(API) | Elsevier API key (or Chrome MCP) |
| lit-search-jstor | ✓ | ✓ | Zotero Connector bridge (semi-manual) |
| lit-search-pqdt | ✓ | ✓ | Zotero Connector bridge (semi-manual) |
| lit-enrich | ✓ | ✓ | requests + local CSV |
| lit-merge-dedupe | ✓ | ✓ | rapidfuzz |
| lit-review-table | ✓ | ✓ | Pure Python, generates HTML |
| lit-export-zotero | ✓ | ✓ | requests → localhost:23119 (or file fallback)|

## Detailed Installation Guide

### 1. Prerequisites
- **Python:** 3.9 or higher.
- **Git:** For cloning repositories.
- **Claude:** Claude Code CLI or Claude Desktop App.
- **Browser:** Google Chrome (for scraping-based skills).

### 2. Base Installation (Common)
First, clone the repository and install Python dependencies:
```bash
git clone <this-repo> literature-hunter
cd literature-hunter
pip install -r requirements.txt
```

**For Claude Code users:**
Copy the skills and agents to your global Claude config:
```bash
mkdir -p ~/.claude/skills ~/.claude/agents
cp -r skills/* ~/.claude/skills/
cp -r agents/* ~/.claude/agents/
```

### 3. Web Scraping Setup (Claude Code Only)
If you want to search Google Scholar, Web of Science, or CNKI, you need Chrome DevTools MCP and base skills:

```bash
# Install Chrome DevTools MCP
claude mcp add chrome-devtools -- npx -y chrome-devtools-mcp@latest

# Clone cookjohn's base skills (our lit-search-* acts as an adapter)
for repo in gs-skills wos-skills cnki-skills; do
  git clone https://github.com/cookjohn/$repo.git /tmp/$repo
  cp -r /tmp/$repo/skills/* ~/.claude/skills/
  cp -r /tmp/$repo/agents/* ~/.claude/agents/
done
```

**Start Chrome with Debugging Port:**
You must start a fresh Chrome instance with the remote debugging port enabled.
- **macOS:** `/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome --remote-debugging-port=9222`
- **Windows:** `"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222`
*(Log into Web of Science, CNKI, or Google Scholar in this opened Chrome window if necessary).*

### 4. Journal Ranking Data (Manual Preparation)
To enable the `lit-enrich` skill (adding SJR or CAS quartiles):
- **SJR:** Download the CSV from the bottom of [SCImago Journal Rank](https://www.scimagojr.com/journalrank.php). Save it as `data/sjr_journals.csv`.
- **CAS:** Create `data/cas_2023.csv` following the format in `skills/lit-enrich/SKILL.md`.

### 5. Zotero Integration
Ensure **Zotero 7+** Desktop is running (it listens on `localhost:23119` by default). 
*Note: If Zotero is not open, `lit-export-zotero` will gracefully fallback to generating RIS+BibTeX files.*

## Detailed Usage Instructions

**Step 1: Start Claude**
Launch Claude Code in your terminal or open Claude Desktop.

**Step 2: Initiate the Workflow**
Send a prompt to Claude specifying your research question. Example:
> "Use lit-hunter to search for literature. My research question is: The impact of AI talent backflow on Shanghai's digital economy. This is a precision search for a literature review chapter."

**Step 3: Interactive Process**
Claude will automatically orchestrate the 7-step process:
1. **Query Building:** Claude will show you the Boolean queries. You can ask to modify them.
2. **Execution:** Claude searches databases one by one, asking if you want to continue after each.
3. **Enrich & Dedupe:** Claude merges results automatically.

**Step 4: Reviewing Literature**
Once the HTML table is generated (e.g., `/tmp/review.html`), open it in your browser. You can check the boxes of papers you want and download `picks.json`.
Alternatively, you can use **Text Shortcuts** directly in the Claude chat (e.g., `Select all Q1`).

**Step 5: Export to Zotero**
Claude reads your selection and pushes the metadata and PDFs directly to your Zotero collection!

### Text Shortcuts (Alternative to HTML Table)
| Shortcut | Meaning |
|---|---|
| `Select all Q1` | All JCR/SJR Q1 |
| `Select all OA` | Has oa_pdf_url |
| `Select after 2020` | year ≥ 2020 |
| `Select citations > 50` | citations > 50 |
| `Select all thesis` | type=thesis |
| `Only Q1 citations > 20 after 2020` | AND combination |

## Unified Schema
All `lit-search-*` skills **MUST** return a list of records matching `docs/SCHEMA.md`.
Required fields: `title`, `authors`, `source_db`, `retrieved_at`, `search_query`

## Directory Structure
```
literature-hunter/
├── README.md                  ← This file
├── HANDOFF.md                 ← For context passing to new chats
├── requirements.txt
├── examples/                  ← Sample data for demo
├── agents/                    ← Orchestration agents
├── docs/                      ← Schema specifications
├── data/                      ← Local journal rank data (you populate)
└── skills/                    ← 15 specific tools/scripts
```

## Demo (End-to-End Smoke Test)
Run the pipeline purely with scripts (no Claude needed):
```bash
# Deduplicate
python skills/lit-merge-dedupe/scripts/dedupe.py examples/sample_merged.json /tmp/deduped.json /tmp/dedupe_report.json
# Generate HTML
python skills/lit-review-table/scripts/render_table.py render /tmp/deduped.json /tmp/review.html --report /tmp/dedupe_report.json
# Filter using shortcut
python skills/lit-review-table/scripts/render_table.py filter /tmp/deduped.json --expr "全选 Q1 或 全选中科院二区以上" /tmp/selected.json
# Push to Zotero
python skills/lit-export-zotero/scripts/push_to_zotero.py /tmp/selected.json --file-only --out-dir /tmp
```

---

<a id="中文版"></a>
# 🇨🇳 中文版

Claude Skills 文献检索工作流。把"研究问题"变成"跨库去重后的可审阅文献表 + Zotero 导入"。

**v0.1 已完成。** 15 个 skill + 5 个可运行脚本 + 1 个编排 agent，全链路已通过端到端 smoke test。

## 7 步工作流

```text
研究问题
  ↓ lit-query-builder       【你确认概念组 → 编辑布尔式】
多库方言布尔表达式
  ↓
  ↓ lit-search-* (逐库执行)  【每库后问你是否继续】
原始结果(统一 schema)
  ↓ lit-enrich               (自动:分区 + OA + 补摘要)
富化后的记录
  ↓ lit-merge-dedupe         (自动:DOI / 三元组 / Jaro-Winkler)
去重主表
  ↓ lit-review-table         【HTML 表格勾选 或 中文快捷语】
选中子集
  ↓ lit-export-zotero        (推 Zotero 或降级生成 RIS+BibTeX)
→ Zotero collection
```

由 `agents/lit-hunter.md` 统一编排。Claude 进入流程后会自动检测环境(Claude Code vs Desktop)，在不支持的 skill 上自动降级。

## 两端兼容矩阵

| Skill | Claude Code | Claude Desktop | 依赖 |
|---|:---:|:---:|---|
| lit-query-builder | ✓ | ✓ | 纯逻辑 |
| lit-search-openalex | ✓ | ✓ | requests |
| lit-search-semantic-scholar | ✓ | ✓ | requests |
| lit-search-arxiv | ✓ | ✓ | feedparser |
| lit-search-crossref | ✓ | ✓ | requests |
| lit-search-gs | ✓ | ✗ | Chrome DevTools MCP + cookjohn/gs-skills |
| lit-search-wos | ✓ | ✗ | 同上 + cookjohn/wos-skills + WoS 订阅 |
| lit-search-cnki | ✓ | ✗ | 同上 + cookjohn/cnki-skills |
| lit-search-scopus | ✓ | ✓(API) | Elsevier API key(或 Chrome MCP) |
| lit-search-jstor | ✓ | ✓ | Zotero Connector 桥接(半手动) |
| lit-search-pqdt | ✓ | ✓ | Zotero Connector 桥接(半手动) |
| lit-enrich | ✓ | ✓ | requests + 本地 CSV |
| lit-merge-dedupe | ✓ | ✓ | rapidfuzz |
| lit-review-table | ✓ | ✓ | 纯 Python,生成 HTML |
| lit-export-zotero | ✓ | ✓ | requests → localhost:23119(或降级文件)|

## 详细安装指南

### 1. 环境准备
- **Python:** 3.9 或以上版本。
- **Git:** 用于克隆仓库。
- **Claude:** Claude Code 命令行或 Claude Desktop 客户端。
- **浏览器:** Google Chrome (用于基于爬虫的检索)。

### 2. 基础安装 (两端通用)
克隆本仓库并安装 Python 依赖：
```bash
git clone <this-repo> literature-hunter
cd literature-hunter
pip install -r requirements.txt
```

**针对 Claude Code 用户：**
将 skills 和 agents 复制到 Claude 配置目录：
```bash
mkdir -p ~/.claude/skills ~/.claude/agents
cp -r skills/* ~/.claude/skills/
cp -r agents/* ~/.claude/agents/
```

### 3. 爬虫部分安装 (仅 Claude Code)
如果需要检索 Google Scholar, Web of Science 或 知网 (CNKI)，需要安装 Chrome DevTools MCP 及底层 skill：

```bash
# 安装 Chrome DevTools MCP
claude mcp add chrome-devtools -- npx -y chrome-devtools-mcp@latest

# 克隆 cookjohn 的底层 skill(我们的 lit-search-* 是适配层)
for repo in gs-skills wos-skills cnki-skills; do
  git clone https://github.com/cookjohn/$repo.git /tmp/$repo
  cp -r /tmp/$repo/skills/* ~/.claude/skills/
  cp -r /tmp/$repo/agents/* ~/.claude/agents/
done
```

**启动带调试端口的 Chrome:**
你需要手动启动一个开启了远程调试端口的 Chrome 浏览器。
- **macOS:** `/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome --remote-debugging-port=9222`
- **Windows:** `"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222`
*(请在此窗口中提前登录好 WoS / CNKI 等需要权限的数据库)*

### 4. 分区表数据准备 (手动)
为了让 `lit-enrich` 能够添加期刊分区信息：
- **SJR:** 去 [SCImago Journal Rank](https://www.scimagojr.com/journalrank.php) 底部下载 CSV。存为 `data/sjr_journals.csv`。
- **中科院:** 格式参考 `skills/lit-enrich/SKILL.md`，自行整理常用期刊并存为 `data/cas_2023.csv`。

### 5. Zotero 集成
保持 **Zotero 7+** 桌面端处于运行状态（默认监听 `localhost:23119`）。
*提示：如果不开启也没关系，`lit-export-zotero` 会自动降级为生成 RIS+BibTeX 导入文件。*

## 详细使用说明

**步骤 1：启动 Claude**
在终端运行 Claude Code，或打开 Claude Desktop 客户端。

**步骤 2：发起检索任务**
直接向 Claude 发送你的研究问题。例如：
> "用 lit-hunter 帮我检索文献。我的研究问题是：AI 人才返流对上海数字经济的影响。这次是精检，准备写文献综述那一章。"

**步骤 3：交互式执行流程**
Claude 会自动按 7 步流程执行，并在关键节点停下等待你的确认：
1. **构建检索式:** Claude 会列出布尔检索式，你可以要求修改。
2. **逐库检索:** Claude 检索完一个数据库后，会询问是否继续下一个。
3. **富化与去重:** 自动补全信息并去除重复文献。

**步骤 4：审阅文献**
流程会生成一个本地 HTML 表格（例如 `/tmp/review.html`）。用浏览器打开它，勾选你需要保留的文献，然后点击下载 `picks.json`。
如果你懒得下载，也可以直接在 Claude 聊天窗口使用 **中文快捷语**（如 `全选 Q1`）。

**步骤 5：导出至 Zotero**
Claude 会读取你的最终选择，并将元数据与 PDF 链接直接推送到你当前 Zotero 选中的目录中！

### 中文快捷语 (HTML 表格之外的替代选择)
| 快捷语 | 含义 |
|---|---|
| `全选 Q1` | 所有 JCR/SJR Q1 |
| `全选 Q1 Q2` | Q1 + Q2 |
| `全选中科院二区以上` | CAS 一区 + 二区 |
| `全选中科院 Top` | cas_top=True |
| `全选 OA` | 有 oa_pdf_url |
| `全选 2020以后` | year ≥ 2020 |
| `全选 被引>50` | 被引量大于50 |
| `全选 CNKI` | 命中 CNKI 的 |
| `全选 博论` | type=thesis |
| `只要 Q1 被引>20 2020以后` | 组合(AND) |
| `全选 Q1 或 全选中科院二区以上` | 组合(OR) |
| `反选` | 反向选择 |

*12 个单元测试全通过，见 `skills/lit-review-table/scripts/filter_lang.py` 底部。*

## 统一 schema
所有 `lit-search-*` skill **必须**返回符合 `docs/SCHEMA.md` 的记录列表。
这是跨库合并、分区富化、去重的基础。

关键字段:
- 必填: `title`, `authors`, `source_db`, `retrieved_at`, `search_query`
- 富化填: `quartile_sjr`, `quartile_cas`, `cas_top`, `oa_pdf_url`, `oa_status`
- WoS 专用: `quartile_jcr`, `impact_factor_jcr`

## 目录结构
```
literature-hunter/
├── README.md                  ← 本文件
├── HANDOFF.md                 ← 接续新对话用
├── requirements.txt
├── examples/                  ← demo 用样本数据
├── agents/                    ← 7 步编排 agent
├── docs/                      ← 统一数据规范
├── data/                      ← 本地分区表(你整理,初始为空)
└── skills/                    ← 15个具体执行的 skill
```

## Demo (已通过端到端 smoke test)
一条命令跑通全链路 (不需要 Claude，纯脚本):
```bash
# 1. 去重
python skills/lit-merge-dedupe/scripts/dedupe.py examples/sample_merged.json /tmp/deduped.json /tmp/dedupe_report.json

# 2. 渲染审查表格
python skills/lit-review-table/scripts/render_table.py render /tmp/deduped.json /tmp/review.html --report /tmp/dedupe_report.json

# 3. 使用快捷语法过滤
python skills/lit-review-table/scripts/render_table.py filter /tmp/deduped.json --expr "全选 Q1 或 全选中科院二区以上" /tmp/selected.json

# 4. 推送到 Zotero
python skills/lit-export-zotero/scripts/push_to_zotero.py /tmp/selected.json --file-only --out-dir /tmp
```

## 已知限制
- **Scopus 爬虫版未实现**: 当前只有 API 路线 (需 Elsevier API key)
- **JSTOR / PQDT 半自动**: 走 Zotero 桥接，你手动在浏览器搜 + Connector 存入，脚本再回读
- **中科院分区表**: 你自己整理 (格式见 lit-enrich/SKILL.md)，脚本只负责查询
- **Zotero 自动建 collection**: Connector API 限制，只能推到当前在 Zotero UI 里选中的 collection

## 未来改进
- 支持 IEEE Xplore (有 cookjohn/ieee-skills 可以适配)
- 支持 ScienceDirect (有 sd-skills)
- 引文网络展开 (给一篇核心文献，自动抓 citing + references 扩大检索)
- 双语自动翻译 (Claire 做中英混检时，单侧输入自动生成另一侧)
- 自动订阅 (每周跑保存的检索式，push 新文献)

## 接续说明
如果对话窗口触达工具上限，换新窗口时:
1. 上传本仓库 zip
2. 把 `HANDOFF.md` 开头的粘贴区内容作为第一条消息发给新 Claude
3. 新 Claude 会读 README + HANDOFF + SCHEMA + agents/lit-hunter.md，继续干活

## 致谢
- `cookjohn/gs-skills`, `cookjohn/wos-skills`, `cookjohn/cnki-skills`: 爬虫骨架
- `cookjohn/ieee-skills`, `cookjohn/sd-skills`: 扩展参考
- OpenAlex / Semantic Scholar / Crossref / Unpaywall: 开放 API 组合
- SJR (SCImago): 免费分区源
