# 답에 나온 판례 인용이 저장된 원문에 실제로 있는지 코드로 대조하는 검사기
import json, re, pathlib

RAW = pathlib.Path(__file__).parent / "data" / "raw"


def _norm(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    s = re.sub(r"[ㆍ·∙•‧]", "", s)
    s = s.replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", "", s)


def load_store(raw_dir=RAW):
    """사건번호 → 원문 필드 묶음."""
    store = {}
    for f in pathlib.Path(raw_dir).glob("prec_*.json"):
        d = json.loads(f.read_text(encoding="utf-8")).get("PrecService", {})
        no = _norm(d.get("사건번호", ""))
        if no:
            store[no] = d
    return store


def check(citation, store):
    """citation = {"사건번호":..., "선고일자":..., "인용":...} → (판정, 사유)"""
    no = no_ = _norm(citation.get("사건번호"))
    doc = store.get(no)
    if doc is None:
        return "차단", "저장된 원문에 없는 사건번호"
    want_date = re.sub(r"\D", "", citation.get("선고일자", ""))
    have_date = re.sub(r"\D", "", doc.get("선고일자", ""))
    if want_date and want_date != have_date:
        return "차단", f"선고일 불일치 {want_date} != {have_date}"
    raw = citation.get("인용") or ""
    if raw.strip():
        body = "".join(_norm(doc.get(k, "")) for k in ("판시사항", "판결요지", "판례내용"))
        if not _in_order(raw, body):
            fixed = _fuzzy_span(raw, doc)
            if fixed:
                citation["원문"] = fixed
                return "통과", "표현 차이 교정"
            other = [no for no, d in store.items() if no != no_ and _in_order(raw, "".join(_norm(d.get(k, "")) for k in ("판시사항", "판결요지")))]
            if other:
                return "차단", "다른 판결의 문장 (" + ", ".join(other[:2]) + ")"
            if re.search(r"\.{3,}|…", raw) and any(0 < len(_norm(x)) < 8 for x in re.split(r"\.{3,}|…", raw)):
                if _in_order(raw, body, min_len=1):
                    return "차단", "형식 규칙(생략 앞뒤 조각 8자 미만)으로 막음. 조각은 원문에 순서대로 있음"
                return "차단", "인용 문장이 원문에 없음"
            return "차단", "인용 문장이 원문에 없음"
    return "통과", ""


def _in_order(raw, body, min_len=8):
    """생략 표시(... 또는 …)로 나뉜 조각이 원문에 순서대로 모두 있으면 참. 조각은 8자 이상만 센다."""
    parts = [_norm(p) for p in re.split(r"\.{3,}|…", raw)]
    parts = [p for p in parts if p]
    if not parts or any(len(p) < min_len for p in parts):
        return False
    pos = 0
    for p in parts:
        i = body.find(p, pos)
        if i < 0:
            return False
        pos = i + len(p)
    return True


def empty_response(doc):
    """본문 칸이 모두 비면 근거 없음."""
    return not any(_norm(doc.get(k, "")) for k in ("판시사항", "판결요지", "판례내용"))


NEG = ("없", "아니", "않", "못", "소극", "불가")


def _fuzzy_span(raw, doc, threshold=0.92):
    """생략 없는 인용이 원문 한 구간과 92% 이상 같고 부정 표현 수가 같으면 원문 구간(띄어쓰기 원형)을 돌려준다."""
    import difflib
    if re.search(r"\.{3,}|…", raw):
        return None
    q = _norm(raw)
    if len(q) < 15:
        return None
    for k in ("판결요지", "판시사항", "판례내용"):
        text = re.sub(r"<[^>]+>", " ", doc.get(k, "") or "")
        idx = [i for i, ch in enumerate(text) if _norm(ch)]
        flat = "".join(_norm(text[i]) for i in idx)
        starts = {m.start() for a in (q[:6], q[-6:]) for m in re.finditer(re.escape(a), flat)}
        for st in starts:
            for a in (st, max(0, st - len(q) + 6)):
                win = flat[a: a + len(q)]
                if len(win) < len(q) * 0.9:
                    continue
                if difflib.SequenceMatcher(None, q, win).ratio() < threshold:
                    continue
                if any(q.count(n) != win.count(n) for n in NEG):
                    return None
                b, e = idx[a], idx[a + len(win) - 1] + 1
                while b > 0 and text[b - 1] not in " ,.\n(" and idx[a] - b < 4:
                    b -= 1
                while e < len(text) and text[e] not in " ,.\n)" and e - idx[a + len(win) - 1] < 4:
                    e += 1
                return text[b:e].strip()
    return None
