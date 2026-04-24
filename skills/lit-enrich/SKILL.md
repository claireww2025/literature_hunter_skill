---
name: lit-enrich
description: 富化文献记录。按 ISSN 查本地 SJR 表和中科院分区表填分区,按 DOI 查 Unpaywall 找 OA 全文 PDF,按 DOI 查 OpenAlex/Crossref 补全缺失摘要和 ISSN。两端兼容(纯 Python)。
---

# lit-enrich

## 输入 / 输出

- 输入:一个文献记录列表(统一 schema)
- 输出:同一列表,但填充了 `quartile_sjr`、`quartile_cas`、`cas_top`、`oa_pdf_url`、`oa_status`;并补全缺失的 `abstract` / `issn`

## 执行顺序

1. **补 ISSN**(若缺失):按 DOI 查 Crossref → 拿 ISSN
2. **查 SJR 分区**:按 ISSN 查本地 `data/sjr_journals.csv`
3. **查中科院分区**:按 ISSN 查本地 `data/cas_2023.csv`
4. **查 OA PDF**:按 DOI 查 Unpaywall API
5. **补摘要**(若缺失或太短):按 DOI 查 OpenAlex → 摘要

## 核心脚本:`scripts/enrich.py`

```python
import csv, json, requests, time, pathlib
from datetime import datetime, timezone

DATA_DIR = pathlib.Path(__file__).parent.parent.parent.parent / "data"
SJR_CSV = DATA_DIR / "sjr_journals.csv"
CAS_CSV = DATA_DIR / "cas_2023.csv"

# ---------- 加载本地分区表(模块级缓存,只加载一次) ----------
def _load_sjr():
    idx = {}
    with open(SJR_CSV, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            # SJR 原始表每条刊可能有多个 ISSN,切分后各建索引
            for issn in (row.get("Issn") or "").replace(" ", "").split(","):
                if issn:
                    issn_fmt = f"{issn[:4]}-{issn[4:]}" if len(issn) == 8 else issn
                    idx[issn_fmt] = {
                        "quartile_sjr": row.get("SJR Best Quartile"),
                        "sjr_value": row.get("SJR"),
                        "category": row.get("Categories"),
                    }
    return idx

def _load_cas():
    idx = {}
    with open(CAS_CSV, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            issn = row.get("ISSN") or row.get("issn")
            if issn:
                idx[issn] = {
                    "quartile_cas": row.get("大类分区") or row.get("分区"),
                    "cas_top": (row.get("是否Top期刊") or row.get("Top")) in ("是", "Y", "1", "True"),
                    "cas_subject": row.get("大类") or row.get("学科"),
                }
    return idx

SJR_IDX = None
CAS_IDX = None

def ensure_loaded():
    global SJR_IDX, CAS_IDX
    if SJR_IDX is None: SJR_IDX = _load_sjr()
    if CAS_IDX is None: CAS_IDX = _load_cas()

# ---------- 单条富化 ----------
EMAIL = "claire@example.com"

def enrich_one(rec: dict) -> dict:
    ensure_loaded()
    doi = rec.get("doi")
    
    # 1. 补 ISSN
    if not rec.get("issn") and doi:
        rec["issn"] = _crossref_issn(doi)
    
    issn = rec.get("issn")
    
    # 2. SJR 分区
    if issn and issn in SJR_IDX:
        rec["quartile_sjr"] = SJR_IDX[issn]["quartile_sjr"]
    
    # 3. 中科院分区
    if issn and issn in CAS_IDX:
        rec["quartile_cas"] = CAS_IDX[issn]["quartile_cas"]
        rec["cas_top"] = CAS_IDX[issn]["cas_top"]
    
    # 4. Unpaywall OA
    if doi and not rec.get("oa_pdf_url"):
        oa = _unpaywall(doi)
        if oa:
            rec["oa_pdf_url"] = oa["url"]
            rec["oa_status"] = oa["status"]
    
    # 5. 补摘要(若短于 100 字符)
    if doi and len(rec.get("abstract") or "") < 100:
        ab = _openalex_abstract(doi)
        if ab and len(ab) > len(rec.get("abstract") or ""):
            rec["abstract"] = ab
    
    return rec

def _crossref_issn(doi):
    try:
        r = requests.get(f"https://api.crossref.org/works/{doi}",
                         params={"mailto": EMAIL}, timeout=15)
        if r.status_code != 200: return None
        msg = r.json()["message"]
        types = {x["type"]: x["value"] for x in msg.get("issn-type", [])}
        return types.get("electronic") or types.get("print")
    except Exception:
        return None

def _unpaywall(doi):
    try:
        r = requests.get(f"https://api.unpaywall.org/v2/{doi}",
                         params={"email": EMAIL}, timeout=15)
        if r.status_code != 200: return None
        data = r.json()
        best = data.get("best_oa_location")
        if not best: return None
        return {
            "url": best.get("url_for_pdf") or best.get("url"),
            "status": data.get("oa_status")  # gold/green/bronze/hybrid/closed
        }
    except Exception:
        return None

def _openalex_abstract(doi):
    try:
        r = requests.get(f"https://api.openalex.org/works/https://doi.org/{doi}",
                         params={"mailto": EMAIL, "select": "abstract_inverted_index"},
                         timeout=15)
        if r.status_code != 200: return None
        inv = r.json().get("abstract_inverted_index")
        if not inv: return None
        positions = [(pos, w) for w, ps in inv.items() for pos in ps]
        positions.sort()
        return " ".join(w for _, w in positions)
    except Exception:
        return None

# ---------- 批量入口(加限流) ----------
def enrich_all(records, sleep=0.2):
    out = []
    for i, rec in enumerate(records):
        out.append(enrich_one(rec))
        time.sleep(sleep)
        if (i+1) % 20 == 0:
            print(f"  enriched {i+1}/{len(records)}")
    return out

if __name__ == "__main__":
    import sys
    in_path, out_path = sys.argv[1], sys.argv[2]
    records = json.load(open(in_path, encoding="utf-8"))
    enriched = enrich_all(records)
    json.dump(enriched, open(out_path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print(f"Done: {len(enriched)} records → {out_path}")
```

## 本地分区表怎么来

### SJR 表(`data/sjr_journals.csv`)

1. 去 https://www.scimagojr.com/journalrank.php
2. 底部 "Download data" → CSV
3. 直接放到 `data/sjr_journals.csv`
4. 每年更新一次即可(SJR 每年发一次)

字段(SJR 原始字段):
- `Title` `Issn`(常多个,逗号分隔)
- `SJR` `SJR Best Quartile`
- `Categories`(学科)

### 中科院表(`data/cas_2023.csv`)

来源:
- 中科院文献情报中心每年发布 "期刊分区表"(需要机构订阅)
- 社区整理版(小心版权)
- 对中文期刊:可从 CNKI 的期刊详情页爬"中科院分区"字段

**格式要求**(Claire 整理时按这个格式):

```csv
ISSN,刊名,大类分区,大类,小类分区,小类,是否Top期刊
1534-0651,ECONOMIC GEOGRAPHY,1,经济学,1,ECONOMICS,是
0094-1190,JOURNAL OF URBAN ECONOMICS,2,经济学,1,ECONOMICS,否
...
```

需要 Claire 整理。**建议先只整理 Claire 常接触的 100-200 本期刊**,而不是全量。后续遇到缺的再补。

## 失败降级

任一外部 API 失败 → 跳过富化,保留原记录不变。
本地表缺条目 → 对应字段留空。
**绝不让富化失败中断主流程。**
