---
name: lit-search-gs
description: 通过 Chrome DevTools MCP 操作 Google Scholar 做文献检索。仅在 Claude Code 环境可用(Desktop 不支持)。本 skill 是 cookjohn/gs-skills 的适配层,主要工作是把 GS 原始输出映射到统一 schema。触发条件:lit-hunter 编排需要 GS 结果,且当前环境支持 Chrome DevTools MCP。
---

# lit-search-gs(Google Scholar 适配层)

## 前置依赖

本 skill **不自己实现** GS 抓取,而是复用开源仓库 `cookjohn/gs-skills`:

```bash
# 安装一次,后续直接用
git clone https://github.com/cookjohn/gs-skills.git /tmp/gs-skills
cp -r /tmp/gs-skills/skills/* .claude/skills/
cp -r /tmp/gs-skills/agents/* .claude/agents/

# 启动带调试端口的 Chrome
# macOS: 
/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome --remote-debugging-port=9222
# Linux:
google-chrome --remote-debugging-port=9222

# 添加 Chrome DevTools MCP
claude mcp add chrome-devtools -- npx -y chrome-devtools-mcp@latest
```

## 环境检查

调用前必须先确认:
1. `chrome-devtools` MCP 是否可用(调 `list_tools` 看到相关工具)
2. 用户是否已手动启动带 `--remote-debugging-port=9222` 的 Chrome

**如果检测不到,直接返回错误给 lit-hunter,让它跳过本 skill 并告诉 Claire。**

## 执行(通过 cookjohn/gs-skills)

调用顺序:
1. 用 `gs-search` 或 `gs-advanced-search` 搜索(输入关键词或高级字段)
2. 用 `gs-navigate-pages` 翻页到要的条数
3. 用 `gs-cited-by` 对核心文献抓引文(可选,Claire 做精检时常用)
4. 用 `gs-fulltext` 取 PDF/DOI/Sci-Hub 链接
5. **跳过** `gs-export`(原仓库直接推 Zotero),改由我们的 `lit-export-zotero` 统一推送

## Schema 适配(重点)

`cookjohn/gs-skills` 返回的字段结构与统一 schema 不同,本 skill 的**核心工作**是做字段映射:

| GS 原字段 | 统一 schema 字段 | 说明 |
|---|---|---|
| `title` | `title` | ✓ |
| `authors`(拼接字符串) | `authors`(list) | 按 `,` 切分,去空白 |
| `publication`(类似 "J Econ - Elsevier, 2024") | `journal` + `year` | 正则分离 |
| `cited_by_count` | `cited_by_count` | ✓ |
| `data_cid` | `source_url` | 构造 `https://scholar.google.com/scholar?cluster={cid}` |
| `snippet` | `abstract` | **警告**:GS 的 snippet 不是完整摘要,只是片段;`lit-enrich` 需要从 OpenAlex 补全 |
| `pdf_url` | `oa_pdf_url` | 如果是 publisher 站,标 `oa_status=closed`;学术仓储或作者 PDF 标 `green` |
| DOI(从 `gs-fulltext` 抓) | `doi` | 可能没有 |

**ISSN/分区**在 GS 拿不到,必须靠 `lit-enrich` 通过 DOI 或期刊名反查。

## 重要注意事项

### CAPTCHA 几乎必然出现

GS 对自动化非常敏感。应对:
- 每次查询间隔 ≥ 10 秒
- 检测到 CAPTCHA 页面 → **暂停工作流**,提示 Claire 手动过验证码,过完后回复"继续"
- 不要试图绕过(账号会被封)

### snippet 不等于 abstract

GS 给的是高亮片段,不是完整摘要。统一 schema 的 `abstract` 字段:
- 如果能从 GS 获取 DOI → 交给 `lit-enrich` 用 OpenAlex/Crossref 补全摘要
- 如果获取不到 DOI → 先用 snippet 填,在摘要末尾加 `[snippet only]` 标记

### 不是所有结果都有 DOI

GS 收录大量灰文献(报告、书章、未正式发表稿),这些很可能没 DOI,也无法做分区富化。这是 GS 的特性,不是 bug——Claire 做摸底时恰恰想要这类"广覆盖"。

## 调用示例(在 Claude Code 中)

```
# lit-hunter agent 会这样调用:
/gs-advanced-search "AI talent" "return migration" Shanghai --year 2015-2026

# 结果由 gs-researcher agent 返回后,本 skill 做 schema 映射,输出:
[
  {
    "title": "...",
    "authors": [...],
    "journal": "...",
    "year": 2024,
    "source_db": "gs",
    ...
  }
]
```
