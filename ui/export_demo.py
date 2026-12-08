# 변호사 화면용 시연 데이터 묶기: 실행 기록 일부 + 인용 판결 원문 구간 → ui/demo-data.js
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import payload, verify

ROOT = payload.ROOT
PICK = [("data/demo_pii.json", ["P1"]),
        ("data/agent_runs_blind_23회차_에이전트.jsonl", ["B13"]),
        ("data/agent_runs_blind_23회차.jsonl", ["B13"]),
        ("data/agent_runs_23회차.jsonl", ["Q01", "Q11", "Q17"]),
        ("data/agent_runs_blind_23회차.jsonl", ["B15", "B18"]),
        ("data/agent_runs_23회차.jsonl", ["Q20"])]

store = verify.load_store()
ids = payload.raw_ids()
cases, cited = [], {}
for path, want in PICK:
    txt = open(ROOT / path, encoding="utf-8").read()
    if path.endswith(".json"):
        obj = json.loads(txt)
        rows = {obj["id"]: obj} if "id" in obj else obj
    else:
        rows = {json.loads(l)["id"]: json.loads(l) for l in txt.splitlines()}
    for qid in want:
        r = dict(rows[qid])
        if "haiku" in path:
            r["id"] = qid + "H"
        if "에이전트" in path:
            r["id"] = qid + "A"
        r.setdefault("방식", "에이전트" if "에이전트" in path else "검색")
        c, ct = payload.case_view(r, "Haiku" if "haiku" in path else "Sonnet")
        cases.append(c)
        for k, v in ct.items():
            cited.setdefault(k, []).extend(v)

# 적대 시험: 심어 둔 틀린 초안 6개를 검사 장치가 막는지 본 기록(반복 실행)
rt = [json.loads(l) for l in open(ROOT / "data/redteam.jsonl", encoding="utf-8")]
if rt:
    agg = {}
    for t in rt:
        for x in t["결과"]:
            a = agg.setdefault(x["심은 오류"], {"심은 오류": x["심은 오류"], "막을 장치": x["막을 장치"], "결과": x["결과"], "사유": x["사유"], "같음": 0, "횟수": 0})
            a["횟수"] += 1
            a["같음"] += x["결과"] == a["결과"]
    first = next(t for t in rt if t["질문"] == rt[0]["질문"])
    r = dict(first["실행"]); r["id"] = "RT"
    r["적대 시험"] = {"표": list(agg.values()), "반복": len({t["회차"] for t in rt}) and sum(1 for t in rt if t["질문"] == rt[0]["질문"]),
                   "질문 수": len({t["질문"] for t in rt}), "같음": all(a["같음"] == a["횟수"] for a in agg.values())}
    c, ct = payload.case_view(r, "시험 초안")
    cases.insert(0, c)
    for k, v in ct.items():
        cited.setdefault(k, []).extend(v)
docs = payload.docs_for(cited, store, ids)
data = {"사건": cases, "판결": docs, "저장 판례 수": len(store)}
(ROOT / "ui/demo-data.js").write_text("window.DEMO=" + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")
miss = [(n, q["문장"][:30]) for n, d in docs.items() for q in d["인용"] if not q["위치"]]
print("사건", len(cases), "판결", len(docs), "위치 못 찾음", miss)
