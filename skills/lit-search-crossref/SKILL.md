---
name: lit-search-crossref
description: 通过 Crossref REST API 检索或补全文献元数据。主要用途是补 ISSN(用于分区查表)和验证 DOI。也可做主检索,但相关性排序弱于 OpenAlex / SS。
---

# lit-search-crossref

## API 基础

- Base: `https://api.crossref.org/works`
- 免费,polite pool 加 `mailto`
- 优势:DOI/ISSN 权威,覆盖期刊最全;**劣势**:相关性排序差,主检索不推荐

## 主要用法:按 DOI 批量补 ISSN

```python
import requests
from datetime import datetime, timezone

EMAIL = "claire@example.com"

def get_by_doi(doi):
    r = requests.get(
        f"https://api.crossref.org/works/{doi}",
        params={"mailto": EMAIL}, timeout=30
    )
    if r.status_code != 200: return None
    return r.json()["message"]

def extract_issn(msg):
    # Crossref 返回 ISSN 列表,优先电子版
    issn_list = msg.get("ISSN", [])
    issn_types = {x["type"]: x["value"] for x in msg.get("issn-type", [])}
    return issn_types.get("electronic") or issn_types.get("print") or \
           (issn_list[0] if issn_list else None)
```

## 次要用法:检索式搜索

```python
def search_crossref(query_bibliographic, max_results=50, from_year=None):
    params = {
        "query.bibliographic": query_bibliographic,
        "rows": min(max_results, 1000),
        "select": "DOI,title,author,issued,container-title,ISSN,"
                  "is-referenced-by-count,abstract,type",
        "mailto": EMAIL
    }
    if from_year:
        params["filter"] = f"from-pub-date:{from_year}-01-01"
    r = requests.get("https://api.crossref.org/works", params=params, timeout=30)
    return r.json()["message"]["items"]
```

## 解析

```python
def parse_crossref(item, query_str):
    issued = item.get("issued", {}).get("date-parts", [[None]])[0]
    year = issued[0] if issued and issued[0] else None
    authors = [
        f"{a.get('family','')}, {a.get('given','')}".strip(", ")
        for a in item.get("author", [])
    ]
    return {
        "title": (item.get("title") or [""])[0],
        "authors": authors,
        "journal": (item.get("container-title") or [""])[0],
        "issn": (item.get("ISSN") or [None])[0],
        "year": year,
        "publication_date": "-".join(str(x) for x in issued if x) if issued else None,
        "doi": item.get("DOI"),
        "abstract": item.get("abstract", ""),
        "cited_by_count": item.get("is-referenced-by-count", 0),
        "source_db": "crossref",
        "source_url": f"https://doi.org/{item['DOI']}",
        "type": item.get("type", "article"),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "search_query": query_str,
    }
```

## 使用建议

**不要把 Crossref 作为主检索库**,相关性很差。它的正确位置是:
1. `lit-enrich` 阶段:按 DOI 批量补 ISSN → 用于分区查表
2. 验证其他库返回的 DOI 是否有效
3. 偶尔作为最后兜底(当其他 API 都限流时)
