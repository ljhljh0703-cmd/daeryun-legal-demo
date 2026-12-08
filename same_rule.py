# 대상 판결과 같은 법리 판결: 참조판례로 서로 이어져 있거나 판시사항 한 항목이 글자 그대로 같은 판결
import re, verify

def _items(d):
    t = re.sub(r"<[^>]+>|\s+", "", d.get("판시사항") or "")
    return {x for x in re.split(r"\[\d+\]|/|[가-하]\.", t) if len(x) > 15}

def same(store, target, cited):
    a, b = store.get(verify._norm(target)), store.get(verify._norm(cited))
    if not a or not b:
        return False
    fa, fb = re.split(r"[,(]", target)[0], re.split(r"[,(]", cited)[0]
    if fa in (b.get("참조판례") or "") or fb in (a.get("참조판례") or ""):
        return True
    return bool(_items(a) & _items(b))
