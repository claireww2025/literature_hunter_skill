# 统一文献记录 Schema

所有 `lit-search-*` skill **必须**返回符合此 schema 的记录列表。
`lit-enrich` 负责填充 `quartile_*`、`oa_pdf_url`、`oa_status` 字段。
`lit-merge-dedupe` 基于 `doi` + 规范化标题做去重。

## 字段定义

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `title` | string | ✓ | 论文标题,原语言 |
| `authors` | string[] | ✓ | 作者列表,"Last, First" 格式优先 |
| `journal` | string | ○ | 期刊/会议名;预印本填 "arXiv" 等 |
| `year` | int | ○ | 出版年 |
| `publication_date` | string | ○ | ISO 8601,如 "2024-03-15" |
| `doi` | string | ○ | 原始 DOI,不带 `https://doi.org/` 前缀 |
| `abstract` | string | ○ | 摘要,原语言 |
| `cited_by_count` | int | ○ | 被引次数(各库定义不同,见下) |
| `source_db` | enum | ✓ | `openalex`/`semantic_scholar`/`arxiv`/`crossref`/`gs`/`wos`/`scopus`/`cnki`/`jstor`/`pqdt` |
| `source_url` | string | ○ | 原记录 URL |
| `issn` | string | ○ | 期刊 ISSN,用于分区查表 |
| `type` | enum | ○ | `article`/`chapter`/`thesis`/`preprint`/`conference` |
| `retrieved_at` | string | ✓ | ISO 8601 UTC 时间戳 |
| `search_query` | string | ✓ | 本次检索用的实际查询串(用于审计) |
| `quartile_sjr` | string | ○ | `Q1`/`Q2`/`Q3`/`Q4`,由 lit-enrich 填 |
| `quartile_cas` | string | ○ | `一区`/`二区`/`三区`/`四区`,由 lit-enrich 填 |
| `cas_top` | bool | ○ | 是否中科院 Top 期刊 |
| `oa_pdf_url` | string | ○ | 合法免费 PDF URL,由 Unpaywall 填 |
| `oa_status` | enum | ○ | `gold`/`green`/`bronze`/`hybrid`/`closed` |

## 被引次数口径说明

- OpenAlex / Semantic Scholar:全网累计引用(推荐作为主口径)
- WoS:仅 WoS Core Collection 内引用
- Scopus:Scopus 索引内引用
- Google Scholar:最宽,包含灰文献(注意不是同一口径)
- CNKI:CNKI 内引用

**合并后保留最大值,但在原始记录里各自保留** `cited_by_count_<source>`。

## 去重主键优先级

1. `doi`(去 prefix、lowercase 后精确匹配)
2. 若无 DOI,用 `normalized_title + first_author_lastname + year` 组合
3. 规范化标题:去标点、lowercase、去停用词后 Jaro-Winkler > 0.92 判同
