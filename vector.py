# 판례 벡터 검색. multilingual-e5-small(ONNX, 8비트 양자화)을 이 컴퓨터에서 돌린다. 판례와 질문이 외부로 나가지 않는다
# 판시사항 항목과 판결요지 문단을 따로 넣고, 판결 점수는 가장 가까운 조각의 점수로 한다
import os, re, json, pathlib, hashlib
import numpy as np

MODEL_DIR = pathlib.Path(os.environ.get("E5_DIR", pathlib.Path.home() / ".cache/e5s")) / "onnx"
CACHE = pathlib.Path(__file__).resolve().parent / "data/vec_e5s.npz"
URL = "https://huggingface.co/intfloat/multilingual-e5-small/resolve/main/onnx/"


def download():
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    import urllib.request
    for f in ["model_q8.onnx", "tokenizer.json", "config.json", "special_tokens_map.json", "tokenizer_config.json"]:
        if not (MODEL_DIR / f).exists():
            urllib.request.urlretrieve(URL + ("model_qint8_avx512_vnni.onnx" if f == "model_q8.onnx" else f), MODEL_DIR / f)


class Encoder:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        download()
        so = ort.SessionOptions(); so.log_severity_level = 3; so.intra_op_num_threads = int(os.environ.get("VEC_THREADS", "1")); so.inter_op_num_threads = 1
        self.s = ort.InferenceSession(str(MODEL_DIR / "model_q8.onnx"), so, providers=["CPUExecutionProvider"])
        self.tok = Tokenizer.from_file(str(MODEL_DIR / "tokenizer.json"))
        self.tok.enable_truncation(512)
        self.tok.enable_padding()
        self.names = [i.name for i in self.s.get_inputs()]

    def __call__(self, texts, batch=16):
        out = []
        for i in range(0, len(texts), batch):
            enc = self.tok.encode_batch(texts[i:i + batch])
            ids = np.array([e.ids for e in enc], dtype=np.int64)
            mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
            feed = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self.names:
                feed["token_type_ids"] = np.zeros_like(ids)
            h = self.s.run(None, feed)[0]
            v = (h * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
            out.append(v / np.linalg.norm(v, axis=1, keepdims=True))
        return np.vstack(out)


def chunks(store):
    clean = lambda s: re.sub(r"<[^>]+>|\s+", " ", s or "").strip()
    keys, texts = [], []
    for no, d in store.items():
        parts = [p.strip() for p in re.split(r"\[\d+\]|(?:^|\s)[가-하]\.\s", clean(d.get("판시사항"))) if len(p.strip()) > 10]
        parts += [p.strip() for p in re.split(r"\[\d+\]", clean(d.get("판결요지"))) if len(p.strip()) > 20]
        if not clean(d.get("판결요지")):
            parts.append(clean(d.get("판례내용"))[:1500])
        for p in parts:
            keys.append(no); texts.append("passage: " + p[:1200])
    return keys, texts


class Index:
    def __init__(self, store):
        self.enc = Encoder()
        keys, texts = chunks(store)
        sig = hashlib.md5("\n".join(texts).encode()).hexdigest()
        if CACHE.exists():
            z = np.load(CACHE, allow_pickle=False)
            if str(z["sig"]) == sig:
                self.keys, self.vec = list(z["keys"]), z["vec"]
                return
        # 오래 걸리므로 조각별로 이어서 만든다(중간 저장)
        part = CACHE.with_suffix(".part.npz")
        done = list(np.load(part)["vec"]) if part.exists() and str(np.load(part)["sig"]) == sig else []
        import time
        t0 = time.time()
        while len(done) < len(texts):
            done += list(self.enc(texts[len(done):len(done) + 8], batch=8))
            np.savez(part, vec=np.array(done, dtype=np.float32), sig=np.array(sig))
            if len(done) < len(texts) and time.time() - t0 > float(os.environ.get("VEC_BUDGET", "1e9")):
                raise TimeoutError(f"벡터 색인 {len(done)}/{len(texts)}")
        self.keys, self.vec = keys, np.array(done, dtype=np.float32)
        np.savez(CACHE, keys=np.array(keys), vec=self.vec, sig=np.array(sig))

    def search(self, query, k=10):
        q = self.enc(["query: " + query])[0]
        sc = self.vec @ q
        best = {}
        for no, s in zip(self.keys, sc):
            if s > best.get(no, -1):
                best[no] = float(s)
        return sorted(((s, no) for no, s in best.items()), reverse=True)[:k]
