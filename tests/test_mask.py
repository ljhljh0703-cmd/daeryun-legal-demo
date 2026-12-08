# 가리기 규칙 시험: 개인정보는 가리고 법률 판단에 필요한 숫자와 사건번호는 그대로 둔다
import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import mask, agent

HIDE = ["900101-2345678", "010-1234-5678", "02-555-1234", "abc.kim@naver.com", "110-123-456789", "1234-5678-9012-3456",
        "테헤란로 152", "판교역로 235번길 10", "101동 1203호", "역삼동 123-4 번지", "김철수", "박영희"]
TEXT = ("저는 박영희 씨와 이혼하려고 해요. 남편 이름은 김철수이고 주민번호는 900101-2345678입니다. 연락처 010-1234-5678, 사무실 02-555-1234, "
        "메일 abc.kim@naver.com, 계좌 110-123-456789, 카드 1234-5678-9012-3456. 집은 테헤란로 152이고 회사는 판교역로 235번길 10, "
        "아파트는 101동 1203호, 시댁은 역삼동 123-4 번지예요.")
KEEP = ["2013므2250", "민법 제839조의2", "2년", "2026년 3월 5일", "1억 2천만 원", "15년", "이혼", "변호사님", "선생님", "사모님", "어머님"]
KEEP_TEXT = "2013므2250 판결과 민법 제839조의2를 보면 2년이라는데, 2026년 3월 5일 이혼했고 1억 2천만 원 집에 15년 살았어요. 변호사님, 선생님, 사모님, 어머님도 같은 말을 했어요."


def test_hide():
    out, found = mask.mask(TEXT)
    for v in HIDE:
        assert v not in out, v
    assert found["이름"] == 2


def test_keep():
    out, found = mask.mask(KEEP_TEXT)
    assert out == KEEP_TEXT, (out, found)


def test_nothing_leaves():
    """에이전트가 외부로 보내는 모든 요청 본문에 원래 값이 없어야 한다"""
    sent = []
    def fake(system, user, max_tokens=1500, role="답"):
        sent.append(user)
        return {"범위": "범위 밖"} if system is agent.DECOMPOSE else {"분야": "기타", "요약": "", "급한 점": "", "확인할 사실": []}
    real = agent.claude
    agent.claude = fake
    try:
        a = agent.Agent.__new__(agent.Agent)
        r = agent.Agent.run(a, TEXT)
    finally:
        agent.claude = real
    body = json.dumps(sent, ensure_ascii=False) + json.dumps(r, ensure_ascii=False)
    for v in HIDE:
        assert v not in body, v
    assert r["가린 정보"]["이름"] == 2


if __name__ == "__main__":
    for t in (test_hide, test_keep):
        t()
    print(mask.mask(TEXT)[0])
