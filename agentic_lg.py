# 에이전트 방식을 LangGraph로 옮긴 판. 도구, 지시문, 걸음 상한, 고른 판결 처리는 agentic.py 와 같고 흐름만 그래프로 짠다
# 그래프: 모델(도구 고르기) → 도구 실행 → 모델 … , finish 호출이면 끝, 걸음 상한에 닿으면 finish 강제
import json
from typing import Annotated, TypedDict
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, ToolMessage, AIMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
import agent, agentic

TOOLS = [{"name": t["name"], "description": t["description"], "input_schema": t["input_schema"]} for t in agentic.TOOLS]


class State(TypedDict):
    messages: Annotated[list, add_messages]
    steps: int
    trace: list
    picks: list
    missing: list
    done: bool


def build(ag):
    # agentic.py 와 같게: 도구 사이 생각은 켜고, finish 를 강제하는 마지막 호출만 생각을 끈다
    think = agent.THINK_OFF.get(agent.MODELS["판정"], {"type": "disabled"})
    kw = dict(model=agent.MODELS["판정"], api_key=agent._key(), max_tokens=1500, max_retries=2, timeout=120)
    free = ChatAnthropic(**kw, thinking=think).bind_tools(TOOLS)
    forced = ChatAnthropic(**kw, thinking={"type": "disabled"}).bind_tools(TOOLS, tool_choice={"type": "tool", "name": "finish"})

    def count(msg):
        u = getattr(msg, "usage_metadata", None) or {}
        agent.USAGE["입력"] += u.get("input_tokens", 0); agent.USAGE["출력"] += u.get("output_tokens", 0)

    def model(state):
        m = (forced if state["steps"] >= agentic.MAX_STEPS else free).invoke([("system", agentic.SYSTEM)] + state["messages"])
        count(m)
        return {"messages": [m], "steps": state["steps"] + 1}

    def route(state):
        last = state["messages"][-1]
        if not getattr(last, "tool_calls", None):
            return "nudge"
        return "finish" if any(c["name"] == "finish" for c in last.tool_calls) else "tools"

    def nudge(state):
        return {"messages": [HumanMessage("도구를 쓰거나 finish를 부른다.")]}

    def tools(state):
        out, trace = [], list(state["trace"])
        for c in state["messages"][-1].tool_calls:
            res = agentic.tool(ag, c["name"], c["args"])
            n = len(res) if isinstance(res, list) else (sum(len(v) for v in res.values()) if c["name"] == "related_cases" and isinstance(res, dict) else 1)
            trace.append({"도구": c["name"], "입력": c["args"], "결과 수": n})
            out.append(ToolMessage(json.dumps(res, ensure_ascii=False)[:6000], tool_call_id=c["id"]))
        return {"messages": out, "trace": trace}

    def finish(state):
        c = next(c for c in state["messages"][-1].tool_calls if c["name"] == "finish")
        picks = [{"쟁점": p.get("issue", ""), "사건번호": p.get("case_nos", []), "이유": p.get("reason", "")} for p in c["args"].get("picks", [])]
        trace = list(state["trace"]) + [{"도구": "finish", "입력": {"고른 수": sum(len(p["사건번호"]) for p in picks)}}]
        return {"picks": picks, "missing": c["args"].get("not_found", []) or [], "trace": trace, "done": True}

    g = StateGraph(State)
    g.add_node("model", model); g.add_node("tools", tools); g.add_node("nudge", nudge); g.add_node("finish", finish)
    g.set_entry_point("model")
    g.add_conditional_edges("model", route, {"tools": "tools", "finish": "finish", "nudge": "nudge"})
    g.add_edge("tools", "model"); g.add_edge("nudge", "model"); g.add_edge("finish", END)
    return g.compile()


def collect(ag, question, plan):
    """agentic.collect 와 같은 반환: (후보 [(점수, 사건번호)], 단계 기록, 고른 판결, 못 찾은 쟁점)"""
    if not hasattr(ag, "_lg"):
        ag._lg = build(ag)
    issues = [i.get("쟁점", "") for i in plan.get("쟁점", [])]
    first = json.dumps({"질문": question, "쟁점": issues, "하위 질문": plan.get("하위 질문", [])}, ensure_ascii=False)
    st = ag._lg.invoke({"messages": [HumanMessage(first)], "steps": 0, "trace": [], "picks": [], "missing": [], "done": False},
                       {"recursion_limit": 3 * agentic.MAX_STEPS + 6})
    cands, seen = [], set()
    for p in st["picks"]:
        for s in p.get("사건번호", []):
            no = agentic._key(ag, s)
            ch = ag.changed_para.get(no) if no else None
            if no and no not in seen and not (ch and ch["전부"]):
                seen.add(no); cands.append((1.0, no))
    return cands[:5], st["trace"], st["picks"], st["missing"]
