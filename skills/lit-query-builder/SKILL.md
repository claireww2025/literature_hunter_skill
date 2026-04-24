---
name: lit-query-builder
description: 把自然语言研究问题转换成多数据库方言的布尔检索式。用户输入研究问题或关键词意图后,此 skill 先推荐概念组 + 同义词扩展,再按目标数据库生成可编辑的布尔表达式,最后由用户确认。必须在实际调用任何 lit-search-* skill 之前使用。触发词:"帮我检索"、"找文献"、"查一下"、"做文献综述"、"研究问题是"、"综述"。
---

# lit-query-builder — 研究问题 → 多数据库布尔检索式

## 目标

把用户的一句话研究问题,转成**每个目标数据库的方言版检索式**,并让用户**在执行搜索前审阅编辑**。

## 工作流

### Step 1:概念拆解

把研究问题拆成 2-4 个**概念组(concept groups)**,每组给出 3-8 个同义词/近义词/上下位词。覆盖:
- 英文主术语 + 常见变体(复数、连字符变体、缩写)
- 中文主术语(若用户在做中文检索)
- 领域常用 jargon
- 相关邻近概念(仅加最多 2 个,避免过拟合)

**展示给用户的格式:**

```
研究问题:AI 人才返流对上海数字经济的影响

概念组 A(主体):
  EN: "AI talent" / "AI professional*" / "AI researcher*" / "high-skilled migrant*" / "STEM migrant*"
  ZH: 人工智能人才 / AI 人才 / 高技能移民 / 科技人才

概念组 B(行为):
  EN: "return migration" / "reverse brain drain" / "returnee*" / "repatriation"
  ZH: 海归 / 人才回流 / 返流 / 回国

概念组 C(空间/地点):
  EN: "Shanghai" / "China" / "Yangtze River Delta"
  ZH: 上海 / 长三角 / 中国

概念组 D(结果变量):
  EN: "digital economy" / "digital transformation" / "innovation"
  ZH: 数字经济 / 数字化转型 / 创新

→ 请确认/修改概念组(你可以增删同义词、调整概念组)
```

**必须暂停等用户反馈,不要直接进入 Step 2。**

### Step 2:按数据库方言生成布尔表达式

用户确认概念组后,按其选择的目标数据库,**逐个数据库**生成检索式。方言规则见下方[方言表](#数据库方言表)。

**展示给用户的格式(以 WoS 和 OpenAlex 为例):**

````
═══ Web of Science (Core Collection) ═══
TS=("AI talent" OR "AI professional*" OR "high-skilled migrant*")
AND TS=("return migration" OR "reverse brain drain" OR returnee*)
AND TS=("Shanghai" OR "China" OR "Yangtze River Delta")
AND TS=("digital economy" OR "digital transformation")
AND PY=2015-2026
AND DT=(Article OR Review)

═══ OpenAlex ═══
{
  "search": "AI talent return migration Shanghai digital economy",
  "filter": "from_publication_date:2015-01-01,type:article|review"
}

═══ CNKI (中国知网) ═══
主题:(人工智能人才 OR AI人才 OR 高技能移民)
AND 主题:(海归 OR 人才回流 OR 返流)
AND 主题:(上海 OR 长三角)
AND 主题:(数字经济 OR 数字化转型)

→ 这些检索式你要改哪里?确认无误后回复"确认执行"或指定修改。
````

**再次暂停等用户确认。** 不要跳过。

### Step 3:产出结构化任务单

用户最终确认后,输出一份 JSON 任务单,交给 `lit-hunter` agent 执行:

```json
{
  "research_question": "原问题原文",
  "concept_groups": {...},
  "queries": {
    "openalex":        {"search": "...", "filter": "..."},
    "semantic_scholar":{"query": "..."},
    "wos":             {"expression": "TS=(...) AND ..."},
    "cnki":            {"expression": "主题:(...)"}
  },
  "date_range": {"from": "2015-01-01", "to": "2026-12-31"},
  "max_per_db": 50,
  "confirmed_at": "ISO timestamp"
}
```

---

## 数据库方言表

| 数据库 | 字段语法 | 通配符 | 布尔 | 特殊点 |
|---|---|---|---|---|
| **OpenAlex** | REST 参数:`search=`、`filter=` | 不支持 `*`,用全文搜 | `AND` 隐含 | 用 `filter=concepts.id:...` 可精确限概念 |
| **Semantic Scholar** | `query=` 全文 | 不支持 | 空格=AND | 无复杂布尔,简化成 2-3 个核心关键词 |
| **Crossref** | `query.bibliographic=`、`query.author=` | 不支持 | 空格 | 主要用于补元数据,不做主检索 |
| **arXiv** | `ti:` `abs:` `au:` `cat:` | `?`、`*` | `AND`/`OR`/`ANDNOT` | 区分大小写字段标签 |
| **Google Scholar** | `allintitle:` `author:` `source:` | 不支持 | 隐含 AND,引号=精确 | **不支持括号深层布尔**,尽量简化 |
| **Web of Science** | `TS=` 主题 `TI=` 标题 `AU=` 作者 `SO=` 期刊 `PY=` 年 `DT=` 类型 | `*` `?` `$` | `AND`/`OR`/`NOT`/`NEAR/n` | 严格区分字段 |
| **Scopus** | `TITLE-ABS-KEY()` `AUTH()` `SRCTITLE()` `PUBYEAR` | `*` `?` | `AND`/`OR`/`AND NOT`/`W/n` `PRE/n` | 用 `TITLE-ABS-KEY` 等价 WoS `TS=` |
| **CNKI** | `主题:` `篇名:` `作者:` `刊名:` `关键词:` | 不稳定,避免 | `AND`/`OR`/`NOT` 或 `并含`/`或含`/`不含` | 中英文混检用主题 |
| **JSTOR** | `ti:` `au:` `so:` | `*` `?` | `AND`/`OR`/`NOT` | 人文社科偏好,提短语加引号 |
| **PQDT** | `ALL()` `TI()` `AU()` `DEG()`(学位) | `*` `?` | `AND`/`OR`/`NOT`/`NEAR/n` | 加 `DEG(Ph.D.)` 过滤博论 |

## 质量检查清单(生成检索式前自查)

- [ ] 每个概念组都至少出现在 1 个库的检索式里
- [ ] 专有名词、带连字符词、多词术语加了引号
- [ ] WoS/Scopus 检索式里正确使用了字段标签(`TS=`/`TITLE-ABS-KEY`)
- [ ] Google Scholar 检索式已简化为不超过 3 层括号(GS 对复杂布尔支持差)
- [ ] CNKI 检索式既含中文也含英文(便于命中中英混文)
- [ ] 时间范围合理(默认近 10 年,用户可改)

## 反模式(避免)

- ❌ 直接把 WoS 的 `TS=(...) AND TS=(...)` 原封不动丢给 Google Scholar——GS 会崩
- ❌ 概念组里堆 10+ 个同义词——召回噪声大,用户难编辑
- ❌ 跳过 Step 1/Step 2 的人工确认——违反用户明确要求的"可编辑版本"
- ❌ 在检索式里用 `*` 却没确认数据库支持——OpenAlex/SS/GS 都不支持
