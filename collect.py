# 대법원 가사 판례 후보를 모으고 원문을 저장한다. 실패한 번호는 따로 기록한다
import json, time, pathlib, urllib.error, sys
import lawapi

C = pathlib.Path("data/candidates.json")
F = pathlib.Path("data/failed.json")
if not C.exists():
    seen = {}
    for q in ["재산분할", "이혼"]:
        for pg in (1, 2):
            r = lawapi.search_prec(q, display=100, page=pg, curt="대법원")
            for x in r:
                if x.get("사건종류명") == "가사":
                    seen[x["판례일련번호"]] = x
            if len(r) < 100:
                break
    C.write_text(json.dumps(list(seen.values()), ensure_ascii=False, indent=1), encoding="utf-8")
cands = json.loads(C.read_text(encoding="utf-8"))
failed = json.loads(F.read_text(encoding="utf-8")) if F.exists() else {}
limit = int(sys.argv[1]) if len(sys.argv) > 1 else 60
done = 0
for x in cands:
    pid = x["판례일련번호"]
    if (lawapi.RAW / f"prec_{pid}.json").exists() or pid in failed:
        continue
    if done >= limit:
        break
    try:
        lawapi.get_prec(pid)
    except urllib.error.HTTPError as e:
        failed[pid] = {"사건번호": x.get("사건번호"), "오류": e.code}
    done += 1
    time.sleep(0.4)
F.write_text(json.dumps(failed, ensure_ascii=False, indent=1), encoding="utf-8")
print("후보", len(cands), "저장", len(list(lawapi.RAW.glob("prec_*.json"))), "실패", len(failed))
