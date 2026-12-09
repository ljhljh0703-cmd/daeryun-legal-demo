# 실행 기록을 변호사 화면 데이터로 바꾼다: 사건 한 건 + 인용 판결 원문 구간
import json, re, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import verify

ROOT = pathlib.Path(__file__).resolve().parent.parent
KEEP = ["id", "초안 모델", "막은 인용", "넘김", "확인할 사실", "내린 선택지 상세", "적대 시험", "초안 인용 수", "질문", "쟁점분해", "후보", "주의판례", "선택지", "내린 선택지", "답하지 못한 하위 질문",
        "고정 안내", "결과", "사유", "상태", "토큰", "차단된 인용", "옛 법리 검사", "문장 검사",
        "방식", "에이전트 단계", "에이전트가 못 찾은 쟁점", "가린 정보", "시간", "그래프 경로", "승인 대기", "반려 사유", "반려 이력"]


def clean(s):
    s = re.sub(r"<br\s*/?>", "\n", s or "")
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"[ \t]+", " ", s).strip()


def raw_ids():
    m = {}
    for f in (ROOT / "data/raw").glob("prec_*.json"):
        d = json.loads(f.read_text(encoding="utf-8")).get("PrecService", {})
        m[verify._norm(d.get("사건번호", ""))] = f.stem.split("_", 1)[1]
    return m


def locate(text, quote):
    """정규화한 글자 대조로 원문 안 위치(start,end)를 찾는다."""
    keep = [(i, c) for i, c in enumerate(text) if verify._norm(c)]
    flat = "".join(verify._norm(c) for _, c in keep)
    q = verify._norm(quote)
    for piece in [q] + [p for p in re.split(r"\.\.\.|…", q) if len(p) > 12]:
        k = flat.find(piece)
        if k >= 0:
            return keep[k][0], keep[k + len(piece) - 1][0] + 1
    return None


def case_view(r, model="Sonnet"):
    """실행 기록 하나 → 화면용 사건, 원문을 붙일 사건번호와 인용문"""
    r = dict(r)
    r.setdefault("초안 모델", model)
    r["막은 인용"] = [{"사건번호": c["사건번호"], "인용": c.get("모델 문장") or c["인용"], "이유": c["검사"].replace("차단: ", "")}
                     for o in (r.get("초안") or {}).get("선택지", []) for c in o.get("근거", []) if c.get("검사", "").startswith("차단")]
    if r.get("확인할 사실"):
        import agent
        r["확인할 사실"] = agent.filter_facts(r.get("질문", ""), r["확인할 사실"])
        if not any(agent.SPECIAL_STATUS.search(c.get("인용", "")) for o in (r.get("초안") or {}).get("선택지", []) for c in o.get("근거", [])):
            r["확인할 사실"] = [f for f in r["확인할 사실"] if "별도 연금 제도 대상" not in f]
    r["초안 인용 수"] = sum(len(o.get("근거", [])) for o in (r.get("초안") or {}).get("선택지", []))
    cited = {}
    for opt in r.get("선택지", []):
        for c in opt["근거"] + opt.get("뺀 근거", []):
            cited.setdefault(verify._norm(c["사건번호"]), []).append(c.get("원문") or c["인용"])
    for w in r.get("주의판례", []):
        cited.setdefault(verify._norm(w["사건번호"]), [])
        for n in w["변경한 판결"]:
            cited.setdefault(verify._norm(n), [])
    for b in r["막은 인용"]:
        cited.setdefault(verify._norm(b["사건번호"]), []).append(b["인용"])
    for d in r.get("내린 선택지 상세", []):
        for c in d.get("근거", []) + d.get("뺀 근거", []):
            cited.setdefault(verify._norm(c["사건번호"]), []).append(c.get("원문") or c["인용"])
    return {k: r[k] for k in KEEP if k in r}, cited


def docs_for(cited, store, ids):
    docs = {}
    for no, quotes in cited.items():
        d = store.get(no)
        if not d:
            continue
        out = {"사건번호": d.get("사건번호"), "사건명": clean(d.get("사건명")), "선고일자": d.get("선고일자"),
               "법원": d.get("법원명"), "선고": d.get("선고"), "판결유형": d.get("판결유형"),
               "판시사항": clean(d.get("판시사항")), "판결요지": clean(d.get("판결요지")),
               "참조조문": clean(d.get("참조조문")), "id": ids.get(no), "인용": []}
        body = clean(d.get("판례내용"))
        for q in quotes:
            hit = None
            for field in ("판결요지", "판시사항"):
                loc = locate(out[field], q)
                if loc:
                    hit = {"칸": field, "시작": loc[0], "끝": loc[1]}
                    break
            if not hit:
                loc = locate(body, q)
                if loc:
                    a, b = max(0, loc[0] - 300), min(len(body), loc[1] + 300)
                    hit = {"칸": "본문", "앞": body[a:loc[0]], "인용": body[loc[0]:loc[1]], "뒤": body[loc[1]:b]}
            out["인용"].append({"문장": q, "위치": hit})
        docs[no] = out
    return docs
