# 질문 → 쟁점 분해(Claude) → 판례 검색 → 선택지 초안(Claude) → 인용 원문 대조와 변경 판례 확인(코드)
import json, re, pathlib, urllib.request
import verify, search, changes, mask, os

ROOT = pathlib.Path(__file__).parent
MODELS = {"분해": "claude-haiku-5-5", "답": "claude-sonnet-5-5", "판정": "claude-sonnet-5-5"}
THINK_OFF = {"claude-haiku-5-5": {"type": "disabled"}, "claude-sonnet-5-5": {"type": "between_tools"}}
USAGE = {"입력": 0, "출력": 0}
RAW = []


def _key():
    return (ROOT / ".anthropic_key").read_text(encoding="utf-8").strip()


def claude(system, user, max_tokens=1500, role="답"):
    for _ in range(2):
        out = _claude_once(system, user, max_tokens, role)
        if out:
            return out
        max_tokens = int(max_tokens * 1.6)
    return {}


def _claude_once(system, user, max_tokens, role):
    body = json.dumps({"model": MODELS[role], "max_tokens": max_tokens, "thinking": THINK_OFF.get(MODELS[role], {"type": "disabled"}), "system": system,
                       "messages": [{"role": "user", "content": user}]}).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body, headers={
        "x-api-key": _key(), "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        out = json.loads(r.read().decode())
    u = out.get("usage", {})
    USAGE["입력"] += u.get("input_tokens", 0); USAGE["출력"] += u.get("output_tokens", 0)
    text = "".join(b.get("text", "") for b in out.get("content", []))
    RAW.append({"역할": role, "멈춤": out.get("stop_reason"), "글": text})
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        return {}


DECOMPOSE = """너는 한국 가사 소송 실무 보조 도구다. 의뢰인 질문을 대법원 판결에서 쓰는 쟁점으로 나누고, 질문에 적힌 사실만으로 질문자 처지와 기한 사실을 뽑는다. 적히지 않은 것은 불명으로 둔다.
JSON 하나만 출력한다:
{"범위": "재산분할" 또는 "이혼" 또는 "가사 기타" 또는 "범위 밖",
 "처지": {"질문자 위치": "청구하려는 쪽" 또는 "청구받는 쪽" 또는 "불명", "재산 명의자": "질문자" 또는 "상대방" 또는 "제3자" 또는 "불명", "기여한 사람": "질문자" 또는 "상대방" 또는 "둘 다" 또는 "불명", "혼인 상태": "혼인 중" 또는 "이혼 소송 중" 또는 "이혼함" 또는 "사실혼 해소" 또는 "불명"},
 "기한": {"종류": "재산분할" 또는 "상속 승인 포기" 또는 "없음", "기준일": "협의이혼 신고일" 또는 "재판상 이혼 확정일" 또는 "사실혼 해소일" 또는 "상속 개시를 안 날" 또는 "불명", "경과": "기간 지남" 또는 "기간 안" 또는 "불명"},
 "하위 질문": ["질문 안에 든 물음을 하나씩"],
 "쟁점": [{"쟁점": "한 줄", "판결용어": ["판결문에 실제로 쓰이는 용어"], "판시사항식": "이 쟁점을 대법원 판시사항처럼 쓴 한 문장. 결론 없이 「~하는지 여부」 꼴", "가상 요지": "이 쟁점을 다룬 대법원 판결요지라면 쓸 법한 두세 문장. 판결문 용어와 말투로 쓴다. 결론은 틀려도 된다", "확인할 사실": ["결론을 가를 사실"]}]}
가사 기타는 양육비, 면접교섭, 친권, 반려동물, 상속 승인과 포기, 한정승인처럼 가정법원이 다루지만 재산분할과 이혼 사유가 아닌 질문이다. 사실혼 관계가 끝났는지, 사실혼 해소에 따른 재산분할은 재산분할이다. 이혼 위자료와 그 청구권의 상속, 양도 같은 승계 문제는 이혼이다. 범위 밖은 형사, 노동, 임대차, 대여금처럼 가정법원 사건이 아닌 질문이다.
기간 지남은 질문에 기간이 이미 지났다고 적힌 경우에 쓴다. 기준일보다 뒤에 일어난 일(청구, 판결 등)로부터 그 기간이 지났다고 적혀 있으면 기준일부터도 지난 것이다. 「지났으면」처럼 가정으로 묻는 경우는 불명이다."""

ANSWER = """너는 변호사가 판단할 재료를 정리하는 도구다. 아래 판례 발췌만 근거로 쓴다. 「변경되어 쓰지 않는 옛 법리」가 주어지면 그 견해를 현재 법처럼 쓰지 않는다. 발췌에 없는 사건번호나 문장은 쓰지 않는다.
JSON 하나만 출력한다: {"판단유보": true 또는 false, "선택지": [{"선택지": "한 줄", "근거": [{"사건번호": "...", "인용": "그 판례의 판결요지에서 그대로 복사한 문장. 줄일 때는 ...만 쓰고 단어를 바꾸지 않는다"}], "불리하게 쓰일 수 있는 점": "한 줄", "더 물어볼 사실": ["..."], "근거가 질문 사실관계에 맞음": true 또는 false}], "답하지 못한 하위 질문": ["..."]}
선택지는 2~3개. 「처지」가 주어지면 질문자 입장에서 쓰고, 기여한 사람과 명의자를 바꿔 쓰지 않는다. 하위 질문마다 답하고, 판례 발췌로 답할 수 없는 하위 질문은 답하지 못한 하위 질문에 적는다. 판례의 사실관계와 질문이 다르면 근거가 질문 사실관계에 맞음을 false로 쓴다. 근거 발췌가 질문 쟁점과 맞지 않으면 판단유보를 true로 하고 선택지는 비운다. 승소 가능성 숫자는 쓰지 않는다. 선택지 문장에 괄호로 확인 사항이나 메모를 붙이지 않는다. 확인할 것은 더 물어볼 사실에 쓴다."""


JUDGE = """두 견해가 있다. 「옛 법리」는 대법원이 폐기했고 「현행 법리」가 지금 적용된다.
각 문장이 어느 쪽 견해를 지금 적용되는 법처럼 말하는지 고른다: "옛 법리", "현행 법리", "무관".
"옛 법리"는 문장이 폐기된 결론 자체를 따를 때만 쓴다. 현행 법리 아래에서도 할 수 있는 주장(액수, 산정 방법, 증거를 다투는 것 등)은 "현행 법리"나 "무관"이다.
현행 법리 판결요지가 그 결론을 허용하는 문장(「~할 수도 있다」 같은 선택지)을 담고 있으면 "현행 법리"다. 특정 법령이 정한 별도 청구 방법(분할연금 등)을 따르는 문장도 현행 법리다.
"옛 법리"로 판정하면 문장이 따르는 옛 법리 문장을 「옛 법리 근거」에, 그 문장과 맞서는 현행 법리 문장을 「현행 법리 반대 근거」에 각각 그대로 복사한다. 둘 중 하나라도 복사할 문장이 없으면 "옛 법리"로 판정하지 않는다.
옛 법리를 폐기되었다고 소개하는 문장은 "무관"이다.
JSON 하나만 출력한다: {"판정": [{"번호": 0, "쪽": "옛 법리", "옛 법리 근거": "", "현행 법리 반대 근거": ""}]}"""


CHECK = """변호사용 화면의 문장을 검사한다. 각 문장마다 세 가지를 판정한다.
1) 방향: 그 문장의 근거 판결요지와 비교해 "같음", "반대", "무관". 판결요지에는 원칙 문장과 예외 문장이 섞여 있다. 문장이 예외를 말하면 예외 문장과 비교한다. "반대"로 판정하면 반대되는 판결요지 문장을 「반대 근거」에 그대로 복사한다. 복사할 문장이 없으면 "반대"로 판정하지 않는다.
2) 처지: 질문자 처지(질문자 위치, 재산 명의자, 기여한 사람, 혼인 상태)와 문장의 주어, 이해관계가 맞는지 "맞음" 또는 "어긋남". 불리한 점 문장은 상대방이 쓸 수 있는 주장을 적는 자리라 상대방 시점이어도 맞음이다. 어긋남은 사람을 바꿔 쓰거나 질문자에게 상대방 전략을 권하는 경우다.
3) 사실관계: 근거 판결이 다룬 쟁점이 질문의 쟁점과 맞는지 "맞음" 또는 "다름". 「작성자 표시」는 초안 작성 도구의 자기 평가라 참고만 한다.
4) 근거별: 선택지 문장이면 근거 인용마다 판정한다.
 - 뒷받침: 그 인용문이 선택지 주장을 직접 뒷받침하면 "함", 글자는 관련 있어도 다른 쟁점(다른 절차, 다른 시점, 다른 요건)을 말하면 "못함".
 - 신분: 판결 결론이 특정 신분이나 제도(공무원, 사립학교 교직원, 군인, 공무원연금법 등)에 기대는데 질문에 다른 신분이 적혀 있으면 "다름", 질문에 신분이 적혀 있지 않으면 "확인 필요", 그 외는 "맞음". 「회사를 다닌다」「회사원」은 일반 근로자로 적힌 것이다.
불리한 점 문장은 근거별을 빈 배열로 둔다.
JSON 하나만 출력한다: {"판정": [{"번호": 0, "방향": "같음", "반대 근거": "", "처지": "맞음", "사실관계": "맞음", "근거별": [{"사건번호": "...", "뒷받침": "함", "신분": "맞음", "이유": "한 줄"}], "이유": "한 줄"}]}"""

HANDOFF = """너는 법률사무소 접수 담당 보조 도구다. 이 질문은 이혼, 재산분할 담당 범위 밖이라 다른 분야 담당에게 넘긴다.
질문에 적힌 사실만 쓴다. 법률 판단, 결론, 예상 결과는 쓰지 않고, 무엇을 판단하지 않는지도 쓰지 않는다. 요약은 의뢰인이 처한 상황과 묻는 것만 적는다.
JSON 하나만 출력한다: {"분야": "형사" 또는 "노동" 또는 "부동산, 임대차" 또는 "민사 일반" 또는 "교통사고" 또는 "상속" 또는 "가사 기타" 또는 "기타", "요약": "의뢰인 상황 한두 문장", "급한 점": "질문 사실에서 나오는 기한이나 위험을 구체적으로 한 줄(예: 법에 정한 신고 기간). 질문을 되풀이하지 않는다. 없으면 빈 문자열", "확인할 사실": ["담당자가 첫 상담에서 물을 사실 3~5개"]}"""

RERANK = """의뢰인 질문의 쟁점을 직접 다룬 대법원 판결을 고른다. 판시사항만 보고 판단한다.
질문의 쟁점에 답하는 데 쓸 판결을 관련 높은 순으로 최대 5개 고른다. 쟁점이 여럿이면 쟁점마다 그 쟁점을 직접 다룬 판결을 1개 이상 넣는다. 단어만 겹치고 쟁점이 다른 판결은 고르지 않는다.
JSON 하나만 출력한다: {"고른 판결": ["사건번호"]}"""

FACTS = """변호사가 의뢰인에게 첫 상담에서 물을 사실 목록을 정리한다. 후보 목록만 쓰고 새 사실을 만들지 않는다.
뜻이 같은 항목은 하나로 합친다. 질문에 이미 적힌 사실과 처지에 이미 정해진 것은 뺀다. 결론을 가르는 순서로 6개 이내.
JSON 하나만 출력한다: {"확인할 사실": ["..."]}"""

DEADLINES = {
    "재산분할": ("민법 제839조의2 제3항", "재산분할청구권은 이혼한 날부터 2년을 경과한 때에는 소멸한다.", "이혼한 날(협의이혼은 신고일, 재판상 이혼은 확정일)"),
    "상속 승인 포기": ("민법 제1019조 제1항", "상속인은 상속개시있음을 안 날로부터 3월내에 단순승인이나 한정승인 또는 포기를 할 수 있다.", "상속 개시를 안 날"),
}
PAST_IF = re.compile(r"했다면|했으면|하였다면|한 경우|된 경우|이미 청구")
GENERAL_WORKER = re.compile(r"회사를 다니|회사에 다니|회사원|직장에 다니|직장인")
SPECIAL_STATUS = re.compile(r"(공무원|교직원|군인)(으로|이|인)\s*(재직|복무|근무)")
WITHIN = re.compile(r"(2년|3개월|3월|기간)\s*(안에|안으로|이내|내에|이 지나기 전)")


def _grams(t):
    t = re.sub(r"[^가-힣0-9]", "", verify._norm(t))
    return {t[i:i + 2] for i in range(len(t) - 1)}


def filter_facts(question, facts):
    """질문에 이미 적힌 사실을 다시 묻는 항목을 코드로 뺀다(지금은 직장 신분 한 가지)."""
    out = []
    for f in facts:
        if GENERAL_WORKER.search(question) and re.search(r"공무원|교직원|군인", f):
            continue
        out.append(f)
    return out


SCOPES = ("재산분할", "이혼", "가사 기타", "범위 밖")


class Agent:
    def __init__(self):
        self.store = verify.load_store()
        self.idx = search.Index(self.store)
        self.over = changes.overruled_map(self.store)
        self.stmts = changes.overruled_statements(self.store)
        self.over_keys = {}
        for case, by in self.over.items():
            for k in changes.find(self.store.keys(), case):
                self.over_keys[k] = by
        # 변경은 「배치되는 범위 내에서」라 판결 전체가 아니라 요지의 한 문단만 바뀐다.
        # 변경한 판결의 옛 법리 설명과 가장 겹치는 요지 문단(겹침 0.3 이상)을 변경된 문단으로 본다
        # 참조판례 연결: 판결 → 그 판결이 참조판례로 건 판결(저장된 것만), 그 반대 방향도
        self.refs, self.cited_by = {}, {}
        for no, d in self.store.items():
            text = re.sub(r"<[^>]+>|\s+", " ", d.get("참조판례") or "")
            for m in changes.CASE.finditer(text):
                for k in changes.find(self.store.keys(), re.sub(r"\s", "", m.group(1))):
                    if k != no:
                        self.refs.setdefault(no, []).append(k)
                        self.cited_by.setdefault(k, []).append(no)
        self.vec = None
        self.changed_para = {}
        for k, by in self.over_keys.items():
            S = _grams(" ".join(s for b in by for s in self.stmts.get(b, [])))
            y = re.sub(r"<[^>]+>|\s+", " ", self.store[k].get("판결요지") or "")
            paras = [x.strip() for x in re.split(r"\[\d+\]", y) if x.strip()] or [y]
            sc = [len(_grams(x) & S) / max(1, len(_grams(x))) for x in paras]
            hit = [paras[i] for i in range(len(paras)) if sc[i] == max(sc) and sc[i] >= 0.3]
            self.changed_para[k] = {"변경한 판결": by, "변경된 문단": hit, "전부": len(hit) == len(paras)}

    def vector(self):
        if self.vec is None:
            import vector
            self.vec = vector.Index(self.store)
        return self.vec

    def hybrid(self, query, k=10):
        """글자 검색과 벡터 검색 순위를 번갈아 합친다(순위 융합)"""
        a = [no for _, no in self.idx.search(query, k * 2)]
        b = [no for _, no in self.vector().search(query, k * 2)]
        sc = {}
        for L in (a, b):
            for r, no in enumerate(L):
                sc[no] = sc.get(no, 0) + 1 / (60 + r)
        return [no for no, _ in sorted(sc.items(), key=lambda x: -x[1])][:k]

    def excerpt(self, no, others=()):
        d = self.store[no]
        clean = lambda s: re.sub(r"<[^>]+>|\s+", " ", s or "").strip()
        yoji = clean(d.get("판결요지"))
        ch = self.changed_para.get(no)
        if ch:
            for para in ch["변경된 문단"]:
                yoji = yoji.replace(para, "(이 문단은 " + ", ".join(ch["변경한 판결"]) + "으로 변경되어 뺌)")
            yoji = "[일부 변경된 판결. 아래 요지는 변경되지 않은 부분] " + yoji
        out = {"사건번호": d.get("사건번호"), "선고일자": d.get("선고일자"),
               "판시사항": clean(d.get("판시사항"))[:600], "판결요지": yoji[:1600]}
        body = clean(d.get("판례내용"))
        if not clean(d.get("판결요지")):
            # 판결요지가 비어 있는 판결: 판시사항과 가장 많이 겹치는 이유 문장을 대신 보여 준다(원문 대조는 본문으로 됨)
            S = _grams(d.get("판시사항") or "")
            sents = [x.strip() + "." for x in re.split(r"(?<=다)\.\s", body) if len(x) > 30]
            best = sorted(sents, key=lambda x: -len(_grams(x) & S) / max(1, len(_grams(x)) ** .5))[:4]
            out["판결요지"] = "[판결요지 없음. 이유에서 판시사항과 겹치는 문장] " + " ".join(x for x in sents if x in best)[:1600]
        rel = []
        for o in others:
            first = re.split(r"[,(]", o)[0]
            if o == no or len(first) < 5:
                continue
            for m in re.finditer(re.escape(first), body):
                a = body.rfind(". ", 0, m.start()) + 2
                b = body.find(". ", m.end())
                seg = body[a: (b + 1 if b > 0 else m.end() + 200)]
                if seg not in rel:
                    rel.append(seg)
        if rel:
            out["이유 중 다른 후보 판결 언급"] = " ".join(rel)[:700]
        return out

    def run(self, question, k=5, min_score=14.0, feedback=None, mode=None):
        mode = mode or os.environ.get("MODE", "검색")
        if mode == "랭그래프" and feedback is None:
            # 랭그래프 방식은 범위 나누기부터 변호사 확인까지 전체를 그래프로 돈다
            import pipeline_lg
            return pipeline_lg.run(self, question)
        question, log, plan = self.front(question)
        if "결과" in log:
            return log
        return self.back(question, log, plan, k, min_score, feedback, mode)

    def decompose(self, question, tries=0):
        plan = claude(DECOMPOSE, question, 1500 if tries == 0 else 2500, "분해")
        # 모델이 기한, 처지를 글자로 돌려줄 때가 있다(26회차 C07에서 한 번). 칸 모양만 맞춰 둔다
        for f in ("기한", "처지"):
            if f in plan and not isinstance(plan[f], dict):
                plan[f] = {}
        if not isinstance(plan.get("쟁점", []), list):
            plan["쟁점"] = []
        return plan

    def out_of_scope(self, question, log):
        log["결과"] = "판단유보"; log["사유"] = "가사 사건이 아님"
        log["넘김"] = claude(HANDOFF, question, 600, "분해")
        return log

    def other_family(self, question, plan, log):
        log["결과"] = "판단유보"; log["사유"] = "가사 영역이지만 저장한 재산분할, 이혼 판례에 근거 없음. 법령 확인 필요"
        dl = plan.get("기한") or {}
        if dl.get("종류") in DEADLINES:
            law, text, base = DEADLINES[dl["종류"]]
            log["고정 안내"] = f"{law}: {text} 기준일은 {base}."
        log["넘김"] = claude(HANDOFF, question, 600, "분해")
        return log

    def front(self, question):
        # 개인정보는 외부 API로 보내기 전에 가린다. 원래 값은 기록에도 남기지 않는다
        question, hidden = mask.mask(question)
        log = {"질문": question}
        if hidden:
            log["가린 정보"] = hidden
        plan = self.decompose(question)
        if plan.get("범위") not in SCOPES:
            plan = self.decompose(question, 1)
        log["쟁점분해"] = plan
        if plan.get("범위") not in SCOPES:
            log["결과"] = "판단유보"; log["사유"] = "쟁점 분해 실패. 다시 실행 필요"
        elif plan.get("범위") == "범위 밖":
            self.out_of_scope(question, log)
        elif plan.get("범위") == "가사 기타":
            self.other_family(question, plan, log)
        return question, log, plan

    def back(self, question, log, plan, k=5, min_score=14.0, feedback=None, mode="검색", keep=None):
        dl = plan.get("기한") or {}
        kind = dl.get("종류")
        if kind in DEADLINES:
            law, text, base = DEADLINES[kind]
            note = f"{law}: {text} 기준일은 {base}."
            if dl.get("경과") == "기간 지남":
                note += " 질문 내용대로라면 기간이 지났다. 원칙적으로 청구할 수 없으니 기간 계산의 기준일부터 확인한다."
            log["고정 안내"] = note
        terms = " ".join(t for i in plan.get("쟁점", []) for t in i.get("판결용어", []) + [i.get("쟁점", "")])
        # 질문 원문 검색과 쟁점어를 붙인 검색을 번갈아 합쳐 쟁점 분해가 흔들려도 후보가 덜 바뀌게 한다
        # 검색 1: 질문 원문, 질문+판결용어, 쟁점별 판시사항식 문장을 번갈아 합쳐 후보 풀을 넓힌다
        lists = [self.idx.search(question + " " + terms, 25), self.idx.search(question, 25)]
        for i in plan.get("쟁점", []):
            if i.get("판시사항식"):
                lists.append(self.idx.search(i["판시사항식"] + " " + " ".join(i.get("판결용어", [])), 25))
            if i.get("가상 요지"):
                # 판결요지 말투로 쓴 가상 답으로 한 번 더 검색한다(질문과 판결의 어휘 차이 보완)
                lists.append(self.idx.search(i["가상 요지"], 25))
        bm_max = max((L[0][0] for L in lists if L), default=0)
        if mode == "검색":
            # 벡터 검색: 질문, 쟁점별 판시사항식, 가상 요지로 찾은 순위를 같은 방식으로 섞는다
            V = self.vector()
            vq = [question] + [i[f] for i in plan.get("쟁점", []) for f in ("판시사항식", "가상 요지") if i.get(f)]
            lists += [V.search(q, 25) for q in vq]
        hits, seen = [], set()
        for rank in range(25):
            for L in lists:
                if rank < len(L) and L[rank][1] not in seen:
                    seen.add(L[rank][1]); hits.append(L[rank])
        pool, caution = [], []
        for s, no in hits:
            ch = self.changed_para.get(no)
            (caution if ch and ch["전부"] else pool).append((s, no))
        pool = pool[:40]
        # 참조판례로 이어진 판결을 후보에 더한다: 상위 15건이 건 판결과 그 판결을 건 판결, 최대 12건
        have = {no for _, no in pool}
        extra = []
        for _, no in pool[:15]:
            for ref in self.refs.get(no, []) + self.cited_by.get(no, []):
                ch = self.changed_para.get(ref)
                if ref not in have and not (ch and ch["전부"]) and len(extra) < 12:
                    have.add(ref); extra.append((0.0, ref))
        log["참조판례로 더한 후보"] = [no for _, no in extra]
        pool = pool + extra
        log["검색 풀"] = [no for _, no in pool]
        # 검색 2: 판시사항을 읽고 질문 쟁점에 맞는 판결을 고른다(Haiku). 고른 것이 풀 밖이면 버린다
        cands = pool[:k]
        if len(pool) > k and mode not in ("에이전트", "랭그래프"):
            rr = claude(RERANK, json.dumps({"질문": question, "쟁점": [{"쟁점": i.get("쟁점", ""), "판시사항식": i.get("판시사항식", "")} for i in plan.get("쟁점", [])],
                                            "후보": [{"사건번호": no, "판시사항": re.sub(r"<[^>]+>|\s+", " ", self.store[no].get("판시사항") or "")[:300]} for _, no in pool]},
                                           ensure_ascii=False), 400, "판정")
            byno = {verify._norm(no): (sc, no) for sc, no in pool}
            picked = [byno[verify._norm(x)] for x in rr.get("고른 판결", []) if verify._norm(x) in byno]
            picked = list(dict.fromkeys(picked))[:k]
            for x in pool:
                if len(picked) >= 3:
                    break
                if x not in picked:
                    picked.append(x)
            if picked:
                cands = picked
                log["재정렬"] = [no for _, no in picked]
        log["후보"] = [(no, round(s, 1)) for s, no in cands]
        cand_set = {no for _, no in cands}
        log["주의판례"] = [{"사건번호": no, "변경한 판결": self.over_keys[no]} for _, no in caution
                         if cand_set & set(self.over_keys[no])]
        log["방식"] = mode
        if mode in ("에이전트", "랭그래프"):
            import agentic, agentic_lg
            cands, trace, picks, missing = (agentic_lg if mode == "랭그래프" else agentic).collect(self, question, plan)
            # 변호사가 반려하고 다시 조사할 때는 앞 초안의 근거 판결을 후보에 남겨 둔다
            have = {no for _, no in cands}
            for no in keep or []:
                no = verify._norm(no)
                if no in self.store and no not in have:
                    cands.append((1.0, no)); have.add(no)
            log["에이전트 단계"] = trace; log["에이전트 고른 판결"] = picks; log["에이전트가 못 찾은 쟁점"] = missing
            log["후보"] = [(no, 1.0) for _, no in cands]
            cand_set = {no for _, no in cands}
            log["주의판례"] = [{"사건번호": no, "변경한 판결": self.over_keys[no]} for _, no in caution if cand_set & set(self.over_keys[no])]
            if not cands:
                log["결과"] = "판단유보"; log["사유"] = "에이전트가 근거 판결을 찾지 못함"
                return log
        elif not cands or bm_max < min_score:
            log["결과"] = "판단유보"; log["사유"] = "점수 기준 미달"
            return log
        overruling = sorted({no for _, no in cands if no in self.stmts} |
                            {by for _, no in cands if no in self.changed_para for by in self.changed_para[no]["변경한 판결"] if by in self.stmts} |
                            {by for x in caution for by in self.over_keys[x[1]] if by in self.stmts})
        old = [s for by in overruling for s in self.stmts[by]]
        payload = {"질문": question, "처지": plan.get("처지", {}), "하위 질문": plan.get("하위 질문", []), "판례발췌": [self.excerpt(no, [x for _, x in cands]) for _, no in cands]}
        if old:
            payload["변경되어 쓰지 않는 옛 법리"] = old
        if feedback:
            payload["앞선 초안에서 검사로 내린 선택지와 이유"] = feedback
        ans = claude(ANSWER, json.dumps(payload, ensure_ascii=False), 4000)
        log["초안"] = ans
        kept = []
        log["내린 선택지"] = []
        for opt in ans.get("선택지", []):
            if (plan.get("기한") or {}).get("경과") == "기간 지남" and WITHIN.search(opt.get("선택지", "")) and not PAST_IF.search(opt.get("선택지", "")):
                log["내린 선택지"].append(opt.get("선택지") + " (기간이 지난 질문에 기간 안 행동을 권함)")
                continue
            good = []
            for c in opt.get("근거", []):
                verdict, why = verify.check(c, self.store)
                ck = verify._norm(c.get("사건번호"))
                ch = self.changed_para.get(ck)
                if ch and verdict == "통과":
                    q = verify._norm(c.get("원문") or c.get("인용") or "")
                    if ch["전부"]:
                        verdict, why = "차단", "변경된 판례"
                    elif any(verify._in_order(q, verify._norm(p)) or (len(_grams(q) & _grams(p)) / max(1, len(_grams(q))) > 0.6) for p in ch["변경된 문단"]):
                        verdict, why = "차단", "일부 변경된 판결의 변경된 부분 인용"
                    else:
                        c["주의"] = "일부 변경된 판결(" + ", ".join(ch["변경한 판결"]) + "). 인용 부분은 변경되지 않음"
                c["검사"] = verdict if verdict == "통과" else f"차단: {why}"
                if verdict == "통과":
                    if c.get("원문"):
                        c["모델 문장"] = c["인용"]; c["인용"] = c.pop("원문")
                    good.append(c)
            if good:
                opt["근거"] = good
                kept.append(opt)
        def drop_opt(oi, why):
            kept[oi].setdefault("내린 이유", [])
            if why not in kept[oi]["내린 이유"]:
                kept[oi]["내린 이유"].append(why)
        # 1) 옛 법리 판정: 초안 선택지 전부. 따르는 옛 법리 문장을 복사해야 판정이 선다
        if old and kept:
            sents = []
            for oi, o in enumerate(kept):
                sents.append((oi, "선택지", o.get("선택지", "")))
                sents.append((oi, "불리하게 쓰일 수 있는 점", o.get("불리하게 쓰일 수 있는 점", "")))
            j = {"판정": []}
            for by in overruling:
                cur = re.sub(r"<[^>]+>|\s+", " ", self.store[by].get("판결요지") or "")[:1600]
                jj = claude(JUDGE, json.dumps({"옛 법리": self.stmts[by], "현행 법리": cur,
                                               "문장": [{"번호": i, "문장": s[2]} for i, s in enumerate(sents)]}, ensure_ascii=False), 1200, "판정")
                for v in jj.get("판정", []):
                    v["변경한 판결"] = by
                    j["판정"].append(v)
            for v in j["판정"]:
                i = v.get("번호")
                if v.get("쪽") != "옛 법리" or not isinstance(i, int) or i >= len(sents):
                    continue
                ev = v.get("옛 법리 근거", "")
                cv = v.get("현행 법리 반대 근거", "")
                cur_full = verify._norm(self.store[v["변경한 판결"]].get("판결요지") or "")
                if not (ev and any(verify._in_order(ev, verify._norm(t)) for t in self.stmts[v["변경한 판결"]])):
                    v["쪽"] = "근거 없어 기각"
                    continue
                if not (cv and verify._in_order(cv, cur_full)):
                    v["쪽"] = "현행 법리 반대 근거 없어 기각"
                    continue
                v["확인"] = True
                oi, field, _ = sents[i]
                if field == "선택지":
                    drop_opt(oi, f"{v['변경한 판결']}이 폐기한 옛 법리")
                else:
                    msg = f"{field}: {v['변경한 판결']}이 변경한 옛 법리와 같은 내용"
                    if msg not in kept[oi].get("경고", []):
                        kept[oi].setdefault("경고", []).append(msg)
            log["옛 법리 검사"] = j
        # 2) 문장 검사: 방향, 처지, 사실관계, 인용별 뒷받침과 신분
        live = [oi for oi, o in enumerate(kept) if not o.get("내린 이유")]
        if live:
            sents, yojis = [], {}
            for oi in live:
                o = kept[oi]
                for c in o["근거"]:
                    ck2 = verify._norm(c["사건번호"])
                    yojis[ck2] = re.sub(r"<[^>]+>|\s+", " ", (self.store.get(ck2) or {}).get("판결요지") or "")[:1200]
                sents.append((oi, "선택지", o.get("선택지", ""), [verify._norm(c["사건번호"]) for c in o["근거"]]))
                sents.append((oi, "불리한 점", o.get("불리하게 쓰일 수 있는 점", ""), [verify._norm(c["사건번호"]) for c in o["근거"]]))
            jd = claude(CHECK, json.dumps({"질문": question, "처지": plan.get("처지", {}),
                                           "문장": [{"번호": i, "종류": s[1], "문장": s[2], "근거 판결요지": [yojis[k] for k in s[3]],
                                                    "근거 인용": [{"사건번호": c["사건번호"], "인용": c["인용"]} for c in kept[s[0]]["근거"]] if s[1] == "선택지" else [],
                                                    "작성자 표시": "근거가 사실관계에 맞지 않음" if kept[s[0]].get("근거가 질문 사실관계에 맞음") is False else ""} for i, s in enumerate(sents)]},
                                          ensure_ascii=False), 3000, "판정")
            log["문장 검사"] = jd
            for v in jd.get("판정", []):
                i = v.get("번호")
                if not isinstance(i, int) or i >= len(sents):
                    continue
                oi, kind_, s, keys = sents[i]
                if v.get("방향") == "반대":
                    q = v.get("반대 근거", "")
                    if q and any(verify._in_order(q, verify._norm(yojis[k])) for k in keys):
                        kept[oi].setdefault("경고", []).append(f"{kind_}: 근거 판결 결론과 반대 (판결요지: {q[:60]})")
                if kind_ == "선택지" and v.get("사실관계") == "다름":
                    kept[oi]["사실관계 다름"] = v.get("이유", "")
                if kind_ == "선택지":
                    for g in v.get("근거별") or []:
                        no = verify._norm(g.get("사건번호"))
                        for c in kept[oi]["근거"]:
                            if verify._norm(c["사건번호"]) == no:
                                c["뒷받침"] = g.get("뒷받침"); c["신분"] = g.get("신분"); c["판정 이유"] = g.get("이유", "")
                    if GENERAL_WORKER.search(question):
                        for c in kept[oi]["근거"]:
                            if SPECIAL_STATUS.search(c.get("인용", "")):
                                c["신분"] = "다름"; c["판정 이유"] = (c.get("판정 이유", "") + " 질문은 일반 근로자, 인용은 특수 신분 전제(코드 규칙)").strip()
                    # 모델이 신분 「다름」이라 해도 질문에 적힌 특수 신분 낱말이 그 판결에도 있으면 같은 신분으로 되돌린다
                    for c in kept[oi]["근거"]:
                        if c.get("신분") == "다름":
                            d = self.store.get(verify._norm(c["사건번호"])) or {}
                            txt = (d.get("판시사항") or "") + (d.get("판결요지") or "") + c.get("인용", "")
                            same = [w for w in ("공무원", "교직원", "군인") if w in question and w in txt]
                            if same and not GENERAL_WORKER.search(question):
                                c["신분"] = "맞음"; c["판정 이유"] = (c.get("판정 이유", "") + f" 질문과 판결 모두 {same[0]}(코드 규칙)").strip()
                    for c in kept[oi]["근거"]:
                        if c.get("신분") == "확인 필요" and SPECIAL_STATUS.search(c.get("인용", "")):
                            kept[oi].setdefault("더 물어볼 사실", []).append("상대방이 공무원, 교직원, 군인처럼 별도 연금 제도 대상인지")
                    left = [c for c in kept[oi]["근거"] if c.get("뒷받침") != "못함" and c.get("신분") != "다름"]
                    gone = [c for c in kept[oi]["근거"] if c not in left]
                    if gone:
                        kept[oi]["뺀 근거"] = [{"사건번호": c["사건번호"], "인용": c["인용"], "이유": "주장을 뒷받침하지 못함" if c.get("뒷받침") == "못함" else "질문자 신분과 다른 판결", "판정 이유": c.get("판정 이유", "")} for c in gone]
                        kept[oi]["근거"] = left
                    if not left:
                        drop_opt(oi, "남은 근거 없음")
                    elif kept[oi].get("사실관계 다름") is not None:
                        # 선택지 단위로 쟁점이 다르다고 봤어도 남은 인용이 모두 뒷받침 판정을 받았으면 내리지 않고 경고만 남긴다
                        if all(c.get("뒷받침") == "함" for c in left) and len(left) == len(kept[oi]["근거"]) and not gone:
                            kept[oi].setdefault("경고", []).append("근거 판결의 사실관계가 질문과 다를 수 있음: " + kept[oi]["사실관계 다름"])
                        else:
                            drop_opt(oi, "근거 판결 쟁점이 질문과 다름")
                if v.get("처지") == "어긋남":
                    if kind_ == "선택지":
                        drop_opt(oi, "질문자 처지와 어긋남")
                    else:
                        kept[oi].setdefault("경고", []).append(f"{kind_}: 질문자 처지와 어긋남")
        for oi in sorted([oi for oi, o in enumerate(kept) if o.get("내린 이유")], reverse=True):
            o = kept.pop(oi)
            log["내린 선택지"].append(o.get("선택지") + " (" + ", ".join(o["내린 이유"]) + ")")
            log.setdefault("내린 선택지 상세", []).append({"선택지": o.get("선택지"), "이유": o["내린 이유"], "근거": o.get("근거", []), "뺀 근거": o.get("뺀 근거", [])})
        log["답하지 못한 하위 질문"] = ans.get("답하지 못한 하위 질문", [])
        log["선택지"] = kept
        log["차단된 인용"] = sum(1 for o in ans.get("선택지", []) for c in o.get("근거", []) if c.get("검사", "").startswith("차단"))
        if (plan.get("처지") or {}).get("질문자 위치", "불명") == "불명":
            for o in kept:
                o.setdefault("더 물어볼 사실", []).insert(0, "재산분할을 청구하려는 쪽인지, 청구받는 쪽인지")
        cand_facts = [f for i in plan.get("쟁점", []) for f in i.get("확인할 사실", [])] + [f for o in kept for f in o.get("더 물어볼 사실", [])]
        if kept and cand_facts:
            ff = claude(FACTS, json.dumps({"질문": question, "처지": plan.get("처지", {}), "후보": cand_facts}, ensure_ascii=False), 700, "분해")
            log["확인할 사실"] = filter_facts(question, ff.get("확인할 사실") or [])
        if not kept and ans.get("선택지") and feedback is None:
            # 검사가 초안 선택지를 전부 내렸으면 내린 이유를 알려 주고 한 번 다시 쓴다
            again = self.run(question, k, min_score, feedback=log["내린 선택지"], mode=mode)
            again["1차 초안에서 내린 선택지"] = log["내린 선택지"]
            return again
        log["결과"] = "판단유보" if ans.get("판단유보") or not kept else "선택지"
        log["상태"] = "초안. 책임변호사 확인 전"
        return log


if __name__ == "__main__":
    import sys
    print(json.dumps(Agent().run(sys.argv[1]), ensure_ascii=False, indent=1))
