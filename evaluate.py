# 기준선(공개 API 키워드 검색)과 로컬 검색의 상위 5건 정답률 비교
import json, sys, verify, lawapi, search

Q = json.load(open("questions.json", encoding="utf-8"))
st = verify.load_store()
idx = search.Index(st)
mode = sys.argv[1] if len(sys.argv) > 1 else "all"
rows = []
for q in Q:
    if mode != "all" and q["split"] != mode:
        continue
    tgt = verify._norm(q["대상"]) if q["대상"] else None
    gold = set(q["정답"])
    api20 = lawapi.search_prec(q["검색어"], display=20, search=2, curt="대법원")
    api_nos = [verify._norm(x.get("사건번호", "")) for x in api20][:5]
    api_fam = [verify._norm(x.get("사건번호", "")) for x in api20 if x.get("사건종류명") == "가사"][:5]
    loc = idx.search(q["질문"], 5)
    loc_nos = [no for _, no in loc]
    def hit(lst):
        return (tgt in lst) if tgt else None, bool(gold & set(lst)) if tgt else None
    rows.append({"id": q["id"], "split": q["split"], "API": hit(api_nos), "API+가사": hit(api_fam),
                 "로컬": hit(loc_nos), "로컬1위점수": round(loc[0][0], 2), "로컬상위": loc_nos[:3], "API상위": api_nos[:3]})
json.dump(rows, open("data/eval_rows.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for name in ("API", "API+가사", "로컬"):
    g = [r for r in rows if r[name][0] is not None]
    print(f"{name}: 대상 적중 {sum(r[name][0] for r in g)}/{len(g)}, 관련 판례 적중 {sum(r[name][1] for r in g)}/{len(g)}")
for r in rows:
    print(r["id"], r["split"], "API", r["API"], "가사", r["API+가사"], "로컬", r["로컬"], r["로컬1위점수"])
