---
name: lit-export-zotero
description: 把选中的文献记录推送到 Zotero(通过 Connector API localhost:23119)。把富化字段(JCR/SJR/CAS 分区、Top、OA URL)写入 Zotero extra 字段或 tags。失败降级为导出 RIS + BibTeX 文件。两端兼容。
---

# lit-export-zotero

## 工作流位置

`lit-review-table` 输出 `selected.json` → **本 skill 推送到 Zotero** → Claire 在 Zotero 里看到条目。

## 前置条件

- Zotero 桌面端在运行(Zotero 7+)
- Connector API 监听在 `localhost:23119`(默认)
- 启动后任意浏览器访问 `http://localhost:23119/connector/ping` 应返回 "Zotero"

如果 Zotero 没开 → 降级为文件导出(RIS + BibTeX)。

## 两种推送模式

### 模式 A:推到当前 Zotero 选中的 collection

这是最简单的方式。Claire 在 Zotero 左侧点一个 collection 让它高亮 → 脚本把条目推进去。

### 模式 B:自动建新 collection

命名规则:`<研究问题前20字>_<YYYYMMDD>`
例:`AI人才返流对上海数字经济_20260424`

⚠ **Zotero Connector API 无法直接创建 collection**,只能推到"当前选中的"。所以模式 B 的实现是:
1. 生成条目的同时,提示 Claire 在 Zotero 里手动建 collection 并选中
2. 等 Claire 回复"已建好"后,脚本再推

或者用更干净的方案:**只推条目**(进入默认库),然后让 Claire 手动拖进 collection。

## 富化字段去哪

Zotero 条目的字段映射:

| 统一 schema 字段 | Zotero 字段 |
|---|---|
| title | title |
| authors | creators(parse 成 firstName/lastName)|
| journal | publicationTitle |
| issn | ISSN |
| year | date(ISO 格式优先)|
| doi | DOI |
| abstract | abstractNote |
| source_url | url |
| type | itemType(thesis → `thesis`,preprint → `preprint`,其他 → `journalArticle`)|
| quartile_jcr/sjr/cas | **extra 字段**(格式见下)|
| cas_top | **extra 字段** + tag `CAS-Top` |
| oa_pdf_url | **另存为 attachment**(linked URL)|
| source_dbs | tags(如 `src:openalex`, `src:wos`)|
| cited_by_count | extra: `Citations: 47` |

**extra 字段格式**(多行,Zotero 会自动解析部分 CSL 字段如 `Citations:`):

```
JCR: Q1
SJR: Q1
CAS: 二区
CAS Top: Yes
Citations: 47 (openalex:47, wos:42, ss:45)
OA Status: green
Retrieved: 2026-04-24
Source DBs: openalex, wos, semantic_scholar
```

## 去重

Zotero Connector API 会根据 DOI 自动去重(同一 DOI 再推会返回 409,视为成功)。
对没有 DOI 的条目,Zotero 可能会创建重复。解决:脚本内部维护一个 `pushed_dois.json`,重复 DOI 跳过。

## 失败降级:RIS + BibTeX 文件

Zotero 连不上时:
1. 在 `/mnt/user-data/outputs/` 下输出:
   - `zotero_import_<ts>.ris`(RIS 格式)
   - `zotero_import_<ts>.bib`(BibTeX 格式)
2. 用 `present_files` 给 Claire 看
3. 告诉她:"Zotero 没连上,已导出 RIS 和 BibTeX 文件,请拖入 Zotero"

## 脚本

- `scripts/push_to_zotero.py`:主入口,判断 Zotero 是否在线,推送或降级
- `scripts/to_ris.py`:RIS 格式化
- `scripts/to_bibtex.py`:BibTeX 格式化(可选,RIS 足够大多数场景)

## 使用

```bash
# 推到 Zotero 当前选中的 collection
python push_to_zotero.py /path/to/selected.json

# 强制降级到文件
python push_to_zotero.py /path/to/selected.json --file-only

# 查看 Zotero 当前 collections(调试)
python push_to_zotero.py --list
```
