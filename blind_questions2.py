# 두 번째 시험용 질문. 첫 블라인드셋을 보며 고친 뒤라 새로 만든다. 질문셋을 만든 사람이 아닌 별도 모델 호출이 판결 하나씩 보고 의뢰인 말로 바꾼다
import json, random, re, verify, changes, search, agent

GEN = """너는 이혼을 앞둔 의뢰인이다. 아래 판결의 쟁점이 내 일이라고 생각하고, 변호사에게 처음 묻는 질문을 한 문장 또는 두 문장으로 쓴다.
법률 용어(재산분할 대상, 특유재산, 청산, 변론종결, 기여도, 소극재산 등)를 쓰지 말고 일상어로 쓴다. 판결 문장을 옮기지 않는다.
JSON 하나만 출력한다: {"질문": "..."}"""

OUT = """너는 법률 상담을 받으려는 일반인이다. 이혼, 재산분할과 관계없는 다른 분야(형사, 노동, 임대차, 상속, 교통사고 등)의 질문을 5개 쓴다. 분야를 겹치지 않게.
JSON 하나만 출력한다: {"질문": ["...", "..."]}"""

random.seed(20261209)
st = verify.load_store()
used = {verify._norm(q["대상"]) for f in ("questions.json", "questions_blind.json") for q in json.load(open(f, encoding="utf-8")) if q["대상"]}
over = set()
for c in changes.overruled_map(st):
    over.update(changes.find(st.keys(), c))
pool = [no for no, d in st.items() if "839조의2" in (d.get("참조조문") or "") and no not in used and no not in over and (d.get("판시사항") or "").strip()]
pick = random.sample(pool, min(15, len(pool)))
rows = []
for no in pick:
    d = st[no]
    text = re.sub(r"<[^>]+>|\s+", " ", (d.get("사건명") or "") + " / " + (d.get("판시사항") or ""))[:700]
    q = agent.claude(GEN, text, 300, "분해").get("질문", "")
    g1, g2 = set(search.grams(q)), set(search.grams(d.get("판시사항") or ""))
    rows.append({"id": f"C{len(rows)+1:02d}", "split": "블라인드2", "질문": q, "대상": d.get("사건번호"),
                 "정답": [no], "판시사항 겹침": round(len(g1 & g2) / max(1, len(g1)), 2)})
for q in agent.claude(OUT, "질문 5개", 600, "분해").get("질문", [])[:5]:
    rows.append({"id": f"C{len(rows)+1:02d}", "split": "블라인드2", "질문": q, "대상": None, "정답": []})
json.dump(rows, open("questions_blind2.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for r in rows:
    print(r["id"], r["대상"], r.get("판시사항 겹침"), r["질문"])
print(agent.USAGE)
