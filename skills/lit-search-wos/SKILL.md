---
name: lit-search-wos
description: 通过 Chrome DevTools MCP 操作 Web of Science 做文献检索。仅 Claude Code 可用。本 skill 是 cookjohn/wos-skills 的适配层。精检首选:支持 TS/TI/AU 字段、SCI/SSCI/CPCI edition 过滤、JIF + JCR 分区直接抓取。
---

# lit-search-wos(Web of Science 适配层)

## 前置依赖

```bash
git clone https://github.com/cookjohn/wos-skills.git /tmp/wos-skills
cp -r /tmp/wos-skills/skills/* .claude/skills/
cp -r /tmp/wos-skills/agents/* .claude/agents/

# 关键:用 Chrome 登录机构 WoS 账号(保持会话)
# 同时配置 .claude.json 防检测(详见原仓库 README)
```

**必须先有机构 WoS 订阅并用 Chrome 登录,否则抓不到完整字段。**

## 使用 cookjohn/wos-skills 的优势

原仓库已经做了最难的部分:
- ✓ 用 WoS 内部 API(`runQuerySearch`)而非 DOM 抓取,稳定
- ✓ 支持 SCI/SSCI/CPCI edition 过滤(Claire 做精检常用)
- ✓ 从详情页直接抓取 JIF + Five-Year IF + JCR Quartile(**比本地 SJR 表更权威**)
- ✓ 中文关键词自动翻译成英文

## 调用(通过 lit-hunter)

```
# Step 2 lit-query-builder 生成的 WoS query:
TS=("AI talent" OR "high-skilled migrant*")
AND TS=("return migration" OR "reverse brain drain")
AND TS=("Shanghai" OR "China")
AND PY=2015-2026

# lit-hunter 调用:
/wos-search <query> --edition "SCI,SSCI" --sort citations
```

## Schema 适配

| WoS 原字段 | 统一 schema |
|---|---|
| `title` | `title` |
| `authors` | `authors` |
| `source_title` | `journal` |
| `issn` / `e-issn` | `issn`(优先 e-issn) |
| `published_year` | `year` |
| `doi` | `doi` |
| `abstract` | `abstract` |
| `times_cited_wos` | `cited_by_count`(**同时写入** `cited_by_count_wos`) |
| `jcr_quartile` | **直接填** `quartile_sjr`(WoS 给的是 JCR,但 JCR 和 SJR 在四分位上口径接近,先放 sjr 字段占位,也可扩展 schema 加 `quartile_jcr` 字段) |
| `jif` | **新增字段** `impact_factor_jcr` |

### 分区字段特别说明

WoS 给的是**官方 JCR 分区**(比 SJR 权威),但统一 schema 目前只设计了 `quartile_sjr` 和 `quartile_cas` 两个字段。处理方案:

**推荐**:给 schema 加一个 `quartile_jcr` 字段,WoS 的结果优先填这里。
**暂行**:先填到 `quartile_sjr` 但在 `extras.quartile_source = "jcr"` 中标记来源。

Claire,你选哪种?我默认用前者(加新字段),避免混淆口径。

## 适用场景

- **精检英文文献**的首选
- 需要**严格引文统计**(做 meta-analysis 时)
- 需要 **JCR 官方分区**(很多学校只认 JCR,不认 SJR)

## 限制

- 每个机构每天有配额,别猛刷
- CAPTCHA 偶发,策略同 GS
- 没有 WoS 订阅的话本 skill 不可用,`lit-hunter` 会自动跳过并改推 OpenAlex
