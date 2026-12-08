# 재산분할 청구 기한 계산기. 민법 제839조의2 제3항, 제157조, 제159조, 제160조, 제161조 원문 기준
import calendar, datetime as dt

SOURCES = {
    "839의2③": "재산분할청구권은 이혼한 날부터 2년을 경과한 때에는 소멸한다.",
    "157": "기간의 초일은 산입하지 아니한다.",
    "160②": "최후의 연에서 그 기산일에 해당한 날의 전일로 기간이 만료한다.",
    "160③": "최종의 월에 해당일이 없는 때에는 그 월의 말일로 기간이 만료한다.",
    "161": "기간의 말일이 토요일 또는 공휴일에 해당한 때에는 기간은 그 익일로 만료한다.",
    "836①": "협의상 이혼은 가정법원의 확인을 받아 신고함으로써 그 효력이 생긴다.",
}


def deadline(divorce_date: dt.date, holidays=frozenset(), apply_161=True):
    start = divorce_date + dt.timedelta(days=1)            # 제157조 초일 불산입
    y = start.year + 2
    last_day = calendar.monthrange(y, start.month)[1]
    if start.day > last_day:                                 # 제160조 제3항
        end = dt.date(y, start.month, last_day)
        rule = ["157", "160③"]
    else:
        end = dt.date(y, start.month, start.day) - dt.timedelta(days=1)   # 제160조 제2항
        rule = ["157", "160②"]
    nominal = end
    if apply_161:
        while end.weekday() in (5, 6) or end in holidays:    # 제161조 토요일, 공휴일(일요일 포함)
            end += dt.timedelta(days=1)
        if end != nominal:
            rule.append("161")
    return {"기산일": start, "만료일": end, "달력상 만료일": nominal, "근거": ["839의2③"] + rule}
