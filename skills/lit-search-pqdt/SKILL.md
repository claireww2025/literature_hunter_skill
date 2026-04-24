---
name: lit-search-pqdt
description: 通过 Chrome DevTools MCP 操作 ProQuest Dissertations & Theses (PQDT) 检索博士论文。仅 Claude Code 可用。主要场景:找同类博论看研究空白。无现成 cookjohn 仓库,走 Zotero 桥接或自实现。
---

# lit-search-pqdt

## 为什么 Claire 需要这个

博论是**看研究空白**的最佳来源——博士会把领域的 gap 写得最清楚。对 Claire 这种要确定"AI 人才返流"研究定位的博士生,PQDT 是高价值信源。

## 现实状况

- ProQuest 没有公开 REST API
- 访问需要机构订阅
- 有 XML 导出功能(从网页)

## 推荐做法:Zotero 桥接(同 JSTOR)

1. `lit-query-builder` 生成 PQDT 检索式,关键是加 `DEG(Ph.D.)` 限定博论
2. 让 Claire 在浏览器手动搜 + 用 Zotero Connector 存入
3. 回读 Zotero collection → 映射到 schema

## 检索策略(重点)

PQDT 检索的特点是 **"同类博论更重要,而非最新博论"**:

```
# 默认建议
ALL("AI talent" OR "high-skilled migrant") 
AND ALL("return migration" OR "returnee")
AND DEG(Ph.D.)
# 不加年份限制,或者放到近 20 年(博论更新慢)
```

## Schema 适配

```python
{
    "title": "...",
    "authors": ["作者姓名"],           # 博论只有一个作者
    "journal": "ProQuest Dissertations and Theses Global",
    "year": 2023,
    "doi": None,                       # 博论常无 DOI
    "type": "thesis",                  # ← 关键:区别于 article
    "source_db": "pqdt",
    "extras": {
        "degree": "Ph.D.",
        "institution": "Harvard University",
        "advisor": "..."               # PQDT 有,Zotero translator 会存
    }
}
```

## 在 Claire 工作流里的位置

PQDT 结果**不参与主表的去重合并**(博论跟期刊论文不是同一维度),单独成一张表:
- 主表:期刊/会议/预印本论文(OpenAlex + WoS + CNKI + ...)
- 博论表:PQDT 结果 + CNKI 里的博论(CNKI 博论库可以单独搜)

这样她在 Step 6 审阅时两张表分别处理,分别导入 Zotero 不同 collection。

## 当前状态

⚠️ MVP 阶段:走 Zotero 桥接。
Claire 要不要我在后续版本里实现一个 "Zotero collection 回读" 小工具?会比较通用,JSTOR/PQDT/任何手动抓的内容都能复用。
