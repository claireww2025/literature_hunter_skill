---
name: lit-merge-dedupe
description: 跨数据库合并文献记录并去重。策略:DOI 优先精确匹配,无 DOI 时用规范化标题 + 第一作者姓 + 年份组合,最后兜底 Jaro-Winkler > 0.92。保留各数据库原始被引数。两端兼容。
---

# lit-merge-dedupe

## 核心思路

Claire 同一篇文献可能在 4-5 个库里都命中。合并的目标:
1. **同一文献只出现一次**(便于审阅)
2. **保留所有命中来源**(知道它在哪些库被索引)
3. **保留各库原始被引数**(JCR/SJR/CNKI 口径不同,不能简单加和)
4. **合并其他字段时取"最完整版"**(摘要取最长的,分区取最权威的)

## 去重算法

### Layer 1:DOI 精确匹配

```python
def norm_doi(doi):
    if not doi: return None
    doi = doi.strip().lower().replace("https://doi.org/", "").replace("doi:", "")
    return doi or None
```

DOI 去重覆盖率一般 60-80%。

### Layer 2:无 DOI 时,规范化标题 + 作者 + 年

```python
import re, unicodedata

STOPWORDS = {"a", "an", "the", "of", "and", "or", "in", "on", "for", 
             "with", "to", "from", "at", "by", "is", "are"}

def norm_title(t):
    if not t: return ""
    t = unicodedata.normalize("NFKD", t).lower()
    t = re.sub(r"[^\w\s\u4e00-\u9fff]", " ", t)  # 保留中文
    tokens = [w for w in t.split() if w not in STOPWORDS and len(w) > 1]
    return " ".join(tokens)

def first_author_lastname(authors):
    if not authors: return ""
    a = authors[0]
    # "Smith, John" → "smith"
    # "John Smith" → "smith"
    # "张三" → "张"(中文作者取姓,假设姓在前)
    if "," in a:
        return a.split(",")[0].strip().lower()
    parts = a.strip().split()
    if parts and re.match(r"^[\u4e00-\u9fff]+$", parts[0]):
        return parts[0][0]  # 中文姓
    return parts[-1].lower() if parts else ""
```

组合主键:`(norm_title, first_author_lastname, year)`。

### Layer 3:模糊匹配兜底(Jaro-Winkler)

对 Layer 1 + 2 都没匹配上的记录,做两两比较:
- `norm_title` 之间 Jaro-Winkler > 0.92 → 疑似同一篇
- 且年份差 ≤ 1(同一篇预印本→期刊可能跨年)
- 且至少一个作者姓氏重合

```python
from rapidfuzz.distance import JaroWinkler

def fuzzy_match(rec_a, rec_b):
    sim = JaroWinkler.similarity(
        norm_title(rec_a["title"]),
        norm_title(rec_b["title"])
    )
    if sim < 0.92: return False
    if abs((rec_a.get("year") or 0) - (rec_b.get("year") or 0)) > 1: return False
    a_surnames = {first_author_lastname([x]) for x in (rec_a.get("authors") or [])}
    b_surnames = {first_author_lastname([x]) for x in (rec_b.get("authors") or [])}
    return bool(a_surnames & b_surnames)
```

**Layer 3 较贵,只对 Layer 1+2 未合并的剩余集合跑**,避免 O(N²) 爆炸。

## 字段合并规则

```python
def merge_group(records):
    """把一组已认定为同一文献的记录合并成一条"""
    out = {
        "title": longest(r.get("title") for r in records),
        "authors": most_complete_authors(records),  # 取 len 最大的
        "journal": first_non_empty(r.get("journal") for r in records),
        "issn": first_non_empty(r.get("issn") for r in records),
        "year": mode_or_first(r.get("year") for r in records),
        "publication_date": first_non_empty(r.get("publication_date") for r in records),
        "doi": first_non_empty(r.get("doi") for r in records),
        "abstract": longest(r.get("abstract") for r in records),
        "type": first_non_empty(r.get("type") for r in records),
        
        # 来源合并:数组
        "source_dbs": sorted({r["source_db"] for r in records}),
        "source_urls": {r["source_db"]: r.get("source_url") for r in records},
        
        # 被引数:各库原值 + 合并值(取 max)
        "cited_by_count": max((r.get("cited_by_count") or 0) for r in records),
        "cited_by_by_db": {r["source_db"]: r.get("cited_by_count") for r in records},
        
        # 分区:优先级 JCR > SJR > CAS(各自独立字段)
        "quartile_sjr": first_non_empty(r.get("quartile_sjr") for r in records),
        "quartile_cas": first_non_empty(r.get("quartile_cas") for r in records),
        "quartile_jcr": first_non_empty(r.get("quartile_jcr") for r in records),  # 来自 WoS
        "cas_top": any(r.get("cas_top") for r in records),
        
        # OA
        "oa_pdf_url": first_non_empty(r.get("oa_pdf_url") for r in records),
        "oa_status": first_non_empty(r.get("oa_status") for r in records),
        
        # 审计
        "retrieved_at": max((r.get("retrieved_at") or "") for r in records),
        "search_query_by_db": {r["source_db"]: r.get("search_query") for r in records},
    }
    return out
```

## 输出

- 合并后的 `merged.json`(去重后的主表)
- `dedupe_report.json`(审计报告):
  ```json
  {
    "input_total": 213,
    "merged_total": 147,
    "by_layer": {"doi": 45, "tri_key": 18, "fuzzy": 3},
    "suspicious_groups": [...],  // Jaro-Winkler 0.85-0.92 的可疑对,需 Claire 人工判断
    "by_source": {"openalex": 47, "wos": 38, ...}
  }
  ```

## 可疑组的处理

Jaro-Winkler 在 0.85-0.92 之间的,不自动合并,但列出来让 Claire 在 Step 6 表格中看到并手动处理。表格里把这类标红提示:"疑似与第 N 行重复,点击合并"。

## 完整脚本见

`scripts/dedupe.py`
