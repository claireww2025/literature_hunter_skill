---
name: lit-search-openalex
description: 通过 OpenAlex REST API 检索学术文献。返回符合统一 schema 的结果列表。无需 API key(polite pool 可加 email)。适合主检索,覆盖广、引文网络全、免费。触发条件:lit-hunter 编排流程中需要跑 OpenAlex 检索,或用户直接要求"用 OpenAlex 搜"。
---

# lit-search-openalex

## API 基础

- Base URL: `https://api.openalex.org/works`
- 无需 API key。**强烈建议**在 User-Agent 或 `mailto` 参数加邮箱进入 polite pool,限流更宽松。
- 文档:https://docs.openalex.org/

## 输入契约

由 `lit-query-builder` 传入:

```json
{
  "search": "AI talent return migration Shanghai digital economy",
  "filter": "from_publication_date:2015-01-01,type:article|review",
  "max_results": 50
}
```

## 执行步骤

### 1. 构造请求

```python
import requests, time
from datetime import datetime, timezone

EMAIL = "claire@example.com"  # 填 Claire 的邮箱进入 polite pool

def search_openalex(search: str, filter_str: str = "", max_results: int = 50):
    url = "https://api.openalex.org/works"
    params = {
        "search": search,
        "filter": filter_str,
        "per-page": min(max_results, 200),
        "mailto": EMAIL,
        "select": "id,doi,title,authorships,publication_year,publication_date,"
                  "primary_location,cited_by_count,abstract_inverted_index,type,"
                  "biblio,open_access,concepts"
    }
    r = requests.get(url, params=params, timeout=30)
    r.raise_for_status()
    return r.json()["results"][:max_results]
```

### 2. 解析为统一 schema

```python
def parse_openalex_work(w: dict, query_str: str) -> dict:
    # 还原 abstract(OpenAlex 用 inverted index 存)
    abstract = reconstruct_abstract(w.get("abstract_inverted_index"))
    
    authors = [a["author"]["display_name"] for a in w.get("authorships", [])]
    
    primary = w.get("primary_location") or {}
    source = primary.get("source") or {}
    
    return {
        "title": w.get("title", ""),
        "authors": authors,
        "journal": source.get("display_name", ""),
        "issn": (source.get("issn_l") or (source.get("issn") or [None])[0]),
        "year": w.get("publication_year"),
        "publication_date": w.get("publication_date"),
        "doi": (w.get("doi") or "").replace("https://doi.org/", "") or None,
        "abstract": abstract,
        "cited_by_count": w.get("cited_by_count", 0),
        "source_db": "openalex",
        "source_url": w.get("id"),
        "type": map_type(w.get("type")),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "search_query": query_str,
    }

def reconstruct_abstract(inv_idx):
    if not inv_idx: return ""
    positions = [(pos, word) for word, ps in inv_idx.items() for pos in ps]
    positions.sort()
    return " ".join(w for _, w in positions)

def map_type(t):
    return {"article": "article", "book-chapter": "chapter",
            "dissertation": "thesis", "preprint": "preprint"}.get(t, "article")
```

### 3. 存档原始响应

```python
import json, pathlib
ts = int(time.time())
path = pathlib.Path(f"/mnt/user-data/outputs/raw_openalex_{ts}.json")
path.write_text(json.dumps(results, ensure_ascii=False, indent=2))
```

### 4. 返回给 agent

```json
[
  {"title": "...", "authors": [...], ...},
  ...
]
```

## 限流策略

- polite pool: 100,000 requests/day,10 requests/sec(加 mailto)
- 无 mailto:共享池,更严格
- 遇 429 → 指数退避:1s, 2s, 4s, 8s

## 常用 filter 速查

| 意图 | filter 值 |
|---|---|
| 近 10 年 | `from_publication_date:2015-01-01` |
| 只要期刊论文和综述 | `type:article|review` |
| 排除预印本 | `type:!preprint` |
| 只要开放获取 | `is_oa:true` |
| 指定概念 ID | `concepts.id:C2984842619`(需先查 concept ID) |
| 被引 ≥ 10 | `cited_by_count:>10` |

## 注意

- `abstract_inverted_index` 必须重构才能变成人类可读文本
- `doi` 字段带 `https://doi.org/` 前缀,要剥掉
- 作者单位用 `authorships[].institutions` 获取,本 skill 未取,如需要自行扩展
