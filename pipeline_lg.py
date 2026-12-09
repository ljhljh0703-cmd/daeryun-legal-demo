# 판례 검토 전체 흐름을 LangGraph 그래프로 짠 판: 개인정보 가리기 → 쟁점 분해 → 범위 나누기 → 조사와 초안 → 변호사 확인
# 범위 나누기: 재산분할, 이혼 = 조사 / 가사 기타 = 법령 기한만 안내하고 넘김 / 범위 밖 = 담당 분야로 넘김 / 분해 실패 = 한 번 다시, 또 실패면 유보
# 변호사 확인: 화면에서 돌릴 때만 그래프를 멈추고 승인, 반려를 기다린다. 평가 때는 멈추지 않고 확인 전 초안으로 끝낸다
# 반려하면 반려 사유를 붙여 같은 작업에서 다시 조사하고 초안을 낸다(두 번까지). 앞 초안과 반려 사유는 기록에 남는다
import operator
from typing import Annotated, TypedDict
from langgraph.graph import StateGraph, END
from langgraph.types import interrupt, Command
from langgraph.checkpoint.memory import MemorySaver
import agent, mask


class S(TypedDict, total=False):
    question: str
    log: dict
    plan: dict
    tries: int
    base: dict
    memo: str
    rounds: int
    path: Annotated[list, operator.add]


def build(ag, hitl=False):
    def hide(s):
        q, hidden = mask.mask(s["question"])
        log = {"질문": q, "방식": "랭그래프"}
        if hidden:
            log["가린 정보"] = hidden
        return {"question": q, "log": log, "tries": 0, "memo": "", "rounds": 0, "path": ["가리기"]}

    def decompose(s):
        plan = ag.decompose(s["question"], s["tries"])
        log = dict(s["log"]); log["쟁점분해"] = plan
        return {"plan": plan, "log": log, "base": log, "tries": s["tries"] + 1, "path": ["쟁점 분해"]}

    def route(s):
        scope = s["plan"].get("범위")
        if scope in ("재산분할", "이혼"):
            return "조사와 초안"
        if scope == "범위 밖":
            return "다른 분야로 넘김"
        if scope == "가사 기타":
            return "법령 기한 안내"
        return "쟁점 분해" if s["tries"] < 2 else "분해 실패"

    def handoff(s):
        return {"log": ag.out_of_scope(s["question"], dict(s["log"])), "path": ["다른 분야로 넘김"]}

    def other(s):
        return {"log": ag.other_family(s["question"], s["plan"], dict(s["log"])), "path": ["법령 기한 안내"]}

    def fail(s):
        log = dict(s["log"]); log["결과"] = "판단유보"; log["사유"] = "쟁점 분해 실패. 다시 실행 필요"
        return {"log": log, "path": ["분해 실패"]}

    def research(s):
        # 조사는 agentic_lg 의 도구 호출 그래프, 초안과 인용 검사는 검색 방식과 같은 코드
        q = s["question"]
        if s.get("memo"):
            # 반려 사유를 질문 뒤에 붙여 조사 에이전트와 초안 작성이 같이 보게 한다
            q += "\n\n변호사 요청: " + s["memo"]
            prev = (s["log"].get("반려 이력") or [{}])[-1].get("근거 판결") or []
            if prev:
                q += "\n앞 초안 근거 판결: " + ", ".join(prev)
        keep = (s["log"].get("반려 이력") or [{}])[-1].get("근거 판결") if s.get("memo") else None
        log = ag.back(q, dict(s["base"]), s["plan"], mode="랭그래프", keep=keep)
        log["질문"] = s["base"]["질문"]
        if s["log"].get("반려 이력"):
            log["반려 이력"] = s["log"]["반려 이력"]
        return {"log": log, "memo": "", "path": ["조사와 초안"]}

    def review(s):
        log = dict(s["log"])
        if log.get("결과") != "선택지" or not hitl:
            return {"log": log, "path": ["변호사 확인"] if hitl else []}
        d = interrupt({"질문": log["질문"], "선택지 수": len(log.get("선택지") or log.get("초안", {}).get("선택지", []))})
        if d.get("결정") == "승인":
            log["상태"] = "책임변호사 승인"
            return {"log": log, "path": ["변호사 확인"]}
        memo = d.get("메모", "").strip()
        log["상태"] = "책임변호사 반려"
        log["반려 사유"] = memo
        hist = list(log.get("반려 이력") or [])
        hist.append({"반려 사유": memo, "선택지": [o.get("선택지") for o in log.get("선택지", [])],
                     "근거 판결": sorted({c["사건번호"] for o in log.get("선택지", []) for c in o.get("근거", [])})})
        log["반려 이력"] = hist
        again = bool(memo) and s.get("rounds", 0) < 2
        return {"log": log, "memo": memo if again else "", "rounds": s.get("rounds", 0) + 1, "path": ["변호사 확인"]}

    def after_review(s):
        return "조사와 초안" if s.get("memo") else END

    g = StateGraph(S)
    for name, fn in [("가리기", hide), ("쟁점 분해", decompose), ("다른 분야로 넘김", handoff), ("법령 기한 안내", other),
                     ("분해 실패", fail), ("조사와 초안", research), ("변호사 확인", review)]:
        g.add_node(name, fn)
    g.set_entry_point("가리기")
    g.add_edge("가리기", "쟁점 분해")
    g.add_conditional_edges("쟁점 분해", route, ["조사와 초안", "다른 분야로 넘김", "법령 기한 안내", "쟁점 분해", "분해 실패"])
    g.add_edge("조사와 초안", "변호사 확인")
    g.add_conditional_edges("변호사 확인", after_review, ["조사와 초안", END])
    for n in ("다른 분야로 넘김", "법령 기한 안내", "분해 실패"):
        g.add_edge(n, END)
    return g.compile(checkpointer=MemorySaver() if hitl else None)


def run(ag, question):
    # 평가용: 멈추지 않고 끝까지
    out = build(ag).invoke({"question": question})
    log = out["log"]; log["그래프 경로"] = path(out)
    return log


def path(out):
    return list(out.get("path") or [])


_APP = {}


def start(ag, question, tid):
    # 화면용: 초안이 나오면 변호사 확인에서 멈춘다
    app = _APP.setdefault(id(ag), build(ag, hitl=True))
    cfg = {"configurable": {"thread_id": tid}}
    out = app.invoke({"question": question}, cfg)
    log = out["log"]; log["그래프 경로"] = path(out)
    if out.get("__interrupt__"):
        log["승인 대기"] = True
    return log


def resume(ag, tid, decision, memo=""):
    app = _APP[id(ag)]
    out = app.invoke(Command(resume={"결정": decision, "메모": memo}), {"configurable": {"thread_id": tid}})
    log = out["log"]; log["그래프 경로"] = path(out)
    if out.get("__interrupt__"):
        log["승인 대기"] = True
    return log
