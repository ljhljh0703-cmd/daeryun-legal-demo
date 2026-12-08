# 초안 모델 비교: 지정 질문을 답 모델을 바꿔 돌린다
import json, sys, time, agent, verify
role_model = sys.argv[1]; ids = sys.argv[2].split(",")
agent.MODELS["답"] = role_model
Q = {q["id"]: q for q in json.load(open("questions.json")) + json.load(open("questions_blind.json"))}
a = agent.Agent()
for i in ids:
    b = dict(agent.USAGE); r = a.run(Q[i]["질문"])
    t = verify._norm(Q[i]["대상"]) if Q[i]["대상"] else None
    cited = {verify._norm(c["사건번호"]) for o in r.get("선택지", []) for c in o["근거"]}
    print(i, role_model, r["결과"], "대상인용", t in cited, "선택지", len(r.get("선택지", [])), "내림", len(r.get("내린 선택지", [])), {k: agent.USAGE[k]-b[k] for k in b}, flush=True)
