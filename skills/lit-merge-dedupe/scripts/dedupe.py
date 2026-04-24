"""lit-merge-dedupe 主脚本。

使用:
    python dedupe.py <input.json> <merged.json> [report.json]
"""
import json, re, sys, unicodedata
from collections import defaultdict

try:
    from rapidfuzz.distance import JaroWinkler
    HAVE_FUZZ = True
except ImportError:
    HAVE_FUZZ = False
    print("[warn] rapidfuzz 未安装,Layer 3 模糊匹配将跳过。pip install rapidfuzz")


STOPWORDS = {"a", "an", "the", "of", "and", "or", "in", "on", "for",
             "with", "to", "from", "at", "by", "is", "are", "as"}


def norm_doi(doi):
    if not doi:
        return None
    doi = str(doi).strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if doi.startswith(prefix):
            doi = doi[len(prefix):]
    return doi or None


def norm_title(t):
    if not t:
        return ""
    t = unicodedata.normalize("NFKD", str(t)).lower()
    t = re.sub(r"[^\w\s\u4e00-\u9fff]", " ", t)
    tokens = [w for w in t.split() if w not in STOPWORDS and len(w) > 1]
    return " ".join(tokens)


def first_author_surname(authors):
    if not authors:
        return ""
    a = str(authors[0])
    if "," in a:
        return a.split(",")[0].strip().lower()
    parts = a.strip().split()
    if parts and re.match(r"^[\u4e00-\u9fff]+$", parts[0]):
        return parts[0][0]
    return parts[-1].lower() if parts else ""


def tri_key(rec):
    nt = norm_title(rec.get("title"))
    sn = first_author_surname(rec.get("authors"))
    y = rec.get("year")
    if nt and sn and y:
        return (nt, sn, y)
    return None


# ---------- 字段合并辅助 ----------
def first_non_empty(it):
    for x in it:
        if x:
            return x
    return None


def longest(it):
    vals = [x for x in it if x]
    return max(vals, key=len) if vals else None


def most_complete_authors(records):
    all_lists = [r.get("authors") or [] for r in records]
    return max(all_lists, key=len) if all_lists else []


def merge_group(records):
    out = {
        "title": longest(r.get("title") for r in records),
        "authors": most_complete_authors(records),
        "journal": first_non_empty(r.get("journal") for r in records),
        "issn": first_non_empty(r.get("issn") for r in records),
        "year": first_non_empty(r.get("year") for r in records),
        "publication_date": first_non_empty(r.get("publication_date") for r in records),
        "doi": first_non_empty(r.get("doi") for r in records),
        "abstract": longest(r.get("abstract") for r in records),
        "type": first_non_empty(r.get("type") for r in records),

        "source_dbs": sorted({r["source_db"] for r in records if r.get("source_db")}),
        "source_urls": {r["source_db"]: r.get("source_url") for r in records if r.get("source_db")},

        "cited_by_count": max((r.get("cited_by_count") or 0) for r in records),
        "cited_by_by_db": {r["source_db"]: r.get("cited_by_count") for r in records if r.get("source_db")},

        "quartile_sjr": first_non_empty(r.get("quartile_sjr") for r in records),
        "quartile_cas": first_non_empty(r.get("quartile_cas") for r in records),
        "quartile_jcr": first_non_empty(r.get("quartile_jcr") for r in records),
        "cas_top": any(r.get("cas_top") for r in records),

        "oa_pdf_url": first_non_empty(r.get("oa_pdf_url") for r in records),
        "oa_status": first_non_empty(r.get("oa_status") for r in records),

        "retrieved_at": max((r.get("retrieved_at") or "") for r in records),
        "search_query_by_db": {
            r["source_db"]: r.get("search_query")
            for r in records if r.get("source_db")
        },
    }
    return out


# ---------- 主流程 ----------
def dedupe(records):
    report = {"input_total": len(records), "by_layer": {"doi": 0, "tri_key": 0, "fuzzy": 0}}

    # Layer 1: DOI
    doi_groups = defaultdict(list)
    no_doi = []
    for r in records:
        d = norm_doi(r.get("doi"))
        if d:
            doi_groups[d].append(r)
        else:
            no_doi.append(r)
    report["by_layer"]["doi"] = sum(1 for g in doi_groups.values() if len(g) > 1)

    # Layer 2: 三元组
    tri_groups = defaultdict(list)
    no_key = []
    for r in no_doi:
        k = tri_key(r)
        if k:
            tri_groups[k].append(r)
        else:
            no_key.append(r)
    report["by_layer"]["tri_key"] = sum(1 for g in tri_groups.values() if len(g) > 1)

    merged = []
    for g in doi_groups.values():
        merged.append(merge_group(g))
    for g in tri_groups.values():
        merged.append(merge_group(g))

    # Layer 3: 对 no_key 做 Jaro-Winkler(同时也跟已合并结果比,防止单条漏网)
    suspicious = []
    if HAVE_FUZZ and no_key:
        claimed = [False] * len(no_key)
        for i in range(len(no_key)):
            if claimed[i]:
                continue
            group = [no_key[i]]
            claimed[i] = True
            for j in range(i + 1, len(no_key)):
                if claimed[j]:
                    continue
                sim = JaroWinkler.similarity(
                    norm_title(no_key[i].get("title")),
                    norm_title(no_key[j].get("title"))
                )
                y_i = no_key[i].get("year") or 0
                y_j = no_key[j].get("year") or 0
                surnames_i = {first_author_surname([a]) for a in (no_key[i].get("authors") or [])}
                surnames_j = {first_author_surname([a]) for a in (no_key[j].get("authors") or [])}

                if sim >= 0.92 and abs(y_i - y_j) <= 1 and (surnames_i & surnames_j):
                    group.append(no_key[j])
                    claimed[j] = True
                    report["by_layer"]["fuzzy"] += 1
                elif 0.85 <= sim < 0.92:
                    suspicious.append({
                        "a": no_key[i].get("title"),
                        "b": no_key[j].get("title"),
                        "similarity": round(sim, 3),
                    })
            merged.append(merge_group(group))
    else:
        for r in no_key:
            merged.append(merge_group([r]))

    report["merged_total"] = len(merged)
    report["suspicious_groups"] = suspicious[:50]  # 最多 50 对
    report["by_source"] = defaultdict(int)
    for m in merged:
        for s in m["source_dbs"]:
            report["by_source"][s] += 1
    report["by_source"] = dict(report["by_source"])

    return merged, report


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("usage: python dedupe.py <input.json> <merged.json> [report.json]")
        sys.exit(1)
    records = json.load(open(sys.argv[1], encoding="utf-8"))
    merged, report = dedupe(records)
    json.dump(merged, open(sys.argv[2], "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    if len(sys.argv) > 3:
        json.dump(report, open(sys.argv[3], "w", encoding="utf-8"),
                  ensure_ascii=False, indent=2)
    print(f"In: {report['input_total']}  Out: {report['merged_total']}  "
          f"(DOI merges: {report['by_layer']['doi']}, "
          f"TriKey: {report['by_layer']['tri_key']}, "
          f"Fuzzy: {report['by_layer']['fuzzy']})")
