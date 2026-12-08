# 질문셋 전체를 에이전트로 돌려 결과를 한 줄씩 기록한다. 이미 돈 질문은 건너뛴다
import json, pathlib, verify, agent
import sys as _s
QFILE = _s.argv[1] if len(_s.argv) > 1 else "questions.json"
import os
if os.environ.get("ANSWER_MODEL"):
    agent.MODELS["답"] = os.environ["ANSWER_MODEL"]
TAG = os.environ.get("RUN_TAG", "")
OUT = pathlib.Path("data/agent_runs" + ("" if QFILE == "questions.json" else "_" + QFILE.split("_", 1)[1].split(".")[0]) + TAG + ".jsonl")
done = {json.loads(l)["id"] for l in OUT.read_text(encoding="utf-8").splitlines()} if OUT.exists() else set()
Q = json.load(open(QFILE, encoding="utf-8"))
a = agent.Agent()
import sys, time
T0 = time.time()
for q in Q:
    if time.time() - T0 > float(os.environ.get("LIMIT", "115")):
        break
    if q["id"] in done:
        continue
    before = dict(agent.USAGE)
    try:
        r = a.run(q["질문"])
    except Exception as e:
        r = {"결과": "오류", "사유": repr(e)[:200]}
    r["id"] = q["id"]
    r["토큰"] = {k: agent.USAGE[k] - before[k] for k in before}
    tgt = verify._norm(q["대상"]) if q["대상"] else None
    r["대상 후보 포함"] = (tgt in [n for n, _ in r.get("후보", [])]) if tgt else None
    cited = {verify._norm(c["사건번호"]) for o in r.get("선택지", []) for c in o.get("근거", [])}
    r["대상 인용"] = (tgt in cited) if tgt else None
    r["정답 판단유보"] = (r.get("결과") == "판단유보") == (tgt is None)
    r["반대 방향 경고"] = sum(1 for o in r.get("선택지", []) for w in o.get("경고", []) if "반대" in w)
    r["내린 선택지 수"] = len(r.get("내린 선택지") or [])
    r["경고 수"] = sum(len(o.get("경고", [])) for o in r.get("선택지", []))
    r["뺀 근거 수"] = sum(len(o.get("뺀 근거", [])) for o in r.get("선택지", []))
    with OUT.open("a", encoding="utf-8") as f:
        f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
    print(q["id"], r.get("결과"), r["대상 후보 포함"], r["대상 인용"], r.get("차단된 인용"), r["경고 수"], r["반대 방향 경고"], r["내린 선택지 수"], r.get("사유", "")[:12], r["토큰"], flush=True)
