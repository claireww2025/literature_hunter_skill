# HANDOFF — 给下一个 Claude 窗口的接续指令

> **状态**:v0.1 已完成(2026-04-24)。下次对话是**扩展工作**或**实战使用**,不是补丁完成。

---

## 操作流程(给 Claire)

1. 开一个**新的 Claude 对话**(建议用 Claude Opus 4.7)
2. 把 `literature-hunter.zip` 上传
3. 把下面 "=== 粘贴区开始 ===" 到 "=== 粘贴区结束 ===" 之间的内容**完整复制粘贴**作为第一条消息
4. Claude 会自动读包、理解状态、根据你的新需求干活

---

## === 粘贴区开始 ===

你好。我上传的 `literature-hunter.zip` 是一个我和前一个 Claude 一起做的 Claude Skills 文献检索工作流包(v0.1 已完成)。我现在要么想**扩展它**,要么想**实际用它检索文献**。

**请你先做的事:**

1. 解压 zip
2. 按顺序读:
   - `README.md`(整体架构)
   - `docs/SCHEMA.md`(统一数据规范)
   - `agents/lit-hunter.md`(7 步编排流程)
   - 如果我要扩展具体 skill,读对应的 `SKILL.md`
3. 粗扫 `skills/` 下每个 `SKILL.md` 的 frontmatter(不用细读正文)

读完后,**不要急着动手**。先跟我确认:

- 你理解 v0.1 已完成的 15 个 skill 覆盖哪些数据库
- 你注意到 3 个未完全实现的点(Scopus 爬虫版、JSTOR/PQDT 半自动、中科院分区表待我整理)
- 我这次的需求你理解对了(扩展?实战?填数据?)

确认后再动手。

---

## 我是谁

我是 Claire,人文地理学博士生,研究 AI 人才流动、跨国迁移、海归资本转换。
我用这套 skill 的两个场景:
- **精检**:写论文做综述,要 WoS/Scopus 严格布尔 + 分区
- **摸底**:启动新方向,要 GS/OpenAlex 广度扫描

我两个客户端都用(Claude Code + Desktop),skill 做了两端兼容设计。

---

## v0.1 已经做完的核心决定(不要推翻)

1. **架构**:借鉴 cookjohn/gs-skills + wos-skills + cnki-skills 的骨架,加了三层:
   - 前加 `lit-query-builder`(研究问题 → 方言布尔式,人工确认)
   - 中加 `lit-enrich` + `lit-merge-dedupe`(跨库富化去重)
   - 后加 `lit-review-table` + `lit-export-zotero`(HTML 审阅 + Zotero 推送)

2. **API 优先、爬虫兜底的混合策略**:
   - API 类(OpenAlex/SS/arXiv/Crossref)→ 两端都能跑
   - 爬虫类(GS/WoS/CNKI)→ 仅 Claude Code,直接复用 cookjohn 仓库做适配层
   - 桥接类(JSTOR/PQDT)→ Zotero Connector 半手动

3. **统一 schema**:所有 `lit-search-*` skill 必须返回 `docs/SCHEMA.md` 定义的字段。

4. **中文快捷语**:lit-review-table 支持"全选 Q1"、"全选中科院二区以上"、"全选 OA"等中文快捷语,已有 12 个单元测试全部通过。

5. **Zotero 推送**:优先走 Connector API(localhost:23119),失败降级为 RIS+BibTeX 文件。

---

## v0.1 未覆盖 / 需要我做的

### 我需要手动整理的数据

- **本地 SJR 分区表**(`data/sjr_journals.csv`)— 去 scimagojr.com 底部下载
- **本地中科院分区表**(`data/cas_2023.csv`)— 格式见 `lit-enrich/SKILL.md`

### 未来可能扩展

- **Scopus 爬虫版**(当前只有 API 路线,需 Elsevier API key)
- **IEEE Xplore**(可适配 cookjohn/ieee-skills)
- **ScienceDirect**(可适配 cookjohn/sd-skills)
- **引文网络展开**(给一篇核心文献,抓 citing + references)
- **双语自动翻译**(中英混检时单侧输入自动生成另一侧)
- **订阅监控**(每周自动跑保存的检索式)

---

## 我这次的典型需求可能是

A. **整理分区表**:"帮我整理我常用领域的中科院分区表"(需要你列出推荐期刊 + 给我 CSV 模板)

B. **扩展新数据库**:"加一个 XXX 数据库" → 仿 openalex 或 cnki 写新 skill

C. **实战检索**:"帮我用 lit-hunter 真跑一次,研究问题是 XXX" → 走完 7 步流程

D. **Bug 修复**:"跑 XXX 脚本报错了" → 根据错误信息修

E. **文档改进**:"这个 SKILL.md 描述不对" → 更新

F. **部署打包**:"把这个 skill pack 真的装到我的 Claude Code 里" → 照 README 安装步骤

---

## 不要做的事

- ❌ 重写已完成的核心文件(`SCHEMA.md`, `lit-hunter.md`, 已有的 15 个 SKILL.md)除非我明确要求
- ❌ 给 JSTOR/PQDT 硬写爬虫 — 走 Zotero 桥接是 v0.1 的明确决策
- ❌ 在 Desktop 端尝试调用 Chrome DevTools MCP(不存在)
- ❌ 把本地 CSV 分区数据 hardcode 进脚本 — 必须从 `data/*.csv` 加载

---

## 技术细节速查

- **polite pool email**:所有 SKILL.md 里的 `EMAIL = "claire@example.com"` 是占位符,实际使用前要替换
- **数据路径约定**:
  - 原始检索 → `/mnt/user-data/outputs/raw_<db>_<ts>.json`
  - 富化后 → `/mnt/user-data/outputs/enriched_<ts>.json`
  - 去重后 → `/mnt/user-data/outputs/merged_<ts>.json`
  - 审阅表 → `/mnt/user-data/outputs/review_<ts>.html`
  - 选中 → `/mnt/user-data/outputs/selected_<ts>.json`
  - 分区表 → `data/sjr_journals.csv`、`data/cas_2023.csv`
- **Zotero Connector API**:`http://localhost:23119/connector/saveItems`
- **Schema 坑点**:OpenAlex 的 abstract 是 inverted index(须重构);GS 的 snippet 不是 abstract,要标 `[snippet only]`
- **示例数据**:`examples/sample_merged.json`(5 条样本,用来跑 demo)

---

## 快速自检(新 Claude 读完后可以自己跑)

```bash
# 端到端 demo(5 条样本 → 去重 → HTML → 快捷语过滤 → RIS/BibTeX)
cd literature-hunter
python skills/lit-merge-dedupe/scripts/dedupe.py \
    examples/sample_merged.json /tmp/deduped.json /tmp/dedupe_report.json
python skills/lit-review-table/scripts/render_table.py \
    render /tmp/deduped.json /tmp/review.html --report /tmp/dedupe_report.json
python skills/lit-review-table/scripts/render_table.py \
    filter /tmp/deduped.json --expr "全选 Q1 或 全选中科院二区以上" /tmp/selected.json
python skills/lit-export-zotero/scripts/push_to_zotero.py \
    /tmp/selected.json --file-only --out-dir /tmp
```

能跑通证明环境 OK。

---

## === 粘贴区结束 ===

以上就是给下一个 Claude 的完整上下文。Claire 照 4 步操作即可。
