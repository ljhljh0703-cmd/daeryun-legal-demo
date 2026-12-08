# 기한 계산기 경계 날짜 시험
import sys, pathlib, datetime as dt
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from deadline import deadline
D = dt.date
H = {D(2026, 3, 1), D(2026, 3, 2)}   # 삼일절과 대체공휴일
cases = [
    ("평일 만료", deadline(D(2024, 3, 11)), D(2026, 3, 11)),
    ("기산일 2월 29일, 만료 연도에 없음 → 말일 2월 28일(토) → 다음 평일", deadline(D(2024, 2, 28), holidays=H), D(2026, 3, 3)),
    ("기산일 3월 1일 → 전일 2월 28일(토) → 다음 평일", deadline(D(2024, 2, 29), holidays=H), D(2026, 3, 3)),
    ("제161조 미적용 시 달력상 만료일", deadline(D(2024, 2, 29), apply_161=False), D(2026, 2, 28)),
    ("일요일 만료", deadline(D(2024, 3, 7)), D(2026, 3, 9)),
]
fail = 0
for name, r, want in cases:
    ok = r["만료일"] == want
    fail += not ok
    print("통과" if ok else "실패", name, r["만료일"], r["근거"])
print("실패", fail); sys.exit(1 if fail else 0)
