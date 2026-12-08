# 여러 질문셋과 회차를 프로세스 4개로 나눠 돈다. 정해진 시간이 지나면 새 질문을 시작하지 않는다
# 사용: python3 par_eval.py 초 _20회차 _21회차 ...
import json, pathlib, sys, time, multiprocessing as mp
BUDGET = float(sys.argv[1]); HARD = float(__import__("os").environ.get("HARD", "150")); TAGS = sys.argv[2:]
FILES = ["questions.json", "questions_blind.json", "questions_blind2.json", "questions_human.json"]

def out_path(qf, tag):
    return pathlib.Path("data/agent_runs" + ("" if qf == "questions.json" else "_" + qf.split("_", 1)[1].split(".")[0]) + tag + ".jsonl")

A = None
def work(job):
    global A
    import agent, verify
    if A is None:
        A = agent.Agent()
    qf, tag, q = job
    before = dict(agent.USAGE)
    try:
        r = A.run(q["질문"])
    except Exception as e:
        open("data/par_err.log", "a").write(f"{tag} {q['id']} {e!r}"[:300] + "\n")
        return None
    r["id"] = q["id"]; r["토큰"] = {k: agent.USAGE[k] - before[k] for k in before}
    tgt = verify._norm(q["대상"]) if q["대상"] else None
    r["대상 후보 포함"] = (tgt in [n for n, _ in r.get("후보", [])]) if tgt else None
    cited = {verify._norm(c["사건번호"]) for o in r.get("선택지", []) for c in o.get("근거", [])}
    r["대상 인용"] = (tgt in cited) if tgt else None
    r["정답 판단유보"] = (r.get("결과") == "판단유보") == (tgt is None)
    r["반대 방향 경고"] = sum(1 for o in r.get("선택지", []) for w in o.get("경고", []) if "반대" in w)
    r["내린 선택지 수"] = len(r.get("내린 선택지") or [])
    r["경고 수"] = sum(len(o.get("경고", [])) for o in r.get("선택지", []))
    r["뺀 근거 수"] = sum(len(o.get("뺀 근거", [])) for o in r.get("선택지", []))
    return qf, tag, json.dumps(r, ensure_ascii=False, default=str)

if __name__ == "__main__":
    T0 = time.time()
    import os, agent
    if os.environ.get("MODE", "검색") != "글자":
        # 부모에서 한 번만 불러 두고 자식 프로세스가 물려받는다(모델 적재가 느림)
        A = agent.Agent(); A.vector()
        print("적재", round(time.time() - T0), flush=True)
    jobs = []
    for tag in TAGS:
        for qf in FILES:
            p = out_path(qf, tag)
            done = {json.loads(l)["id"] for l in p.read_text(encoding="utf-8").splitlines() if l.strip()} if p.exists() else set()
            jobs += [(qf, tag, q) for q in json.load(open(qf, encoding="utf-8")) if q["id"] not in done]
    import random; random.shuffle(jobs)
    n = 0
    with mp.Pool(int(__import__("os").environ.get("PROCS", "4"))) as pool:
        pend = []
        it = iter(jobs)
        for _ in range(int(__import__("os").environ.get("PROCS", "4"))):
            j = next(it, None)
            if j: pend.append(pool.apply_async(work, (j,)))
        while pend:
            time.sleep(1)
            if time.time() - T0 > HARD:
                pool.terminate(); break
            for f in [f for f in pend if f.ready()]:
                pend.remove(f)
                res = f.get()
                if res:
                    qf, tag, line = res
                    with out_path(qf, tag).open("a", encoding="utf-8") as fh:
                        fh.write(line + "\n")
                    n += 1
                if time.time() - T0 < BUDGET:
                    j = next(it, None)
                    if j: pend.append(pool.apply_async(work, (j,)))
    print("완료", n, "남음", len(jobs) - n)
