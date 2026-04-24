---
name: lit-search-jstor
description: 通过 Chrome DevTools MCP 操作 JSTOR 做人文社科文献检索。仅 Claude Code 可用。目前无现成 cookjohn 仓库,需自行实现或用 Zotero connector 曲线导入。
---

# lit-search-jstor

## 现实状况

- JSTOR **没有公开 REST API**(Data for Research 程序门槛高,研究者专用)
- 也没有现成的 Claude Skill
- Zotero 的 JSTOR translator 已经做得很好(浏览器插件一键存条目)

## 推荐做法(MVP)

**不要硬写 JSTOR 爬虫**。走曲线救国:

### 路线 A:Claire 在浏览器手动检索 + Zotero Connector 存入

1. `lit-query-builder` 生成 JSTOR 检索式并给 Claire 看
2. `lit-hunter` 提示 Claire:"我没法直接搜 JSTOR,请你用以下检索式手动搜,然后用 Zotero Connector 存入这个 collection: [name]。存完回复'已完成'"
3. `lit-hunter` 从 Zotero 读取该 collection → 映射到统一 schema
4. 后续流程(富化、去重、审阅)照常

### 路线 B:Chrome DevTools MCP 手动实现

如果 Claire 高频用 JSTOR,可仿 wos-skills 模式写:
- 登录 → 构造检索 URL → 解析结果页 DOM
- JSTOR 结果页相对稳定,DOM 解析可行
- 工程量中等

### 路线 C:通过 Constellate(JSTOR 的数据分析平台)

如果做大规模文本分析,用 `https://constellate.org`,它提供元数据导出。

## Schema 适配(路线 A)

Zotero 里的 JSTOR 条目:
| Zotero 字段 | 统一 schema |
|---|---|
| `title` | `title` |
| `creators` | `authors` |
| `publicationTitle` | `journal` |
| `ISSN` | `issn` |
| `date` | `publication_date` |
| `DOI`(JSTOR 文献大多有 stable URL,DOI 不一定) | `doi` |
| `abstractNote` | `abstract` |

`source_db` 填 `jstor`,`cited_by_count` 留空(JSTOR 不给,后续 `lit-enrich` 从 OpenAlex 补)。

## 当前状态

⚠️ 推荐走路线 A(人工 + Zotero 桥接),MVP 阶段不实现自动爬虫。
Claire 的人文社科检索需求可以通过 JSTOR + Zotero translator 满足 80% 场景。
