# 대륜 지원용 법률 시연

명세서: wiki/projects/career-strategy-returns/2026-12-08-daeryun/LEGAL-DEMO-SPEC.md

- lawapi.py: 법제처 판례, 법령 API 직접 호출. 원문은 data/raw, 요청 기록은 data/requests.jsonl (인증값 제외)
- verify.py: 인용 사건번호, 선고일, 인용 문장 원문 대조
- tests/test_verify.py: 검사기 시험

실행: `LAW_OC=<법제처 공동활용 아이디> python3 -c "import lawapi; print(lawapi.search_prec('재산분할', display=5))"`

## 변호사 화면

- 시연 데이터로 보기: `ui/index.html`을 브라우저로 연다(실행 기록 10건)
- 새 질문으로 돌리기: `pip install -r requirements.txt` 뒤 `python3 ui/server.py` 실행, http://127.0.0.1:8765 . 왼쪽 위 입력칸에 질문을 넣고 검색 또는 에이전트를 고른다. 결과는 목록 맨 위에 붙고 data/live_runs.jsonl에 쌓인다
- 두 방식
  - 검색: 글자 검색(BM25)과 벡터 검색(multilingual-e5-small, 이 컴퓨터에서 돌림)의 순위를 섞고 모델이 재정렬
  - 에이전트: 모델이 판례 검색, 판결 읽기, 참조판례 보기, 조문 보기 도구를 골라 쓰며 쟁점마다 근거를 찾는다(최대 8걸음)
  - 에이전트(LangGraph): 같은 도구와 지시문을 LangGraph 그래프로 짠 판(agentic_lg.py, `MODE=랭그래프`). 비교는 EVAL.md 24~27회차
  - 전체 흐름 그래프(pipeline_lg.py): 개인정보 가리기, 쟁점 분해, 범위 나누기(재산분할과 이혼 / 가사 기타 / 범위 밖), 조사와 초안, 변호사 승인 대기. 화면에서 LangGraph를 고르면 초안 뒤에 승인, 반려 버튼이 나온다. 반려 사유를 적으면 같은 작업에서 다시 조사한다(EVAL.md 27회차)
  - 로컬 모델 범위 나누기 시험(local_route.py): EXAONE 3.5 GGUF로 첫 갈림길만 이 컴퓨터 안에서. EVAL.md 27회차
  - 두 방식 모두 같은 초안 단계와 코드 관문(개인정보 가리기, 인용 원문 대조, 변경 판례 차단, 신분 검사)을 지난다
- 벡터 모델은 처음 실행할 때 ~/.cache/e5s 에 받는다(약 120MB). 판례 벡터는 data/vec_e5s.npz
- 평가: `MODE=검색|에이전트|글자 python3 par_eval.py 초 _회차이름`, 채점은 data/score2.py
- 시연 데이터 다시 만들기: `python3 ui/export_demo.py`
