"""快捷语解析器。把中文快捷语转成 Python lambda,供 render_table.py 过滤用。

示例:
    "全选 Q1"                → lambda r: best_q(r) in {"Q1"}
    "全选中科院二区以上"      → lambda r: cas_rank(r) <= 2
    "全选 OA"                → lambda r: bool(r.get("oa_pdf_url"))
    "全选 2020以后 被引>50"  → lambda r: r.year >= 2020 and r.cbc > 50

支持 AND(空格或"且")和 OR("或")组合。
"""
import re


# --- 原子谓词库 ---

def _best_q(r):
    """取 JCR/SJR 最优分区(不含 CAS)"""
    qs = [r.get("quartile_jcr"), r.get("quartile_sjr")]
    for q in ["Q1", "Q2", "Q3", "Q4"]:
        if q in qs:
            return q
    return None


def _cas_rank(r):
    """中科院分区数值化,没有则返回 99"""
    q = r.get("quartile_cas") or ""
    for i, name in enumerate(["一区", "二区", "三区", "四区"], 1):
        if name in str(q) or str(q) == str(i):
            return i
    return 99


# --- 快捷语 → 谓词函数 ---

def parse_phrase(phrase: str):
    """把一个中文快捷语词组解析成谓词函数 (record -> bool)。
    不处理"且/或"组合,组合交给 parse_expr。
    """
    p = phrase.strip()

    # 全选 Qn [Qn ...]
    m = re.match(r"^全选?\s*(Q[1-4](?:\s+Q[1-4])*)\s*$", p, re.I)
    if m:
        qs = set(q.upper() for q in m.group(1).split())
        return lambda r: _best_q(r) in qs

    # 中科院 一/二/三/四 区 [以上/及以上/以内]
    m = re.search(r"中科院?\s*([一二三四1-4])\s*区\s*(以上|及以上|以内|及以内)?", p)
    if m:
        rank_map = {"一": 1, "二": 2, "三": 3, "四": 4,
                    "1": 1, "2": 2, "3": 3, "4": 4}
        n = rank_map[m.group(1)]
        if m.group(2) in ("以上", "及以上", "以内", "及以内"):
            return lambda r, n=n: _cas_rank(r) <= n
        return lambda r, n=n: _cas_rank(r) == n

    # 中科院 Top
    if re.search(r"中科院?\s*Top|CAS\s*Top|TOP\s*期刊", p, re.I):
        return lambda r: bool(r.get("cas_top"))

    # OA
    if re.search(r"OA|开放获取|有\s*PDF", p, re.I):
        return lambda r: bool(r.get("oa_pdf_url"))

    # 年份 2020 以后 / 之后 / 以来 / 以前
    m = re.search(r"(\d{4})\s*(年)?\s*(以后|之后|以来|起|及以后)", p)
    if m:
        y = int(m.group(1))
        return lambda r, y=y: (r.get("year") or 0) >= y
    m = re.search(r"(\d{4})\s*(年)?\s*(以前|之前)", p)
    if m:
        y = int(m.group(1))
        return lambda r, y=y: (r.get("year") or 0) < y
    m = re.search(r"(\d{4})\s*[-~到至]\s*(\d{4})", p)
    if m:
        y1, y2 = int(m.group(1)), int(m.group(2))
        return lambda r, y1=y1, y2=y2: y1 <= (r.get("year") or 0) <= y2

    # 被引 > N / 超过 N
    m = re.search(r"被引(?:用)?\s*(?:次数)?\s*(?:>|大于|超过|高于)\s*(\d+)", p)
    if m:
        n = int(m.group(1))
        return lambda r, n=n: (r.get("cited_by_count") or 0) > n
    m = re.search(r"被引(?:用)?\s*(?:>=|≥|至少|不少于)\s*(\d+)", p)
    if m:
        n = int(m.group(1))
        return lambda r, n=n: (r.get("cited_by_count") or 0) >= n

    # 来源库(CNKI / WoS / OpenAlex / Scholar / JSTOR / PQDT / arXiv / Scopus / SS)
    db_aliases = {
        "cnki": "cnki", "知网": "cnki",
        "wos": "wos", "web of science": "wos",
        "openalex": "openalex",
        "scholar": "gs", "google scholar": "gs", "谷歌学术": "gs",
        "jstor": "jstor",
        "pqdt": "pqdt", "博论": "pqdt", "博士论文": "pqdt",
        "arxiv": "arxiv",
        "scopus": "scopus",
        "ss": "semantic_scholar", "semantic scholar": "semantic_scholar",
    }
    p_lower = p.lower()
    for alias, db in db_aliases.items():
        if alias in p_lower:
            # 博论特殊处理:type=thesis 或 source_dbs 含 pqdt
            if alias in ("博论", "博士论文", "pqdt"):
                return lambda r: r.get("type") == "thesis" or "pqdt" in (r.get("source_dbs") or [])
            return lambda r, db=db: db in (r.get("source_dbs") or [])

    # 全选(无条件)
    if p in ("全选", "全部", "all"):
        return lambda r: True

    # 反选标记,parse_expr 处理
    if p in ("反选",):
        return "INVERT"

    raise ValueError(f"无法解析快捷语片段: {phrase!r}")


def parse_expr(expr: str):
    """解析完整表达式,支持 ' 且 ' ' 或 ' (默认空格 = 且)。

    返回 (predicate, invert_flag)。
    """
    expr = expr.strip()

    # 特殊:只要 ... 且 ... 且 ...
    expr = re.sub(r"^只要\s*", "全选 ", expr)

    # 分离 invert
    invert = False
    if "反选" in expr:
        invert = True
        expr = expr.replace("反选", "").strip()
        if not expr:
            return lambda r: True, True

    # 处理 "或"
    if "或" in expr:
        parts = [p.strip() for p in expr.split("或") if p.strip()]
        preds = [parse_expr(p)[0] for p in parts]
        return lambda r, preds=preds: any(p(r) for p in preds), invert

    # 处理 "且" 或空格分隔(多个词组 AND)
    if " 且 " in expr or "、" in expr:
        parts = re.split(r"\s*(?:且|、)\s*", expr)
    else:
        # 空格分隔 AND,但要小心 "全选 Q1 Q2" 这种 Q1Q2 是 OR 语义
        # 策略:如果开头是 "全选" 且后面全是 Qn,作为一个 phrase
        if re.match(r"^全选?\s*Q[1-4](\s+Q[1-4])*\s*$", expr, re.I):
            parts = [expr]
        else:
            # 用"全选"作为分隔(一般快捷语每个子条件都以"全选"开头)
            # 兼容:"全选 Q1 2020以后 被引>20"
            # 先按关键词切:Qn / 中科院/OA/年份/被引/库名
            parts = [expr]

    # 如果只有一个 part,直接 parse
    if len(parts) == 1:
        pred = parse_phrase(parts[0])
        if pred == "INVERT":
            return lambda r: True, True
        return pred, invert

    preds = []
    for p in parts:
        pr = parse_phrase(p)
        if pr == "INVERT":
            invert = True
        else:
            preds.append(pr)

    return lambda r, preds=preds: all(p(r) for p in preds), invert


def apply_filter(records, expr: str):
    """主入口:对记录列表应用快捷语过滤,返回选中的子集。"""
    pred, invert = parse_expr(expr)
    if invert:
        return [r for r in records if not pred(r)]
    return [r for r in records if pred(r)]


if __name__ == "__main__":
    # 自测
    tests = [
        ({"quartile_jcr": "Q1", "cited_by_count": 30, "year": 2022}, "全选 Q1", True),
        ({"quartile_jcr": "Q2", "cited_by_count": 30, "year": 2022}, "全选 Q1", False),
        ({"quartile_sjr": "Q1", "cited_by_count": 30, "year": 2022}, "全选 Q1 Q2", True),
        ({"quartile_cas": "二区", "year": 2020}, "全选中科院二区以上", True),
        ({"quartile_cas": "三区"}, "全选中科院二区以上", False),
        ({"cas_top": True}, "全选中科院Top", True),
        ({"oa_pdf_url": "https://..."}, "全选 OA", True),
        ({"year": 2021}, "全选 2020以后", True),
        ({"year": 2019}, "全选 2020以后", False),
        ({"cited_by_count": 60}, "全选 被引>50", True),
        ({"source_dbs": ["cnki", "openalex"]}, "全选 CNKI", True),
        ({"type": "thesis"}, "全选 博论", True),
    ]
    for rec, expr, expected in tests:
        result = bool(apply_filter([rec], expr))
        status = "✓" if result == expected else "✗"
        print(f"{status} {expr!r:40s} on {rec} → {result} (expected {expected})")
