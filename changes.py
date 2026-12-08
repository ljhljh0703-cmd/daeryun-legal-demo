# 판례 변경 관계. 판결의 참조판례 칸에 (변경) 표시가 붙은 판례를 그 판결이 변경한 판례로 본다
import re, verify

CASE = re.compile(r"(?:선고|자)\s*(\d{2,4}\s*[가-힣]{1,2}\s*\d+(?:\s*,\s*\d+)*)")


def overruled_map(store):
    """변경된 사건번호 → [변경한 사건번호]"""
    out = {}
    for no, d in store.items():
        text = re.sub(r"<[^>]+>", " ", d.get("참조판례") or "")
        for chunk in re.split(r"(?=대법원\s*\d{4}\.)", text):
            m = CASE.search(chunk)
            if m and "(변경)" in chunk:
                out.setdefault(verify._norm(m.group(1)), []).append(no)
    return out


def find(store_keys, case):
    """사건번호 앞부분이 같은 저장 키(병합 사건 포함)를 찾는다."""
    c = verify._norm(case)
    return [k for k in store_keys if k == c or k.startswith(c + ",") or c.startswith(k + ",")]


def overruled_statements(store):
    """변경한 판결 → 본문의 「이와 달리 ... 변경한다」 문단(변경된 옛 법리 설명)."""
    out = {}
    for no, d in store.items():
        body = re.sub(r"<[^>]+>|\s+", " ", d.get("판례내용") or "")
        for m in re.finditer(r"이와 달리.{20,900}?(?:변경한다|변경하기로 한다)", body):
            out.setdefault(no, []).append(m.group(0))
    return out
