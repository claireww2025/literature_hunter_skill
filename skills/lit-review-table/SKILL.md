---
name: lit-review-table
description: 把去重后的文献记录渲染成可审阅的 HTML 表格。支持按分区/被引排序、快捷选择语("全选 Q1"、"全选中科院二区以上"、"全选 OA"),输出选中子集传给下游 Zotero 导出。两端兼容(Claude Code / Desktop 都能用 present_files 显示)。
---

# lit-review-table

## 在工作流中的位置

`lit-merge-dedupe` 输出 → **lit-review-table 渲染表格** → Claire 勾选 → `selected.json` → `lit-export-zotero`

这是第 6 步,**整个 7 步流程里最重要的人机交互点**:Claire 在这里对 100-200 条文献做"要 / 不要"的决策。

## 交互设计

### 第一次展示:HTML 表格

```
调用 render_table.py <merged.json> → 生成 review_<ts>.html
→ 用 present_files 给 Claire 看
→ Claire 在 HTML 里直接勾选复选框,或在聊天里发快捷语
```

### HTML 表格内容

| 列 | 说明 |
|---|---|
| ☑ | 复选框,默认不选 |
| # | 行号(用于快捷语引用) |
| 标题 | 点击展开摘要;标题下显示 "来源:OpenAlex, WoS, CNKI" |
| 作者 | 前 3 位,超出折叠 |
| 年 | |
| 期刊 | ISSN tooltip |
| 分区 | 三个 badge:`JCR Q1` / `SJR Q1` / `CAS 二区 [Top]` |
| 被引 | 合并值,hover 看各库原值 |
| OA | `📄 PDF` 可点击打开,或 `🔒` |
| DOI | 可点击跳转 |

### 默认排序

多级排序:
1. `quartile_jcr`(优先)/ `quartile_sjr` / `quartile_cas` 取最高分区
2. `cited_by_count` 降序
3. `year` 降序

可在 HTML 顶部下拉切换:按分区 / 按被引 / 按年 / 按来源库数(多库命中的优先)。

### 视觉分组

- **顶部高亮带**:Q1 或中科院一区的条目,背景浅金色,左侧竖条金色
- **灰底**:JCR/SJR/CAS 全部未查到分区的(可能是预印本、书章、博论)
- **红色角标**:`lit-merge-dedupe` 报告里的"可疑重复对"(Jaro-Winkler 0.85-0.92),Claire 要人工看是否合并

### Claire 的输入方式(两种并行)

**方式 A:HTML 里直接勾选**
- 勾选后点"导出选中"按钮 → 浏览器下载 `selected.json`
- Claire 把这个 JSON 丢回聊天,lit-hunter 接着走 Zotero 导出

**方式 B:聊天里发快捷语**(移动端或懒得下载时)

支持语法:

| 快捷语 | 效果 |
|---|---|
| `全选 Q1` | 勾选所有 JCR/SJR 任一 Q1 的 |
| `全选 Q1 Q2` | 勾选 Q1 + Q2 |
| `全选中科院二区以上` | 勾选 CAS 一区 + 二区 |
| `全选中科院 Top` | 勾选 cas_top=True 的 |
| `全选 OA` | 勾选有 oa_pdf_url 的 |
| `全选 2020 以后` | year ≥ 2020 |
| `全选 被引>50` | |
| `全选 CNKI` | 勾选命中 CNKI 的 |
| `全选 博论` | type=thesis |
| `加 3 7 12 #45` | 追加指定行号 |
| `去掉 3 7` | 取消指定行号 |
| `反选` | |
| `只要 Q1 且被引>20 且 2018以后` | 组合条件(AND) |
| `预览选中` | lit-hunter 重新渲染一份只含选中条目的表格 |
| `确认导出` | 触发 lit-export-zotero |

快捷语由 `lit-hunter` agent 解析后调用 `render_table.py --filter <expr> --input <merged.json> --output <selected.json>`。

## 输入契约

`render_table.py` 接收:

```bash
# 初次渲染(全部记录,都不选)
python render_table.py render <merged.json> <output.html>

# 按条件应用选中(用于快捷语)
python render_table.py filter <merged.json> --expr "q_any in Q1 and cited_by_count>20 and year>=2018" <selected.json>

# 应用手动勾选(来自 HTML 下载的 JSON)
python render_table.py apply <merged.json> --picks <picks.json> <selected.json>
```

## 输出契约

`selected.json`:结构同输入,但只包含被选中的条目(字段不变,方便下游直接用)。

## 实现要点

- **渲染器自包含**:HTML 内嵌所有 CSS/JS,不依赖外部 CDN(Claire 可能离线看)
- **中英文混排**:字体 stack 要含 `-apple-system, "PingFang SC", "Microsoft YaHei", sans-serif`
- **可疑重复对**:在表格顶部单独列一个 "疑似重复 (需人工判断)" 区块,每行两列对比
- **摘要折叠**:默认只显示 200 字,点击展开全文
- **分区 badge 颜色**:
  - Q1 / 一区:金色
  - Q2 / 二区:浅蓝
  - Q3 / 三区:浅灰
  - Q4 / 四区:深灰
  - Top:加个小红标

## 脚本位置

- `scripts/render_table.py`:渲染 + 过滤 + 选中子集
- `scripts/filter_lang.py`:快捷语 → Python 表达式(如 "全选 Q1" → `q_any == 'Q1'`)
