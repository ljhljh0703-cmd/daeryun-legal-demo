# 법제처 공동활용 API(판례, 법령)를 직접 호출하고 원문을 로컬에 저장하는 모듈
import json, os, time, hashlib, pathlib, urllib.parse, urllib.request

BASE = "https://www.law.go.kr/DRF"
ROOT = pathlib.Path(__file__).parent
RAW = ROOT / "data" / "raw"
LOG = ROOT / "data" / "requests.jsonl"


def _oc():
    oc = os.environ.get("LAW_OC")
    keyfile = ROOT / ".law_oc"
    if not oc and keyfile.exists():
        oc = keyfile.read_text(encoding="utf-8").strip()
    if not oc:
        raise SystemExit("LAW_OC 환경변수가 없음. 법제처 공동활용 신청 아이디를 넣어야 함")
    return oc


def _get(endpoint, params):
    q = dict(params, OC=_oc(), type="JSON")
    url = f"{BASE}/{endpoint}?{urllib.parse.urlencode(q)}"
    # 법제처 서버는 정상 요청에도 404, 빈 응답, 시간 초과를 간헐적으로 돌려준다. 네 번까지 다시 묻는다
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                body = r.read().decode("utf-8")
            if body.strip() not in ("", "{}"):
                break
            if attempt == 3:
                break
        except (TimeoutError, OSError):
            if attempt == 3:
                raise
        time.sleep(3 * (attempt + 1))
    safe = {k: v for k, v in q.items() if k != "OC"}
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "ep": endpoint, "params": safe,
                            "sha1": hashlib.sha1(body.encode()).hexdigest()}, ensure_ascii=False) + "\n")
    data = json.loads(body)
    _scrub(data)
    return data


def _scrub(obj):
    """응답 안의 상세 링크에 박힌 인증값을 지운다."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and "OC=" in v:
                obj[k] = _strip_oc(v)
            else:
                _scrub(v)
    elif isinstance(obj, list):
        for v in obj:
            _scrub(v)


def _strip_oc(s):
    import re
    return re.sub(r"OC=[^&]*&?", "", s)


def search_prec(query, display=20, page=1, search=None, curt=None, jo=None):
    p = {"target": "prec", "query": query, "display": display, "page": page}
    if search: p["search"] = search
    if curt: p["curt"] = curt
    if jo: p["JO"] = jo
    key = hashlib.sha1(json.dumps(p, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]
    cache = ROOT / "data" / "search_cache" / f"{key}.json"
    if cache.exists():
        data = json.loads(cache.read_text(encoding="utf-8"))
    else:
        data = _get("lawSearch.do", p)
        if not data.get("PrecSearch"):
            return []
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    items = data.get("PrecSearch", {}).get("prec", [])
    return [items] if isinstance(items, dict) else items


def get_prec(prec_id):
    path = RAW / f"prec_{prec_id}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    data = _get("lawService.do", {"target": "prec", "ID": prec_id})
    RAW.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return data


def get_law(name):
    path = RAW / f"law_{name}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    data = _get("lawService.do", {"target": "law", "LM": name})
    RAW.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return data
