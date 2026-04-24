"""把统一 schema 的记录推送到 Zotero。

用法:
    python push_to_zotero.py <selected.json>         # 推到 Zotero 当前选中的 collection
    python push_to_zotero.py <selected.json> --file-only  # 跳过 Zotero,直接生成 RIS+BibTeX
    python push_to_zotero.py --list                  # 列出 Zotero collections(调试)
    python push_to_zotero.py --ping                  # 测 Zotero 是否在线

Zotero Connector API 监听 localhost:23119,要求 Zotero 桌面端在运行。
"""
import argparse, json, pathlib, re, sys, time
from datetime import datetime

import requests


ZOTERO_BASE = "http://127.0.0.1:23119"
CONNECTOR = f"{ZOTERO_BASE}/connector"


# ---------- Zotero 连接检测 ----------

def ping_zotero(timeout=3):
    try:
        r = requests.get(f"{CONNECTOR}/ping", timeout=timeout)
        return r.status_code == 200 and "Zotero" in r.text
    except Exception:
        return False


# ---------- 字段映射 ----------

def _parse_author(name: str):
    """'Smith, John' or 'John Smith' or '张三' → {creatorType, firstName, lastName}"""
    name = (name or "").strip()
    if not name:
        return None
    if "," in name:
        last, first = name.split(",", 1)
        return {"creatorType": "author",
                "firstName": first.strip(), "lastName": last.strip()}
    if re.match(r"^[\u4e00-\u9fff]+$", name):
        # 中文姓名:第一个字为姓
        return {"creatorType": "author",
                "firstName": name[1:], "lastName": name[0]}
    parts = name.split()
    if len(parts) >= 2:
        return {"creatorType": "author",
                "firstName": " ".join(parts[:-1]), "lastName": parts[-1]}
    return {"creatorType": "author", "firstName": "", "lastName": name}


def _item_type(rec):
    t = rec.get("type") or "article"
    return {
        "thesis": "thesis",
        "preprint": "preprint",
        "conference": "conferencePaper",
        "chapter": "bookSection",
        "article": "journalArticle",
    }.get(t, "journalArticle")


def _build_extra(rec):
    """富化字段拼成 Zotero extra 字段(多行)"""
    lines = []
    if rec.get("quartile_jcr"):
        lines.append(f"JCR: {rec['quartile_jcr']}")
    if rec.get("quartile_sjr"):
        lines.append(f"SJR: {rec['quartile_sjr']}")
    if rec.get("quartile_cas"):
        lines.append(f"CAS: {rec['quartile_cas']}")
    if rec.get("cas_top"):
        lines.append("CAS Top: Yes")

    cbc = rec.get("cited_by_count")
    cbb = rec.get("cited_by_by_db") or {}
    if cbc is not None:
        if cbb:
            detail = ", ".join(f"{k}:{v}" for k, v in cbb.items() if v is not None)
            lines.append(f"Citations: {cbc} ({detail})")
        else:
            lines.append(f"Citations: {cbc}")

    if rec.get("oa_status"):
        lines.append(f"OA Status: {rec['oa_status']}")
    if rec.get("retrieved_at"):
        lines.append(f"Retrieved: {rec['retrieved_at'][:10]}")
    if rec.get("source_dbs"):
        lines.append(f"Source DBs: {', '.join(rec['source_dbs'])}")

    extras = rec.get("extras") or {}
    if extras.get("degree"):
        lines.append(f"Degree: {extras['degree']}")
    if extras.get("institution"):
        lines.append(f"University: {extras['institution']}")

    return "\n".join(lines)


def _build_tags(rec):
    tags = []
    for db in (rec.get("source_dbs") or []):
        tags.append({"tag": f"src:{db}", "type": 1})
    if rec.get("cas_top"):
        tags.append({"tag": "CAS-Top", "type": 1})
    q_any = rec.get("quartile_jcr") or rec.get("quartile_sjr")
    if q_any:
        tags.append({"tag": q_any, "type": 1})
    if rec.get("quartile_cas"):
        tags.append({"tag": f"中科院{rec['quartile_cas']}", "type": 1})
    return tags


def _date_string(rec):
    if rec.get("publication_date"):
        return rec["publication_date"]
    if rec.get("year"):
        return str(rec["year"])
    return ""


def to_zotero_item(rec):
    item = {
        "itemType": _item_type(rec),
        "title": rec.get("title") or "",
        "creators": [c for c in (_parse_author(a) for a in (rec.get("authors") or [])) if c],
        "date": _date_string(rec),
        "DOI": rec.get("doi") or "",
        "ISSN": rec.get("issn") or "",
        "abstractNote": rec.get("abstract") or "",
        "url": rec.get("source_url") or (
            f"https://doi.org/{rec['doi']}" if rec.get("doi") else ""),
        "extra": _build_extra(rec),
        "tags": _build_tags(rec),
    }

    # 期刊类条目才有 publicationTitle
    if item["itemType"] in ("journalArticle", "conferencePaper"):
        item["publicationTitle"] = rec.get("journal") or ""
    elif item["itemType"] == "thesis":
        item["university"] = (rec.get("extras") or {}).get("institution", "")
        item["thesisType"] = (rec.get("extras") or {}).get("degree", "Ph.D.")
    elif item["itemType"] == "preprint":
        item["repository"] = rec.get("journal") or ""

    # OA PDF 作为 attachment
    attachments = []
    if rec.get("oa_pdf_url"):
        attachments.append({
            "title": "Full Text PDF",
            "url": rec["oa_pdf_url"],
            "mimeType": "application/pdf",
            "snapshot": False,
        })
    if attachments:
        item["attachments"] = attachments

    return item


# ---------- Connector API 推送 ----------

def push_items(items, session_id=None):
    """通过 /connector/saveItems 推送到 Zotero。

    Zotero 会把条目加到当前在 Zotero UI 里选中的 collection。
    """
    if not session_id:
        session_id = f"lit-hunter-{int(time.time())}"
    payload = {
        "sessionID": session_id,
        "items": items,
        "uri": "about:blank",
    }
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 lit-hunter/0.1",
    }
    r = requests.post(f"{CONNECTOR}/saveItems",
                      json=payload, headers=headers, timeout=60)
    # 201 = ok, 409 = already exists (also ok), 其他异常
    if r.status_code in (200, 201, 204):
        return True, "ok"
    if r.status_code == 409:
        return True, "duplicate (ok)"
    return False, f"HTTP {r.status_code}: {r.text[:200]}"


# ---------- RIS / BibTeX 降级 ----------

def to_ris(rec):
    lines = []
    t = rec.get("type") or "article"
    ty = {"thesis": "THES", "preprint": "UNPD", "chapter": "CHAP",
          "conference": "CONF"}.get(t, "JOUR")
    lines.append(f"TY  - {ty}")
    lines.append(f"TI  - {rec.get('title','')}")
    for a in rec.get("authors") or []:
        lines.append(f"AU  - {a}")
    if rec.get("year"):
        lines.append(f"PY  - {rec['year']}")
    if rec.get("publication_date"):
        lines.append(f"DA  - {rec['publication_date']}")
    if rec.get("journal"):
        lines.append(f"JO  - {rec['journal']}")
    if rec.get("issn"):
        lines.append(f"SN  - {rec['issn']}")
    if rec.get("doi"):
        lines.append(f"DO  - {rec['doi']}")
    if rec.get("abstract"):
        lines.append(f"AB  - {rec['abstract']}")
    if rec.get("source_url"):
        lines.append(f"UR  - {rec['source_url']}")
    if rec.get("oa_pdf_url"):
        lines.append(f"L1  - {rec['oa_pdf_url']}")
    # 富化字段塞到 N1(笔记)
    extra = _build_extra(rec)
    if extra:
        for ln in extra.splitlines():
            lines.append(f"N1  - {ln}")
    lines.append("ER  - ")
    lines.append("")
    return "\n".join(lines)


def _bib_key(rec, idx):
    auth = (rec.get("authors") or ["anon"])[0]
    last = auth.split(",")[0].strip() if "," in auth else auth.split()[-1]
    last = re.sub(r"[^A-Za-z\u4e00-\u9fff]", "", last).lower() or "anon"
    y = rec.get("year") or "nd"
    return f"{last}{y}_{idx}"


def to_bibtex(rec, idx):
    bt = {"thesis": "phdthesis", "preprint": "misc", "chapter": "incollection",
          "conference": "inproceedings"}.get(rec.get("type"), "article")
    key = _bib_key(rec, idx)
    fields = []
    if rec.get("title"):
        fields.append(f"  title = {{{rec['title']}}}")
    if rec.get("authors"):
        fields.append(f"  author = {{{' and '.join(rec['authors'])}}}")
    if rec.get("journal") and bt in ("article", "inproceedings"):
        fields.append(f"  journal = {{{rec['journal']}}}")
    if rec.get("year"):
        fields.append(f"  year = {{{rec['year']}}}")
    if rec.get("doi"):
        fields.append(f"  doi = {{{rec['doi']}}}")
    if rec.get("issn"):
        fields.append(f"  issn = {{{rec['issn']}}}")
    if rec.get("abstract"):
        ab = rec['abstract'].replace('{', '').replace('}', '')
        fields.append(f"  abstract = {{{ab}}}")
    note = _build_extra(rec)
    if note:
        fields.append(f"  note = {{{note.replace(chr(10), '; ')}}}")
    body = ",\n".join(fields)
    return f"@{bt}{{{key},\n{body}\n}}\n"


def write_fallback_files(records, out_dir):
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = pathlib.Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    ris_path = out_dir / f"zotero_import_{ts}.ris"
    ris_path.write_text(
        "\n".join(to_ris(r) for r in records), encoding="utf-8"
    )

    bib_path = out_dir / f"zotero_import_{ts}.bib"
    bib_path.write_text(
        "\n".join(to_bibtex(r, i) for i, r in enumerate(records)),
        encoding="utf-8"
    )

    return str(ris_path), str(bib_path)


# ---------- 主入口 ----------

def main():
    p = argparse.ArgumentParser()
    p.add_argument("input", nargs="?", help="selected.json 路径")
    p.add_argument("--file-only", action="store_true", help="跳过 Zotero,直接生成 RIS+BibTeX")
    p.add_argument("--ping", action="store_true", help="测 Zotero 是否在线")
    p.add_argument("--list", action="store_true", help="(暂未实现)列出 collections")
    p.add_argument("--out-dir", default="/mnt/user-data/outputs")
    args = p.parse_args()

    if args.ping:
        ok = ping_zotero()
        print(f"Zotero is {'online' if ok else 'offline'}")
        sys.exit(0 if ok else 1)

    if args.list:
        print("Zotero Connector API 不支持列 collection。")
        print("请在 Zotero 里手动选中目标 collection,然后运行本脚本即可推入。")
        sys.exit(0)

    if not args.input:
        p.error("缺少 input 参数")

    records = json.load(open(args.input, encoding="utf-8"))
    items = [to_zotero_item(r) for r in records]

    zotero_ok = (not args.file_only) and ping_zotero()

    if zotero_ok:
        session_id = f"lit-hunter-{int(time.time())}"
        # 分批推,避免单次 payload 太大
        BATCH = 20
        total_ok, total_fail = 0, 0
        for i in range(0, len(items), BATCH):
            chunk = items[i:i+BATCH]
            ok, msg = push_items(chunk, session_id=session_id)
            if ok:
                total_ok += len(chunk)
                print(f"  pushed {i+1}-{i+len(chunk)} / {len(items)} ({msg})")
            else:
                total_fail += len(chunk)
                print(f"  FAIL {i+1}-{i+len(chunk)}: {msg}")
            time.sleep(0.5)
        print(f"Done. {total_ok} pushed, {total_fail} failed.")
    else:
        if args.file_only:
            print("[info] --file-only 模式")
        else:
            print("[warn] Zotero 不在线,降级为文件导出")
        ris, bib = write_fallback_files(records, args.out_dir)
        print(f"  RIS: {ris}")
        print(f"  BibTeX: {bib}")
        print("  把这两个文件拖入 Zotero 即可导入。")


if __name__ == "__main__":
    main()
