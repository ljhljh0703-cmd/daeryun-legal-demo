# 변호사 화면 로컬 서버: 화면 파일을 띄우고, 새 질문을 받아 에이전트를 돌린다. python3 ui/server.py 후 http://127.0.0.1:8765
import json, pathlib, sys, threading, time, uuid
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE))
import agent, verify, payload, pipeline_lg

AG = agent.Agent()
IDS = payload.raw_ids()
JOBS = {}
LOCK = threading.Lock()
LOG = HERE.parent / "data/live_runs.jsonl"


def work(jid, q, mode="검색"):
    try:
        with LOCK:  # 한 번에 한 질문씩: 토큰 집계가 섞이지 않게
            agent.RAW.clear()
            before = dict(agent.USAGE)
            t0 = time.time()
            r = pipeline_lg.start(AG, q, jid) if mode == "랭그래프" else AG.run(q, mode=mode)
            r["시간"] = round(time.time() - t0)
            r["토큰"] = {k: agent.USAGE[k] - before[k] for k in before}
        r["id"] = "L" + jid[:6]
        with LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
        case, cited = payload.case_view(r, "Sonnet")
        JOBS[jid] = {"상태": "완료", "사건": case, "판결": payload.docs_for(cited, AG.store, IDS), "승인 대기": bool(r.get("승인 대기"))}
    except Exception as e:
        JOBS[jid] = {"상태": "오류", "사유": repr(e)[:200]}


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(HERE), **k)

    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_POST(self):
        if self.path == "/api/approve":
            return self.approve()
        if self.path != "/api/run":
            return self._json({"사유": "없는 주소"}, 404)
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n) or b"{}")
        q = (body.get("질문") or "").strip()
        mode = body.get("방식") if body.get("방식") in ("에이전트", "랭그래프") else "검색"
        if not 5 <= len(q) <= 600:
            return self._json({"사유": "질문은 5자 이상 600자 이하"}, 400)
        for old in [k for k, v in JOBS.items() if v.get("상태") != "진행"][:-30]:
            JOBS.pop(old, None)
        jid = uuid.uuid4().hex
        JOBS[jid] = {"상태": "진행", "시작": time.time()}
        threading.Thread(target=work, args=(jid, q, mode), daemon=True).start()
        self._json({"작업": jid})

    def approve(self):
        # 변호사 확인에서 멈춘 그래프를 승인이나 반려로 이어 간다
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n) or b"{}")
        jid, d = body.get("작업", ""), body.get("결정")
        j = JOBS.get(jid)
        if not j or not j.get("승인 대기") or d not in ("승인", "반려"):
            return self._json({"사유": "승인을 기다리는 작업이 아님"}, 400)
        with LOCK:
            r = pipeline_lg.resume(AG, jid, d, (body.get("메모") or "")[:300])
        r["id"] = "L" + jid[:6]
        case, cited = payload.case_view(r, "Sonnet")
        JOBS[jid] = {"상태": "완료", "사건": case, "판결": payload.docs_for(cited, AG.store, IDS), "승인 대기": bool(r.get("승인 대기"))}
        self._json(JOBS[jid])

    def do_GET(self):
        if self.path.startswith("/api/job/"):
            j = JOBS.get(self.path.rsplit("/", 1)[-1])
            return self._json(j or {"상태": "없음"}, 200 if j else 404)
        if self.path == "/api/ping":
            return self._json({"판례": len(AG.store)})
        return super().do_GET()


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
