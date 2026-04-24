"""lit-review-table 主脚本。

用法:
    # 初次渲染全部记录成 HTML(都不选)
    python render_table.py render <merged.json> <output.html>

    # 按快捷语过滤,输出 selected.json
    python render_table.py filter <merged.json> --expr "全选 Q1 被引>20" <selected.json>

    # 应用 HTML 下载的 picks(list of indices 或 list of dois)
    python render_table.py apply <merged.json> --picks <picks.json> <selected.json>
"""
import argparse, html, json, sys, pathlib, time
from datetime import datetime

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from filter_lang import apply_filter


# ---------- 排序与分区辅助 ----------

def _best_quartile_rank(r):
    """返回分区排序键:JCR > SJR > CAS 综合,越小越好"""
    # 先看 JCR
    for q, n in [("Q1", 1), ("Q2", 2), ("Q3", 3), ("Q4", 4)]:
        if r.get("quartile_jcr") == q:
            return n
    for q, n in [("Q1", 1), ("Q2", 2), ("Q3", 3), ("Q4", 4)]:
        if r.get("quartile_sjr") == q:
            return n
    cas = str(r.get("quartile_cas") or "")
    for name, n in [("一区", 1), ("二区", 2), ("三区", 3), ("四区", 4)]:
        if name in cas:
            return n
    return 99


def _sort_key(r):
    return (
        _best_quartile_rank(r),
        -(r.get("cited_by_count") or 0),
        -(r.get("year") or 0),
    )


# ---------- HTML 生成 ----------

CSS = """
* { box-sizing: border-box; }
body {
  font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei",
               "Helvetica Neue", Arial, sans-serif;
  margin: 0; padding: 20px;
  background: #f7f7f8; color: #222;
}
h1 { margin: 0 0 8px; font-size: 20px; }
.meta { color: #666; font-size: 13px; margin-bottom: 16px; }
.toolbar {
  position: sticky; top: 0; background: #fff; padding: 12px 16px;
  border: 1px solid #e0e0e0; border-radius: 8px; margin-bottom: 12px;
  display: flex; gap: 10px; align-items: center; flex-wrap: wrap;
  box-shadow: 0 2px 4px rgba(0,0,0,0.04); z-index: 10;
}
.toolbar button {
  padding: 6px 12px; border: 1px solid #ccc; background: #fff;
  border-radius: 6px; cursor: pointer; font-size: 13px;
}
.toolbar button:hover { background: #f0f0f0; }
.toolbar .primary { background: #2563eb; color: #fff; border-color: #2563eb; }
.toolbar .primary:hover { background: #1d4ed8; }
.toolbar select { padding: 6px; border-radius: 6px; border: 1px solid #ccc; }
.counter { margin-left: auto; font-size: 13px; color: #555; }

table { width: 100%; border-collapse: collapse; background: #fff;
        border-radius: 8px; overflow: hidden;
        box-shadow: 0 1px 3px rgba(0,0,0,0.06); }
th { background: #f3f4f6; padding: 10px 8px; font-size: 12px;
     text-align: left; font-weight: 600; border-bottom: 2px solid #e5e7eb;
     position: sticky; top: 58px; z-index: 5; }
td { padding: 10px 8px; border-bottom: 1px solid #eee;
     font-size: 13px; vertical-align: top; }
tr.q1 { background: linear-gradient(to right, #fff8e1 0%, #fff 6%); }
tr.q1 td:first-child { border-left: 3px solid #eab308; }
tr.nodata td { color: #999; }
tr:hover { background: #f9fafb !important; }

.title { font-weight: 500; color: #1f2937; }
.title-row { cursor: pointer; }
.abstract {
  display: none; margin-top: 6px; padding: 8px;
  background: #fafafa; border-left: 3px solid #ddd;
  font-size: 12px; color: #444; line-height: 1.5;
}
.abstract.expanded { display: block; }
.authors { color: #555; font-size: 12px; }
.journal { font-style: italic; color: #555; font-size: 12px; }
.sources {
  display: inline-flex; gap: 3px; margin-left: 6px; flex-wrap: wrap;
}
.src-badge {
  font-size: 10px; padding: 1px 5px; background: #e5e7eb;
  border-radius: 3px; color: #4b5563;
}

.qbadge { display: inline-block; padding: 2px 6px; border-radius: 3px;
          font-size: 11px; font-weight: 600; margin-right: 3px; }
.q-q1, .q-1 { background: #fef3c7; color: #92400e; }
.q-q2, .q-2 { background: #dbeafe; color: #1e40af; }
.q-q3, .q-3 { background: #f3f4f6; color: #4b5563; }
.q-q4, .q-4 { background: #e5e7eb; color: #374151; }
.top-badge { background: #dc2626; color: #fff; font-size: 10px;
             padding: 1px 4px; border-radius: 3px; margin-left: 3px; }

.oa-link { color: #16a34a; font-weight: 600; text-decoration: none; }
.oa-closed { color: #9ca3af; }
.doi { color: #3b82f6; font-size: 11px; text-decoration: none; }
.doi:hover { text-decoration: underline; }
.cite { font-weight: 600; }
.num { color: #9ca3af; font-size: 11px; }

.dup-warning {
  background: #fef2f2; border: 1px solid #fecaca;
  padding: 10px 14px; margin-bottom: 12px; border-radius: 6px;
  font-size: 13px;
}
.dup-warning h3 { margin: 0 0 6px; color: #991b1b; font-size: 14px; }

input[type=checkbox] { cursor: pointer; width: 16px; height: 16px; }
"""

JS = """
function toggleAbstract(idx) {
  const el = document.getElementById('abs-' + idx);
  if (el) el.classList.toggle('expanded');
}
function selectAll(flag) {
  document.querySelectorAll('input.pick').forEach(cb => cb.checked = flag);
  updateCounter();
}
function invert() {
  document.querySelectorAll('input.pick').forEach(cb => cb.checked = !cb.checked);
  updateCounter();
}
function updateCounter() {
  const n = document.querySelectorAll('input.pick:checked').length;
  const total = document.querySelectorAll('input.pick').length;
  document.getElementById('counter').textContent = `已选 ${n} / ${total}`;
}
function exportSelected() {
  const picked = [];
  document.querySelectorAll('input.pick:checked').forEach(cb => {
    picked.push(parseInt(cb.dataset.idx));
  });
  const blob = new Blob([JSON.stringify({picks: picked}, null, 2)],
                       {type: 'application/json'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'picks.json';
  a.click();
}
function applyShortcut() {
  const expr = document.getElementById('shortcut').value.trim();
  if (!expr) return;
  alert('快捷语请直接在聊天中发给 Claude,例如:\\n全选 Q1 被引>20\\nClaude 会回传过滤结果。');
}
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('input.pick').forEach(cb => {
    cb.addEventListener('change', updateCounter);
  });
  updateCounter();
});
"""


def _esc(s):
    return html.escape(str(s or ""), quote=True)


def _q_badge(r):
    out = []
    if r.get("quartile_jcr"):
        q = r["quartile_jcr"]
        out.append(f'<span class="qbadge q-{q.lower()}" title="JCR">JCR {q}</span>')
    if r.get("quartile_sjr"):
        q = r["quartile_sjr"]
        out.append(f'<span class="qbadge q-{q.lower()}" title="SJR">SJR {q}</span>')
    if r.get("quartile_cas"):
        cas = str(r["quartile_cas"])
        for name, cls in [("一区", "q-1"), ("二区", "q-2"), ("三区", "q-3"), ("四区", "q-4")]:
            if name in cas:
                badge = f'<span class="qbadge {cls}" title="中科院">CAS {name}</span>'
                if r.get("cas_top"):
                    badge += '<span class="top-badge">Top</span>'
                out.append(badge)
                break
    return "".join(out) or '<span class="num">—</span>'


def _oa_cell(r):
    url = r.get("oa_pdf_url")
    if url:
        status = r.get("oa_status") or "oa"
        return f'<a class="oa-link" href="{_esc(url)}" target="_blank">📄 {_esc(status)}</a>'
    return '<span class="oa-closed">🔒</span>'


def _authors_cell(authors):
    if not authors:
        return '<span class="num">—</span>'
    first3 = ", ".join(_esc(a) for a in authors[:3])
    more = f' <span class="num">+{len(authors)-3}</span>' if len(authors) > 3 else ""
    return first3 + more


def _sources_cell(source_dbs, cited_by_by_db):
    db_abbr = {"openalex": "OA", "semantic_scholar": "SS", "arxiv": "arXiv",
               "crossref": "XRef", "gs": "GS", "wos": "WoS", "scopus": "Scopus",
               "cnki": "CNKI", "jstor": "JSTOR", "pqdt": "PQDT"}
    badges = []
    for db in (source_dbs or []):
        abbr = db_abbr.get(db, db)
        n = (cited_by_by_db or {}).get(db)
        tip = f"{db}: cited {n}" if n is not None else db
        badges.append(f'<span class="src-badge" title="{_esc(tip)}">{_esc(abbr)}</span>')
    return f'<span class="sources">{"".join(badges)}</span>'


def render_html(records, report=None):
    records = sorted(records, key=_sort_key)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")

    # 可疑重复警告区
    dup_html = ""
    if report and report.get("suspicious_groups"):
        sus = report["suspicious_groups"][:10]
        rows = "".join(
            f'<li><b>Sim={s["similarity"]}</b>: "{_esc(s["a"][:80])}" ⟷ "{_esc(s["b"][:80])}"</li>'
            for s in sus
        )
        dup_html = f"""
        <div class="dup-warning">
          <h3>⚠ 疑似重复 ({len(report["suspicious_groups"])} 对,需人工判断)</h3>
          <ul style="margin:0; padding-left:20px;">{rows}</ul>
        </div>
        """

    # 表格行
    rows_html = []
    for idx, r in enumerate(records):
        qrank = _best_quartile_rank(r)
        tr_class = "q1" if qrank == 1 else ("nodata" if qrank == 99 else "")

        title = _esc(r.get("title"))
        abstract = _esc(r.get("abstract") or "(无摘要)")
        year = r.get("year") or "—"
        journal = _esc(r.get("journal"))
        cbc = r.get("cited_by_count") or 0

        doi_html = (f'<a class="doi" href="https://doi.org/{_esc(r["doi"])}" target="_blank">'
                    f'{_esc(r["doi"])}</a>') if r.get("doi") else '<span class="num">—</span>'

        cited_tip = ", ".join(
            f"{db}:{n}" for db, n in (r.get("cited_by_by_db") or {}).items()
            if n is not None
        ) or "—"

        rows_html.append(f"""
        <tr class="{tr_class}">
          <td><input type="checkbox" class="pick" data-idx="{idx}" data-doi="{_esc(r.get('doi') or '')}"></td>
          <td class="num">{idx+1}</td>
          <td>
            <div class="title title-row" onclick="toggleAbstract({idx})">
              {title}
              {_sources_cell(r.get("source_dbs"), r.get("cited_by_by_db"))}
            </div>
            <div class="authors">{_authors_cell(r.get("authors"))}</div>
            <div id="abs-{idx}" class="abstract">{abstract}</div>
          </td>
          <td>{year}</td>
          <td><span class="journal">{journal}</span></td>
          <td>{_q_badge(r)}</td>
          <td class="cite" title="{_esc(cited_tip)}">{cbc}</td>
          <td>{_oa_cell(r)}</td>
          <td>{doi_html}</td>
        </tr>
        """)

    return f"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="UTF-8">
<title>文献审阅表 ({len(records)} 条)</title>
<style>{CSS}</style>
</head>
<body>
  <h1>文献审阅表</h1>
  <div class="meta">共 {len(records)} 条 · 生成于 {ts} · 默认按分区×被引排序</div>
  {dup_html}
  <div class="toolbar">
    <button onclick="selectAll(true)">全选</button>
    <button onclick="selectAll(false)">全不选</button>
    <button onclick="invert()">反选</button>
    <input id="shortcut" placeholder="快捷语(发到聊天里给 Claude)" style="flex:1; min-width:200px; padding:6px; border:1px solid #ccc; border-radius:6px;">
    <span class="counter" id="counter">已选 0 / {len(records)}</span>
    <button class="primary" onclick="exportSelected()">↓ 导出勾选(picks.json)</button>
  </div>
  <table>
    <thead>
      <tr>
        <th style="width:32px;"></th>
        <th style="width:36px;">#</th>
        <th>标题 / 作者 / 摘要</th>
        <th style="width:50px;">年</th>
        <th style="width:150px;">期刊</th>
        <th style="width:140px;">分区</th>
        <th style="width:50px;">被引</th>
        <th style="width:70px;">OA</th>
        <th style="width:120px;">DOI</th>
      </tr>
    </thead>
    <tbody>
      {"".join(rows_html)}
    </tbody>
  </table>
<script>{JS}</script>
</body>
</html>"""


# ---------- 主入口 ----------

def cmd_render(args):
    records = json.load(open(args.input, encoding="utf-8"))
    report = None
    if args.report and pathlib.Path(args.report).exists():
        report = json.load(open(args.report, encoding="utf-8"))
    html_str = render_html(records, report)
    pathlib.Path(args.output).write_text(html_str, encoding="utf-8")
    print(f"Rendered {len(records)} records → {args.output}")


def cmd_filter(args):
    records = json.load(open(args.input, encoding="utf-8"))
    selected = apply_filter(records, args.expr)
    json.dump(selected, open(args.output, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print(f"Filter: '{args.expr}' → {len(selected)}/{len(records)} → {args.output}")


def cmd_apply(args):
    records = json.load(open(args.input, encoding="utf-8"))
    picks_data = json.load(open(args.picks, encoding="utf-8"))
    picks = picks_data.get("picks") if isinstance(picks_data, dict) else picks_data

    # picks 可以是行号索引(0-based)或 DOI 列表
    if picks and isinstance(picks[0], int):
        # 需要用同样的排序键,因为 HTML 里的 idx 是排序后的
        sorted_records = sorted(records, key=_sort_key)
        selected = [sorted_records[i] for i in picks if 0 <= i < len(sorted_records)]
    else:
        pick_set = set(picks or [])
        selected = [r for r in records if r.get("doi") in pick_set]

    json.dump(selected, open(args.output, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print(f"Applied {len(picks or [])} picks → {len(selected)}/{len(records)} → {args.output}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)

    pr = sub.add_parser("render")
    pr.add_argument("input"); pr.add_argument("output")
    pr.add_argument("--report", help="dedupe_report.json path (可选)")
    pr.set_defaults(func=cmd_render)

    pf = sub.add_parser("filter")
    pf.add_argument("input"); pf.add_argument("output")
    pf.add_argument("--expr", required=True)
    pf.set_defaults(func=cmd_filter)

    pa = sub.add_parser("apply")
    pa.add_argument("input"); pa.add_argument("output")
    pa.add_argument("--picks", required=True)
    pa.set_defaults(func=cmd_apply)

    args = p.parse_args()
    args.func(args)
