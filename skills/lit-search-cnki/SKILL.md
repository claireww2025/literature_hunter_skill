---
name: lit-search-cnki
description: 通过 Chrome DevTools MCP 操作 CNKI(中国知网)做中文文献检索。仅 Claude Code 可用。本 skill 是 cookjohn/cnki-skills 的适配层。Claire 做中文文献(特别是关于中国本土 AI 人才政策、上海、长三角)时的主力库。
---

# lit-search-cnki(CNKI 适配层)

## 前置依赖

```bash
git clone https://github.com/cookjohn/cnki-skills.git /tmp/cnki-skills
cp -r /tmp/cnki-skills/skills/* .claude/skills/
cp -r /tmp/cnki-skills/agents/* .claude/agents/

# Chrome 登录 CNKI(机构账号或个人会员),保持会话
```

## cookjohn/cnki-skills 提供的能力

原仓库有 10 个子 skill,我们用到其中 4 个:
- `cnki-search`:主题/关键词检索
- `cnki-parse-results`:解析结果页
- `cnki-navigate-pages`:翻页
- `cnki-paper-detail`:详情页抓完整摘要(列表页摘要常被截断)

## 调用方式

```
# Step 2 生成的 CNKI query:
主题:(人工智能人才 OR AI人才 OR 高技能移民)
AND 主题:(海归 OR 人才回流 OR 返流)
AND 主题:(上海 OR 长三角)

# lit-hunter 调用:
/cnki-search <query> --sort cited_desc --years 2015-2026
```

## Schema 适配

| CNKI 原字段 | 统一 schema |
|---|---|
| `题名` | `title`(保留中文) |
| `作者` | `authors` |
| `来源`(如"管理世界") | `journal` |
| `ISSN`(从详情页或刊物页) | `issn` |
| `发表时间` | `publication_date`、`year` |
| `DOI`(部分期刊有,多数无) | `doi` |
| `摘要` | `abstract`(中文) |
| `被引频次` | `cited_by_count`、`cited_by_count_cnki` |
| `CSSCI / 北大核心 / 中文核心`等标识 | **新字段** `cn_indexing`(数组,如 `["CSSCI", "北大核心"]`) |
| `学科` | 写入 `extras.cnki_subject` |

## 中文期刊分区

CNKI **不给**中科院分区,需要靠 `lit-enrich`:
- 通过 ISSN 查本地中科院表 → 填 `quartile_cas` 和 `cas_top`
- 中文期刊在 SJR 表里大多查不到(SJR 基于 Scopus),所以 `quartile_sjr` 常为空
- `cn_indexing`(CSSCI / 北大核心)是中文文献最重要的质量信号,一定要抓

## 常见坑

### 摘要截断

CNKI 搜索结果页的摘要常被截断("..."结尾)。**处理**:
- 如果命中结果 < 20 条,进详情页抓完整摘要(调 `cnki-paper-detail`)
- 如果 > 20 条,先拿列表页的摘要,Claire 在 Step 6 勾选后再批量抓详情

### CAPTCHA 和会话

- CNKI 对自动化检测严格,搜 5-10 次后可能要验证
- 保持 Chrome 同一会话,不要频繁登出
- 机构 IP 会话比个人会员稳定

### 作者拼音/英文化

CNKI 有些期刊(特别是英文版中文期刊)作者字段是拼音,去重时要小心。
Claire 可以在 Step 5 去重预览时手动合并。
