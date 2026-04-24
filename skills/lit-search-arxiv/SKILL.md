---
name: lit-search-arxiv
description: 通过 arXiv 官方 API 检索预印本。返回 Atom XML 解析后的结果。适合 AI/ML/物理/经济学(econ.*)等领域的最新工作。免费无 key。
---

# lit-search-arxiv

## API 基础

- Endpoint: `http://export.arxiv.org/api/query`
- 返回 Atom XML
- 免费,建议 ≤ 1 req/3s

## 实现

```python
import feedparser, requests, time
from datetime import datetime, timezone

def search_arxiv(search_query, max_results=50, sort_by="relevance"):
    url = "http://export.arxiv.org/api/query"
    params = {
        "search_query": search_query,  # e.g. 'ti:"return migration" AND abs:AI'
        "max_results": max_results,
        "sortBy": sort_by,          # relevance / lastUpdatedDate / submittedDate
        "sortOrder": "descending"
    }
    r = requests.get(url, params=params, timeout=30)
    return feedparser.parse(r.text).entries

def parse_arxiv(e, query_str):
    arxiv_id = e.id.split("/abs/")[-1]
    pdf_url = next((l.href for l in e.links if l.get("title") == "pdf"), None)
    return {
        "title": e.title.replace("\n", " ").strip(),
        "authors": [a.name for a in e.authors],
        "journal": "arXiv",
        "issn": None,
        "year": int(e.published[:4]),
        "publication_date": e.published[:10],
        "doi": getattr(e, "arxiv_doi", None),
        "abstract": e.summary.replace("\n", " ").strip(),
        "cited_by_count": None,  # arXiv 不提供
        "source_db": "arxiv",
        "source_url": e.id,
        "type": "preprint",
        "oa_pdf_url": pdf_url,
        "oa_status": "green",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "search_query": query_str,
    }
```

## 查询语法

- 字段:`ti:`(title) `abs:`(abstract) `au:`(author) `cat:`(category) `all:`(全文)
- 布尔:`AND` `OR` `ANDNOT`
- 短语加引号

示例:
```
all:"return migration" AND abs:AI AND cat:econ.*
```

## 适用场景

Claire 的研究偏社科,arXiv 优先级中等,但 `econ.GN`(General Economics)和 `cs.CY`(Computers and Society)分类下有不少相关工作,值得常规纳入。
