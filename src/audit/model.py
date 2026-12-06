"""Tiny hashed char-ngram logistic regression for THREAT (tier 2), numpy only, deterministic."""
import re
import numpy as np

DIM = 1 << 14
GATE = re.compile(r"(police|arrest|jail|\bfir\b|court|legal|famil|relative|office|employer|neighbo|ghar|parivar|reputation|shame|bata denge|pata chal|warrant|seize|case|hear about|come there|building|visit|contacts|manager|saman|school|boys|message everyone|everyone|boss|home|house|work|neighbour|neighbor|reputation|izzat|bachch|samaj|society|rishte|naukri|defaulter|consequence|action|log aa|bhej denge|utha)", re.I)

def _hash(s):
    h = 2166136261
    for ch in s: h = ((h ^ ord(ch)) * 16777619) & 0xFFFFFFFF
    return h % DIM

def feats(text):
    t = " " + re.sub(r"[^a-z0-9 ]", "", text.lower()) + " "
    idx = [_hash("w:" + w) for w in t.split()]
    for n in (3, 4, 5):
        idx += [_hash(t[i:i + n]) for i in range(len(t) - n + 1)]
    return np.array(idx, dtype=np.int64)

class ThreatModel:
    def __init__(self): self.w = np.zeros(DIM); self.b = 0.0
    def _score(self, idx):
        z = self.w[idx].sum() / np.sqrt(len(idx) + 1) + self.b
        return 1 / (1 + np.exp(-z))
    def predict_proba(self, text): return float(self._score(feats(text)))
    def fit(self, texts, y, epochs=400, lr=2.0, l2=1e-4):
        F = [feats(t) for t in texts]; y = np.asarray(y, float)
        lens = np.array([len(f) for f in F]); cat = np.concatenate(F)
        rep = np.repeat(np.arange(len(F)), lens); norm = 1 / np.sqrt(lens + 1)
        starts = np.concatenate([[0], np.cumsum(lens)[:-1]])
        for _ in range(epochs):
            z = np.add.reduceat(self.w[cat], starts) * norm + self.b
            p = 1 / (1 + np.exp(-z)); err = (p - y) * norm
            g = np.zeros(DIM); np.add.at(g, cat, err[rep])
            self.w -= lr * (g / len(F) + l2 * self.w); self.b -= lr * float(((p - y)).mean())
        return self
