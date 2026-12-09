# 반려 뒤 다시 조사 시험: 사람이 쓴 질문 11개마다 첫 초안을 반려하고(사유: 앞 초안에 없는 근거 판결 하나 더), 두 번째 초안을 잰다
# 사용: python3 reject_eval.py 초 (정해진 초가 지나면 새 질문을 시작하지 않는다. 다시 돌리면 이어서 한다)
import json, sys, time, pathlib, multiprocessing as mp
BUDGET = float(sys.argv[1]); OUT = pathlib.Path("data/reject_eval_26회차_2판.jsonl")
MEMO = "앞 초안에 없는 근거 판결을 하나 더 찾아 주세요"
A = None

def cases(l):
    return sorted({c["사건번호"] for o in l.get("선택지", []) for c in o.get("근거", [])})

def work(q):
    global A
    import agent, pipeline_lg
    if A is None:
        A = agent.Agent()
    tid = "rej-" + q["id"]
    l1 = pipeline_lg.start(A, q["질문"], tid)
    r = {"id": q["id"], "1차 결과": l1.get("결과"), "1차 근거": cases(l1)}
    if l1.get("승인 대기"):
        l2 = pipeline_lg.resume(A, tid, "반려", MEMO)
        r.update({"2차 결과": l2.get("결과"), "2차 근거": cases(l2), "2차 승인 대기": bool(l2.get("승인 대기")),
                  "새 판결": sorted(set(cases(l2)) - set(r["1차 근거"])), "경로": l2.get("그래프 경로")})
    return json.dumps(r, ensure_ascii=False)

if __name__ == "__main__":
    T0 = time.time()
    done = {json.loads(x)["id"] for x in OUT.open(encoding="utf-8")} if OUT.exists() else set()
    Q = [q for q in json.load(open("questions_human.json", encoding="utf-8")) if q["id"] not in done]
    with mp.Pool(4) as pool, OUT.open("a", encoding="utf-8") as f:
        its = [pool.apply_async(work, (q,)) for q in Q[:4]]
        for it in its:
            try:
                f.write(it.get(timeout=max(1, BUDGET - (time.time() - T0))) + "\n"); f.flush()
            except Exception as e:
                print("멈춤", repr(e)[:120])
    print("남음", len(Q) - 4)
