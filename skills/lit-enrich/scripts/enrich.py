"""lit-enrich 主脚本。完整实现见同目录 SKILL.md。

使用:
    python enrich.py <input.json> <output.json>

<input.json> 是统一 schema 的记录列表。
"""
import csv, json, requests, time, pathlib, sys
from datetime import datetime, timezone

DATA_DIR = pathlib.Path(__file__).resolve().parent.parent.parent.parent / "data"
SJR_CSV = DATA_DIR / "sjr_journals.csv"
CAS_CSV = DATA_DIR / "cas_2023.csv"
EMAIL = "claire@example.com"  # TODO: Claire 替换为真实邮箱

SJR_IDX = None
CAS_IDX = None


def _norm_issn(issn: str) -> str:
    """把 '12345678' / '1234-5678' 都规范成 '1234-5678'"""
    issn = (issn or "").replace(" ", "").upper()
    issn = issn.replace("-", "")
    if len(issn) == 8:
        return f"{issn[:4]}-{issn[4:]}"
    return issn


def _load_sjr():
    if not SJR_CSV.exists():
        print(f"[warn] SJR 表不存在: {SJR_CSV}")
        return {}
    idx = {}
    with open(SJR_CSV, encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter=";"):  # SJR 官方下载默认分号分隔
            for raw_issn in (row.get("Issn") or "").split(","):
                key = _norm_issn(raw_issn)
                if len(key) == 9:  # '1234-5678'
                    idx[key] = {
                        "quartile_sjr": row.get("SJR Best Quartile"),
                        "sjr_value": row.get("SJR"),
                        "category": row.get("Categories"),
                    }
    return idx


def _load_cas():
    if not CAS_CSV.exists():
        print(f"[warn] 中科院表不存在: {CAS_CSV}")
        return {}
    idx = {}
    with open(CAS_CSV, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            issn = _norm_issn(row.get("ISSN") or row.get("issn") or "")
            if len(issn) == 9:
                idx[issn] = {
                    "quartile_cas": row.get("大类分区") or row.get("分区"),
                    "cas_top": str(row.get("是否Top期刊") or row.get("Top") or "")
                               in ("是", "Y", "1", "True", "true"),
                    "cas_subject": row.get("大类") or row.get("学科"),
                }
    return idx


def ensure_loaded():
    global SJR_IDX, CAS_IDX
    if SJR_IDX is None:
        SJR_IDX = _load_sjr()
        print(f"[info] loaded SJR: {len(SJR_IDX)} journals")
    if CAS_IDX is None:
        CAS_IDX = _load_cas()
        print(f"[info] loaded CAS: {len(CAS_IDX)} journals")


def _crossref_issn(doi):
    try:
        r = requests.get(
            f"https://api.crossref.org/works/{doi}",
            params={"mailto": EMAIL}, timeout=15
        )
        if r.status_code != 200:
            return None
        msg = r.json()["message"]
        types = {x["type"]: x["value"] for x in msg.get("issn-type", [])}
        return types.get("electronic") or types.get("print") or (msg.get("ISSN") or [None])[0]
    except Exception as e:
        print(f"[warn] crossref issn fail {doi}: {e}")
        return None


def _unpaywall(doi):
    try:
        r = requests.get(
            f"https://api.unpaywall.org/v2/{doi}",
            params={"email": EMAIL}, timeout=15
        )
        if r.status_code != 200:
            return None
        data = r.json()
        best = data.get("best_oa_location")
        if not best:
            return None
        return {
            "url": best.get("url_for_pdf") or best.get("url"),
            "status": data.get("oa_status"),
        }
    except Exception as e:
        print(f"[warn] unpaywall fail {doi}: {e}")
        return None


def _openalex_abstract(doi):
    try:
        r = requests.get(
            f"https://api.openalex.org/works/https://doi.org/{doi}",
            params={"mailto": EMAIL, "select": "abstract_inverted_index"},
            timeout=15,
        )
        if r.status_code != 200:
            return None
        inv = r.json().get("abstract_inverted_index")
        if not inv:
            return None
        positions = [(pos, w) for w, ps in inv.items() for pos in ps]
        positions.sort()
        return " ".join(w for _, w in positions)
    except Exception as e:
        print(f"[warn] openalex abstract fail {doi}: {e}")
        return None


def enrich_one(rec: dict) -> dict:
    ensure_loaded()
    doi = (rec.get("doi") or "").strip().lower() or None

    # 1. 补 ISSN
    if not rec.get("issn") and doi:
        issn = _crossref_issn(doi)
        if issn:
            rec["issn"] = issn

    issn = _norm_issn(rec.get("issn") or "")

    # 2. SJR
    if issn in SJR_IDX:
        rec["quartile_sjr"] = SJR_IDX[issn]["quartile_sjr"]
        rec.setdefault("extras", {})["sjr_value"] = SJR_IDX[issn]["sjr_value"]

    # 3. 中科院
    if issn in CAS_IDX:
        rec["quartile_cas"] = CAS_IDX[issn]["quartile_cas"]
        rec["cas_top"] = CAS_IDX[issn]["cas_top"]

    # 4. OA
    if doi and not rec.get("oa_pdf_url"):
        oa = _unpaywall(doi)
        if oa and oa["url"]:
            rec["oa_pdf_url"] = oa["url"]
            rec["oa_status"] = oa["status"]

    # 5. 补摘要
    if doi and len(rec.get("abstract") or "") < 100:
        ab = _openalex_abstract(doi)
        if ab and len(ab) > len(rec.get("abstract") or ""):
            rec["abstract"] = ab

    return rec


def enrich_all(records, sleep=0.2):
    out = []
    for i, rec in enumerate(records):
        out.append(enrich_one(rec))
        time.sleep(sleep)
        if (i + 1) % 20 == 0:
            print(f"  enriched {i+1}/{len(records)}")
    return out


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("usage: python enrich.py <input.json> <output.json>")
        sys.exit(1)
    in_path, out_path = sys.argv[1], sys.argv[2]
    records = json.load(open(in_path, encoding="utf-8"))
    enriched = enrich_all(records)
    json.dump(enriched, open(out_path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print(f"Done: {len(enriched)} records → {out_path}")
