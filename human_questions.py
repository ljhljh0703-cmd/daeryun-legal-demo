# 사람이 쓴 시험 질문: 법제처 찾기쉬운 생활법령 「솔로몬의 재판」 사례. 질문은 제목과 사건 내용, 정답은 해설이 인용한 대법원 판결 중 저장된 것
import re, html, json, glob, urllib.request, verify, changes

def page(seq):
    u = f"https://www.easylaw.go.kr/CSP/csp3/solomon/getSolomonDetail.do?slmnTrialSeq={seq}"
    t = urllib.request.urlopen(u, timeout=30).read().decode("utf-8", "ignore")
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
    x = html.unescape(re.sub(r"<[^>]+>", "\n", t)); x = re.sub(r"\n\s*\n+", "\n", x)
    return u, x

st = verify.load_store()
seqs = sorted({int(s) for f in glob.glob("/tmp/sl_*.html") for s in re.findall(r"slmnTrialSeq=(\d+)", open(f, encoding="utf-8", errors="ignore").read())})
rows, skipped = [], []
for seq in seqs:
    u, x = page(seq)
    m = re.search(r"평결완료\n(.+?)\n사건 내용 보기\n(.+?)\n재판 선택지", x, re.S)
    e = re.search(r"입니다\.\n(.+?)\n평결일", x, re.S)
    d = re.search(r"평결일\n([\d.]+)", x)
    if not (m and e):
        skipped.append((seq, "구조")); continue
    expl = e.group(1)
    cited = []
    for c in re.findall(r"대법원\s*\d{4}\.\s*\d{1,2}\.\s*\d{1,2}\.\s*(?:선고|자)\s*(\d{2,4}\s*[가-힣]{1,2}\s*\d+(?:\s*,\s*\d+)*)", expl):
        for k in changes.find(st.keys(), re.sub(r"\s", "", c)):
            if k not in cited:
                cited.append(k)
    if not cited:
        skipped.append((seq, "저장 판례 인용 없음")); continue
    rows.append({"id": f"H{len(rows)+1:02d}", "split": "사람", "질문": m.group(1).strip() + "\n" + m.group(2).strip(),
                 "대상": cited[-1], "정답": cited, "출처": u, "평결일": d.group(1) if d else ""})
json.dump(rows, open("questions_human.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for r in rows: print(r["id"], r["평결일"], r["정답"], r["질문"][:60].replace("\n", " / "))
print("뺀 것", skipped)
