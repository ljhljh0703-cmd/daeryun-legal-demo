# 판례 대조 검토 도구

이혼, 재산분할 상담 내용을 넣으면 쟁점을 나누고 대법원 가사 판례에서 근거를 찾아, 주장할 방향과 상대 쪽 반론, 의뢰인에게 확인할 사실을 초안으로 냅니다. 인용은 판례 원문과 코드로 대조해 맞는 것만 남깁니다. 변호사가 검토하는 초안 도구이며 법률 자문이 아닙니다.

## 화면 보기

`ui/index.html`을 브라우저로 열면 실행 기록 10건을 볼 수 있습니다. 설치나 키가 필요 없습니다.

## 두 방식

- 검색: 글자 검색(BM25)과 벡터 검색(multilingual-e5-small, 로컬 실행)의 순위를 섞고 Claude Sonnet이 쟁점별로 재정렬
- 에이전트: Claude가 판례 검색, 판결 읽기, 참조판례 보기, 조문 보기 도구를 골라 쟁점별 근거를 고름(최대 8걸음, agentic.py)
- 에이전트(LangGraph): 같은 도구와 지시문, 걸음 상한을 LangGraph 그래프(모델, 도구, 다시 요청, 마무리 노드)로 짠 판(agentic_lg.py, `MODE=랭그래프`). 직접 구현 판과의 비교는 EVAL.md 24~25회차
- 공통 관문: 개인정보 가리기(mask.py), 인용 원문 대조(verify.py), 변경 판례 차단(changes.py), 신분 검사

## 직접 돌리기

1. 법제처 공동활용 아이디를 `.law_oc`에, Anthropic API 키를 `.anthropic_key`에 넣습니다(둘 다 깃에서 제외).
2. `pip install -r requirements.txt`
3. `python3 collect.py`로 판례 원문을 받습니다. 원문은 저장소에 넣지 않았습니다.
4. `python3 ui/server.py` 후 http://127.0.0.1:8765 에서 질문을 넣고 방식을 고릅니다.

벡터 모델은 처음 실행할 때 `~/.cache/e5s`에 받습니다(약 120MB).

## 평가

- 질문: 기존 22개(questions.json), 블라인드 20개, 새 블라인드 20개, 사람이 쓴 질문 11개(법제처 찾기쉬운 생활법령 「솔로몬의 재판」)
- 실행: `MODE=검색|에이전트|랭그래프|글자 python3 par_eval.py 초 _회차이름`, 채점 `PYTHONPATH=. python3 data/score2.py`
- 적대 시험: `python3 redteam.py`
- 기록: EVAL.md(회차별), PROBLEM-SOLUTION.md(문제와 해결), data/의 20~23회차 실행 결과, data/lg_compare_2026-12-09.tsv(LangGraph 비교 문항별 요약)

## 시험

`python3 -m pytest tests`
