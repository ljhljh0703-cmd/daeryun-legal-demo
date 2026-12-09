# 범위 나누기만 이 컴퓨터 안의 모델(EXAONE 3.5 GGUF, 4비트)로 돌려 본 시험. 질문이 밖으로 나가지 않는 첫 갈림길
# 출력은 문법으로 네 범위 이름 중 하나로만 묶는다. 사용: python3 local_route.py <모델.gguf> <결과.jsonl>
import json, os, sys, time
from llama_cpp import Llama, LlamaGrammar
SYS = """너는 법률사무소 접수 분류 도구다. 의뢰인 질문의 범위를 하나 고른다.
재산분할: 이혼이나 사실혼 해소에 따른 재산분할(사실혼이 끝났는지 포함).
이혼: 이혼 사유, 이혼 위자료와 그 청구권의 상속, 양도 같은 승계 문제.
가사 기타: 양육비, 면접교섭, 친권, 반려동물, 상속 승인과 포기, 한정승인처럼 가정법원이 다루지만 재산분할과 이혼 사유가 아닌 질문.
범위 밖: 형사, 노동, 임대차, 대여금처럼 가정법원 사건이 아닌 질문.
범위 이름 하나만 출력한다."""
G = LlamaGrammar.from_string('root ::= "재산분할" | "이혼" | "가사 기타" | "범위 밖"', verbose=False)
llm = Llama(sys.argv[1], n_ctx=2048, n_threads=os.cpu_count(), verbose=False)
OUT = sys.argv[2]
done = {json.loads(l)["id"] for l in open(OUT, encoding="utf-8")} if os.path.exists(OUT) else set()
with open(OUT, "a", encoding="utf-8") as out:
    for f in ["questions.json", "questions_blind.json", "questions_blind2.json", "questions_human.json"]:
        for q in json.load(open(f, encoding="utf-8")):
            if q["id"] in done:
                continue
            t = time.time()
            r = llm.create_chat_completion([{"role": "system", "content": SYS}, {"role": "user", "content": q["질문"]}], grammar=G, max_tokens=8, temperature=0)
            out.write(json.dumps({"id": q["id"], "범위": r["choices"][0]["message"]["content"].strip(), "대상 있음": q["대상"] is not None, "초": round(time.time() - t, 1)}, ensure_ascii=False) + "\n"); out.flush()
