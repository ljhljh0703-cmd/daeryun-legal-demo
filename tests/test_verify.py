# 검사기가 지어낸 사건번호, 틀린 선고일, 원문에 없는 인용을 막는지 확인하는 시험
import json, sys, pathlib, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import verify

FAKE = {"PrecService": {"사건번호": "2099므1", "선고일자": "20990101",
        "판시사항": "재산분할 대상 여부", "판결요지": "<br/>장래의 퇴직급여도  분할 대상이 될 수 있다.", "판례내용": ""}}

d = tempfile.mkdtemp()
pathlib.Path(d, "prec_1.json").write_text(json.dumps(FAKE, ensure_ascii=False), encoding="utf-8")
store = verify.load_store(d)
cases = [
    ({"사건번호": "2099므1", "선고일자": "2099.01.01", "인용": "장래의 퇴직급여도 분할 대상이 될 수 있다"}, "통과"),
    ({"사건번호": "2098므9", "인용": ""}, "차단"),
    ({"사건번호": "2099므1", "선고일자": "2099.02.01"}, "차단"),
    ({"사건번호": "2099므1", "인용": "퇴직급여는 분할 대상이 아니다"}, "차단"),
    ({"사건번호": "2099므1", "인용": "장래의 퇴직급여는 분할 대상이 될 수 있다"}, "통과"),
    ({"사건번호": "2099므1", "인용": "장래의 퇴직급여도 분할 대상이 될 수 없다"}, "차단"),
    ({"사건번호": "2099므1", "인용": "장래의 ... 분할 대상이 될 수 있다"}, "차단"),
]
fail = 0
for c, want in cases:
    got, why = verify.check(c, store)
    ok = got == want
    fail += not ok
    print("통과" if ok else "실패", c.get("사건번호"), got, why)
assert verify.empty_response({"판시사항": "", "판결요지": " ", "판례내용": ""})
print("실패", fail, "건"); sys.exit(1 if fail else 0)
