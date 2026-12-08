# 채점용 정답 묶음을 한 번 만들어 고정한다. 대상 판결 + 같은 판시사항 항목을 다룬 판결
# 1) 모델이 질문이 묻는 대상 판결의 판시사항 항목 번호만 고른다(한 번, 파일로 고정)
# 2) 그 항목에 대상 판결이 건 참조판례, 그 항목을 같은 항목 자리에서 인용한 판결, 항목 문구가 같은 판결을 코드로 묶는다
import json, re, verify, changes, agent

PICK = """의뢰인 질문과 대법원 판결의 판시사항 항목 목록을 본다. 질문이 직접 묻는 항목 번호만 고른다. 없으면 빈 배열.
JSON 하나만 출력한다: {"항목": [1]}"""

st = verify.load_store()
clean = lambda s: re.sub(r"<[^>]+>|\s+", " ", s or "").strip()

def items(d):
    t = clean(d.get("판시사항"))
    parts = re.split(r"\[(\d+)\]|(?:^|\s)([가-하])\.", t)
    out, cur = {}, None
    for i, p in enumerate(parts):
        if i % 3 == 0:
            if p and p.strip():
                out.setdefault(cur or 1, "")
                out[cur or 1] += p.strip()
        elif p:
            cur = int(p) if p.isdigit() else "가나다라마바사아자차카타파하".index(p) + 1
    return out or {1: t}

def ref_segments(d):
    """참조판례 → [(항목 번호 집합 또는 None, 저장 키)]"""
    out = []
    for seg in clean(d.get("참조판례")).split("/"):
        labs = {int(x) for x in re.findall(r"\[(\d+)\]", seg)} or None
        for m in changes.CASE.finditer(seg):
            for k in changes.find(st.keys(), re.sub(r"\s", "", m.group(1))):
                out.append((labs, k))
    return out

def g(t):
    t = re.sub(r"[^가-힣0-9]", "", verify._norm(t)); return {t[i:i + 2] for i in range(len(t) - 1)}

def ov(a, b):
    A, B = g(a), g(b); return len(A & B) / max(1, min(len(A), len(B)))

rows = {}
for f in ["questions.json", "questions_blind.json", "questions_blind2.json"]:
    for q in json.load(open(f, encoding="utf-8")):
        if not q["대상"]:
            continue
        T = verify._norm(q["대상"]); td = st[T]; ti = items(td)
        pick = agent.claude(PICK, json.dumps({"질문": q["질문"], "판시사항 항목": [{"번호": k, "문장": v[:300]} for k, v in ti.items()]}, ensure_ascii=False), 200, "판정").get("항목", [])
        pick = [p for p in pick if p in ti] or list(ti)
        group = {T: "대상 판결"}
        for labs, k in ref_segments(td):
            if labs is None or labs & set(pick):
                group.setdefault(k, f"대상 판결 {sorted(labs) if labs else ''} 항목의 참조판례".replace("  ", " "))
        for D, dd in st.items():
            if D == T:
                continue
            di = items(dd)
            for labs, k in ref_segments(dd):
                if k == T and any(ov(di.get(l, ""), ti[p]) >= 0.4 for l in (labs or di) for p in pick):
                    group.setdefault(D, "대상 판결을 같은 항목 자리에서 인용")
            if any(ov(v, ti[p]) >= 0.9 for v in di.values() for p in pick):
                group.setdefault(D, "판시사항 항목 문구가 같음")
        rows[q["id"]] = {"질문": q["질문"], "대상": T, "고른 항목": pick, "항목 문장": [ti[p][:200] for p in pick], "묶음": group}
        print(q["id"], pick, list(group)[:8], flush=True)
json.dump(rows, open("data/answer_sets.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
