# 의뢰인 말을 법령용어로 넓힌다. 법제처 일상용어-법령용어 연계 자료 중 판례 원문에 실제로 나오는 말만 붙인다
import json, re, pathlib, lawapi, verify

CACHE = pathlib.Path("data/term_cache.json")
JOSA = ("에서는", "으로는", "에게서", "이라도", "이면", "에서", "에게", "으로", "까지", "부터", "보다", "처럼", "인데", "은", "는", "이", "가", "을", "를", "도", "의", "에", "로", "와", "과", "만", "요")


def words(q):
    out = []
    for w in re.findall(r"[가-힣]+", q):
        for j in JOSA:
            if w.endswith(j) and len(w) > len(j) + 1:
                w = w[: -len(j)]
                break
        if len(w) >= 2:
            out.append(w)
    return out


def _load():
    return json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}


def related(term, cache):
    if term in cache:
        return cache[term]
    rel = []
    try:
        d = lawapi._get("lawSearch.do", {"target": "dlytrm", "query": term, "display": 50})
        items = d.get("dlytrmSearch", {}).get("일상용어", [])
        items = [items] if isinstance(items, dict) else items
        ex = [i for i in items if i.get("일상용어명") == term]
        if ex:
            mst = re.search(r"MST=(\d+)", ex[0]["용어간관계링크"]).group(1)
            r = lawapi._get("lawService.do", {"target": "dlytrmRlt", "MST": mst})
            links = r.get("dlytrmRltService", {}).get("일상용어", {}).get("연계용어", [])
            links = [links] if isinstance(links, dict) else links
            rel = [(x["법령용어명"], x["용어관계"]) for x in links]
    except Exception:
        rel = None
    cache[term] = rel
    return rel


def expand(q, corpus_text, kinds=("동의어",)):
    cache = _load()
    add = []
    for w in words(q):
        for name, kind in related(w, cache) or []:
            if kind in kinds and verify._norm(name) in corpus_text and name not in add:
                add.append(name)
    CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return add
