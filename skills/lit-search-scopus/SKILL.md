---
name: lit-search-scopus
description: 通过 Chrome DevTools MCP 操作 Scopus 做文献检索。仅 Claude Code 可用。注意:目前没有现成的 cookjohn 仓库适配 Scopus,此 skill 需要仿照 wos-skills 的模式自行实现。建议在完整实现前,**先用 Elsevier 官方 Scopus API(有 API key 更好)**。
---

# lit-search-scopus

## 选择一条路(推荐 API)

### 路线 A(推荐):Scopus Search API

```
https://api.elsevier.com/content/search/scopus?query=...&apiKey=<KEY>
```

- 要申请 Elsevier API key(免费,但机构绑定)
- 返回 JSON,含 DOI/ISSN/citations/subject-area
- **不需要 Chrome 自动化,稳**

```python
import requests

def search_scopus(query, api_key, max_results=50):
    r = requests.get(
        "https://api.elsevier.com/content/search/scopus",
        params={
            "query": query,         # e.g. TITLE-ABS-KEY("AI talent" AND ...)
            "count": min(max_results, 25),
            "view": "COMPLETE",
            "apiKey": api_key,
        },
        timeout=30
    )
    r.raise_for_status()
    return r.json()["search-results"]["entry"]
```

### 路线 B:Chrome DevTools MCP(仿 wos-skills)

如果没 API key,仿照 `cookjohn/wos-skills` 的模式写:
- 登录 Scopus → 用 `evaluate_script` 调 Scopus 内部 API
- 解析 JSON 结果

工程量大约等同于 wos-skills 的 60%。如果 Claire 要长期用,值得投入。

## Schema 适配

| Scopus 字段 | 统一 schema |
|---|---|
| `dc:title` | `title` |
| `dc:creator` + `author`(数组) | `authors` |
| `prism:publicationName` | `journal` |
| `prism:issn` / `prism:eIssn` | `issn` |
| `prism:coverDate` | `publication_date`、`year` |
| `prism:doi` | `doi` |
| `dc:description` | `abstract` |
| `citedby-count` | `cited_by_count`、`cited_by_count_scopus` |

## CiteScore 分区

Scopus 本身提供 **CiteScore** 和每个 `Subject Area` 的 percentile。换算成四分位:
- Percentile ≥ 75 → Q1
- 50-75 → Q2
- 25-50 → Q3
- < 25 → Q4

填入 `quartile_scopus`(新字段,区别于 `quartile_sjr` 和 `quartile_jcr`)。

## 当前状态

⚠️ 此 skill 尚未完整实现,MVP 阶段建议:
- Claire 如果有 Elsevier API key → 用路线 A 的 Python 脚本
- 暂时没有 → 在 `lit-hunter` 中跳过 Scopus,用 WoS + OpenAlex 替代
- Scopus 和 WoS 重叠度高(80%+),缺一个不致命
