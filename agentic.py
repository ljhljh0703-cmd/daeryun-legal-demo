# 에이전트 방식 근거 수집: 모델이 도구(판례 검색, 판결 읽기, 참조판례 따라가기, 조문 보기)를 골라 쓰며
# 쟁점마다 직접 답하는 판결을 찾을 때까지 반복한다. 고른 판결은 검색 방식과 같은 초안 단계와 코드 관문을 지난다
import json, re, urllib.request
import agent, verify, lawapi

MAX_STEPS = 8
SYSTEM = """너는 한국 가사 소송 변호사의 판례 조사 보조다. 저장된 대법원 가사 판례에서 의뢰인 질문의 쟁점마다 직접 답하는 판결을 찾는다.
도구를 골라 쓴다.
- search_cases: 판결문 용어로 쓴 문장일수록 잘 찾는다. 의뢰인 말 그대로, 판시사항 말투, 판결요지 말투로 바꿔 가며 찾는다
- read_case: 판결을 고르기 전에 반드시 읽어 판결요지가 쟁점에 직접 답하는지 확인한다
- related_cases: 좋은 판결을 찾으면 그 판결이 참조판례로 건 판결과 그 판결을 건 판결을 본다
- read_law: 조문 원문이 필요할 때만
규칙: 도구 호출은 모두 합쳐 8번 안에서 끝낸다. 쟁점마다 1~2개, 전체 5개 이하로 고른다. 일부 또는 전부 변경된 판결이라고 표시되면 변경되지 않은 부분이 쟁점에 답할 때만 고른다. 찾지 못한 쟁점은 못 찾았다고 적는다. 마지막에 finish를 부른다."""

TOOLS = [
    {"name": "search_cases", "description": "저장된 대법원 가사 판례를 글자 검색과 벡터 검색을 합쳐 찾는다. 사건번호와 판시사항 앞부분 10건을 돌려준다.",
     "input_schema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
    {"name": "read_case", "description": "판결 하나의 판시사항과 판결요지를 읽는다. 요지가 없으면 이유에서 판시사항과 겹치는 문장을 준다.",
     "input_schema": {"type": "object", "properties": {"case_no": {"type": "string"}}, "required": ["case_no"]}},
    {"name": "related_cases", "description": "이 판결이 참조판례로 건 판결과, 이 판결을 참조판례로 건 판결의 사건번호와 판시사항 앞부분.",
     "input_schema": {"type": "object", "properties": {"case_no": {"type": "string"}}, "required": ["case_no"]}},
    {"name": "read_law", "description": "법령 조문 원문. 예: law=민법, article=839의2",
     "input_schema": {"type": "object", "properties": {"law": {"type": "string"}, "article": {"type": "string"}}, "required": ["law", "article"]}},
    {"name": "finish", "description": "조사를 끝내고 쟁점별로 고른 판결을 낸다.",
     "input_schema": {"type": "object", "properties": {
         "picks": {"type": "array", "items": {"type": "object", "properties": {"issue": {"type": "string"}, "case_nos": {"type": "array", "items": {"type": "string"}}, "reason": {"type": "string"}}, "required": ["issue", "case_nos"]}},
         "not_found": {"type": "array", "items": {"type": "string"}, "description": "근거를 찾지 못한 쟁점"}}, "required": ["picks"]}},
]


def _call(messages, tool_choice=None):
    body = {"model": agent.MODELS["판정"], "max_tokens": 1500, "system": SYSTEM, "tools": TOOLS, "messages": messages,
            "thinking": agent.THINK_OFF.get(agent.MODELS["판정"], {"type": "disabled"})}
    if tool_choice:
        body["tool_choice"] = tool_choice; body["thinking"] = {"type": "disabled"}
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(), headers={
        "x-api-key": agent._key(), "anthropic-version": "2023-06-01", "content-type": "application/json"})
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                out = json.loads(r.read().decode())
            break
        except Exception:
            if i == 2:
                raise
    u = out.get("usage", {})
    agent.USAGE["입력"] += u.get("input_tokens", 0); agent.USAGE["출력"] += u.get("output_tokens", 0)
    return out


def _snip(ag, no, n=160):
    return re.sub(r"<[^>]+>|\s+", " ", ag.store[no].get("판시사항") or "")[:n]


def _key(ag, s):
    k = verify._norm(s or "")
    if k in ag.store:
        return k
    hit = [x for x in ag.store if x.startswith(k + ",") or k.startswith(x + ",") or x.split(",")[0] == k.split(",")[0]]
    return hit[0] if hit else None


def _law(law, article):
    m = re.match(r"(\d+)(?:조)?(?:의(\d+))?", article.replace("제", "").replace(" ", ""))
    if not m:
        return "조문 번호를 읽지 못함"
    try:
        units = lawapi.get_law(law)["법령"]["조문"]["조문단위"]
    except Exception as e:
        return f"법령을 불러오지 못함: {law}"
    for j in units:
        if j.get("조문여부") == "조문" and j.get("조문번호") == m.group(1) and (j.get("조문가지번호") or None) == m.group(2):
            return j.get("조문내용", "") + " " + " ".join(h.get("항내용", "") for h in j.get("항", []) or [])
    return "해당 조문 없음"


def tool(ag, name, inp):
    if name == "search_cases":
        res = ag.hybrid(inp.get("query", ""), 10)
        return [{"사건번호": no, "판시사항": _snip(ag, no), **({"주의": "판결요지 전부가 변경된 판결"} if (ag.changed_para.get(no) or {}).get("전부") else {})} for no in res]
    if name == "read_case":
        no = _key(ag, inp.get("case_no"))
        if not no:
            return "저장된 판례에 없는 사건번호"
        ch = ag.changed_para.get(no)
        if ch and ch["전부"]:
            return {"사건번호": no, "주의": "판결요지 전부가 " + ", ".join(ch["변경한 판결"]) + "으로 변경됨. 근거로 쓰지 않는다"}
        return ag.excerpt(no)
    if name == "related_cases":
        no = _key(ag, inp.get("case_no"))
        if not no:
            return "저장된 판례에 없는 사건번호"
        out = {"이 판결이 건 판결": [{"사건번호": k, "판시사항": _snip(ag, k, 120)} for k in ag.refs.get(no, [])[:8]],
               "이 판결을 건 판결": [{"사건번호": k, "판시사항": _snip(ag, k, 120)} for k in ag.cited_by.get(no, [])[:8]]}
        return out
    if name == "read_law":
        return _law(inp.get("law", "민법"), inp.get("article", ""))
    return "없는 도구"


def collect(ag, question, plan):
    """→ (후보 [(점수, 사건번호)], 단계 기록, 못 찾은 쟁점)"""
    issues = [i.get("쟁점", "") for i in plan.get("쟁점", [])]
    messages = [{"role": "user", "content": json.dumps({"질문": question, "쟁점": issues, "하위 질문": plan.get("하위 질문", [])}, ensure_ascii=False)}]
    trace, picks, missing = [], [], []
    for step in range(MAX_STEPS + 1):
        force = {"type": "tool", "name": "finish"} if step == MAX_STEPS else None
        out = _call(messages, force)
        messages.append({"role": "assistant", "content": out["content"]})
        uses = [b for b in out["content"] if b.get("type") == "tool_use"]
        if not uses:
            messages.append({"role": "user", "content": "도구를 쓰거나 finish를 부른다."})
            continue
        results, done = [], False
        for b in uses:
            if b["name"] == "finish":
                picks = [{"쟁점": p.get("issue", ""), "사건번호": p.get("case_nos", []), "이유": p.get("reason", "")} for p in b["input"].get("picks", [])]
                missing = b["input"].get("not_found", []) or []
                trace.append({"도구": "finish", "입력": {"고른 수": sum(len(p.get("사건번호", [])) for p in picks)}})
                done = True
                break
            res = tool(ag, b["name"], b["input"])
            n = len(res) if isinstance(res, list) else (sum(len(v) for v in res.values()) if b["name"] == "related_cases" and isinstance(res, dict) else 1)
            trace.append({"도구": b["name"], "입력": b["input"], "결과 수": n})
            results.append({"type": "tool_result", "tool_use_id": b["id"], "content": json.dumps(res, ensure_ascii=False)[:6000]})
        if done:
            break
        messages.append({"role": "user", "content": results})
    cands, seen = [], set()
    for p in picks:
        for s in p.get("사건번호", []):
            no = _key(ag, s)
            ch = ag.changed_para.get(no) if no else None
            if no and no not in seen and not (ch and ch["전부"]):
                seen.add(no); cands.append((1.0, no))
    return cands[:5], trace, picks, missing
