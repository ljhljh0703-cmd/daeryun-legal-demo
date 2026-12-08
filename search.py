# 저장된 대법원 가사 판례를 대상으로 하는 로컬 검색. 글자 두 개 단위 BM25
import math, re, collections, verify

FIELDS = ("사건명", "판시사항", "판결요지")


def grams(text):
    t = re.sub(r"[^가-힣0-9]", "", verify._norm(text))
    return [t[i:i + 2] for i in range(len(t) - 1)]


class Index:
    def __init__(self, store, k1=1.2, b=0.75):
        self.store = store
        self.docs = {no: collections.Counter(grams(" ".join(d.get(f, "") or "" for f in FIELDS))) for no, d in store.items()}
        self.len = {no: sum(c.values()) for no, c in self.docs.items()}
        self.avg = sum(self.len.values()) / len(self.len)
        df = collections.Counter()
        for c in self.docs.values():
            df.update(c.keys())
        n = len(self.docs)
        self.idf = {g: math.log(1 + (n - f + .5) / (f + .5)) for g, f in df.items()}
        self.k1, self.b = k1, b

    def search(self, query, k=5):
        q = collections.Counter(grams(query))
        out = []
        for no, c in self.docs.items():
            s = 0.0
            for g in q:
                tf = c.get(g, 0)
                if tf:
                    s += self.idf[g] * tf * (self.k1 + 1) / (tf + self.k1 * (1 - self.b + self.b * self.len[no] / self.avg))
            out.append((s, no))
        out.sort(reverse=True)
        return out[:k]
