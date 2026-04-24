---
name: lit-search-semantic-scholar
description: 通过 Semantic Scholar Academic Graph API 检索文献。强项是 AI/CS 领域覆盖、引文图谱和 TLDR 自动摘要。免费,有限流(可申 API key 提速)。
---

# lit-search-semantic-scholar

## API 基础

- Base URL: `https://api.semanticscholar.org/graph/v1/paper/search`
- 免费,无 key 限流 100 req / 5min。申请 key 后额度大幅提升:https://www.semanticscholar.org/product/api

## 输入契约

```json
{
  "query": "AI talent return migration Shanghai",
  "year": "2015-2026",
  "fields_of_study": "Economics,Sociology",
  "max_results": 50
}
```

## 执行

```python
import requests
from datetime import datetime, timezone

API_KEY = None  # 若有 key,填这里

def search_ss(query, year=None, fos=None, max_results=50):
    url = "https://api.semanticscholar.org/graph/v1/paper/search"
    params = {
        "query": query,
        "limit": min(max_results, 100),
        "fields": "title,authors,year,publicationDate,venue,journal,"
                  "externalIds,abstract,citationCount,tldr,publicationTypes,"
                  "openAccessPdf"
    }
    if year: params["year"] = year
    if fos: params["fieldsOfStudy"] = fos
    headers = {"x-api-key": API_KEY} if API_KEY else {}
    r = requests.get(url, params=params, headers=headers, timeout=30)
    r.raise_for_status()
    return r.json().get("data", [])

def parse_ss(p, query_str):
    ext = p.get("externalIds") or {}
    j = p.get("journal") or {}
    return {
        "title": p.get("title", ""),
        "authors": [a["name"] for a in (p.get("authors") or [])],
        "journal": (p.get("venue") or j.get("name") or ""),
        "issn": None,  # SS 不直接给 ISSN,需靠 Crossref 补
        "year": p.get("year"),
        "publication_date": p.get("publicationDate"),
        "doi": ext.get("DOI"),
        "abstract": p.get("abstract") or (p.get("tldr") or {}).get("text") or "",
        "cited_by_count": p.get("citationCount", 0),
        "source_db": "semantic_scholar",
        "source_url": f"https://www.semanticscholar.org/paper/{p['paperId']}",
        "type": map_ss_type(p.get("publicationTypes")),
        "oa_pdf_url": (p.get("openAccessPdf") or {}).get("url"),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "search_query": query_str,
    }

def map_ss_type(types):
    if not types: return "article"
    if "JournalArticle" in types: return "article"
    if "Conference" in types: return "conference"
    if "Review" in types: return "article"
    if "Book" in types: return "chapter"
    return "article"
```

## 限流

无 key 下很容易触发 429。策略:
- 每 3 秒一次请求,不要猛刷
- 429 → sleep 60s 再试
- 连续 3 次 429 → 提示用户去申请 API key

## 适用场景

- **强项**:AI/ML/CS 领域,引文图谱,TLDR 自动摘要
- **弱项**:人文社科覆盖稀,中文文献几乎没有
- Claire 做 AI 人才流动研究 → 这个库应该是**主力之一**,TLDR 对快速摸底特别有用
