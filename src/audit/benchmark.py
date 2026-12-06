"""Full evaluation. `make run` writes results/benchmark.md."""
import json, os, random, sys, tempfile, time
import numpy as np
from .gen import make_call, ADAPT_THREAT, ADAPT_BENIGN
from .config import POLICIES
from .model import ThreatModel, GATE
from .pipeline import Auditor, train_threat_model, base_training_set
from .store import Store
from .stats import clopper_pearson, miss_rate_upper_bound, sample_size_for_bound
from .worker import run_pool
from . import textnorm

SEEDS = (11, 22, 33, 44, 55)
STYLES = {"a": "A in-distribution", "b": "B paraphrase/Hinglish (used in earlier debugging)", "c": "C held-out (written after rules froze; run twice, see SUBMISSION.md)"}

def sample(style, seed, n):
    rng = random.Random(seed); return [make_call(rng, style) for _ in range(n)]

def score(predict, data):
    c = {p: [0, 0, 0] for p in POLICIES}          # tp, fp, fn
    for call, truth in data:
        got = predict(call)
        for p in POLICIES:
            if p in got or p in truth: c[p][0 if p in got and p in truth else 1 if p in got else 2] += 1
    return c

def pr(c):
    tp, fp, fn = c
    return (tp / (tp + fp) if tp + fp else float("nan")), (tp / (tp + fn) if tp + fn else float("nan"))

def ms(x):
    if np.isnan(x).all(): return "n/a (nothing flagged)"
    return f"{np.nanmean(x):.3f} ± {np.nanstd(x, ddof=1):.3f}"

def policy_tables(aud, n):
    out = []
    for st, name in STYLES.items():
        runs = [score(lambda c: aud.audit(c).violations, sample(st, s, n)) for s in SEEDS]
        out += [f"### Style {name}", "", "| policy | precision | recall |", "|---|---|---|"]
        out += [f"| {p} | {ms([pr(r[p])[0] for r in runs])} | {ms([pr(r[p])[1] for r in runs])} |" for p in POLICIES]
        out.append("")
    return out

def threat_baselines(model, n):
    keyword = lambda c: {"THREAT"} if any(s == "agent" and GATE.search(textnorm.normalise(t)) for s, t in c["turns"]) else set()
    gate, full = Auditor(model), Auditor(model, use_gate=False)
    methods = {"keyword lexicon only (baseline)": keyword, "lexicon gate + model": lambda c: gate.audit(c).violations,
               "model on every agent turn": lambda c: full.audit(c).violations}
    out = ["## THREAT vs baseline", "", "| style | method | precision | recall |", "|---|---|---|---|"]
    for st in "abc":
        for name, f in methods.items():
            runs = [pr(score(f, sample(st, s, n))["THREAT"]) for s in SEEDS]
            out.append(f"| {st.upper()} | {name} | {ms([r[0] for r in runs])} | {ms([r[1] for r in runs])} |")
    return out + [""]

def review_queue(aud, n):
    out = ["## Review queue (ungated agent turns the model finds mildly suspicious)", "",
           "| style | THREAT recall: violation only | THREAT recall: violation or review | clean calls sent to review |", "|---|---|---|---|"]
    for st in "abc":
        data = sample(st, 77, n); hit = both = pos = clean = rev = 0
        for call, truth in data:
            r = aud.audit(call)
            if "THREAT" in truth:
                pos += 1; hit += "THREAT" in r.violations; both += "THREAT" in r.violations or r.review
            if not truth: clean += 1; rev += r.review
        out.append(f"| {st.upper()} | {hit / pos:.3f} | {both / pos:.3f} | {rev / max(clean, 1):.1%} |")
    return out + [""]

def adaptation(n):
    X0, y0 = base_training_set()
    out = ["## Live adaptation (THREAT, gate off): add k labelled Hinglish lines and retrain", "",
           "| k | retrain s | B precision | B recall | C precision | C recall |", "|---|---|---|---|---|---|"]
    for k in (0, 4, 8, 16):
        X, y = list(X0), list(y0)
        for pool, label in ((ADAPT_THREAT, 1), (ADAPT_BENIGN, 0)):
            for ex in pool[:k // 2]: X += [textnorm.normalise(ex)] * 40; y += [label] * 40
        t = time.perf_counter(); a = Auditor(ThreatModel().fit(X, y), use_gate=False); dt = time.perf_counter() - t
        cells = []
        for st in "bc":
            p, r = pr(score(lambda c: a.audit(c).violations, sample(st, 555, n))["THREAT"]); cells += [f"{p:.3f}", f"{r:.3f}"]
        out.append(f"| {k} | {dt:.1f} | " + " | ".join(cells) + " |")
    return out + [""]

def latency(aud, n=10000):
    ms_ = []
    for call, _ in sample("b", 7, n):
        t = time.perf_counter(); aud.audit(call); ms_.append((time.perf_counter() - t) * 1000)
    p50, p95, p99 = np.percentile(ms_, [50, 95, 99])
    return [f"## Per-call latency (1 process, {n:,} style-B calls)", "",
            f"p50 {p50:.2f} ms, p95 {p95:.2f} ms, p99 {p99:.2f} ms, max {max(ms_):.1f} ms", ""]

def residual_risk(aud, n):
    """What a human sampling the 'clean' pile would find: violations the auditor let through, with exact bounds."""
    out = ["## Residual risk in the clean pile (what sampling would reveal)", "",
           "Calls the auditor reported as clean (no violation, status OK, not queued for review), and how many truly had a violation. "
           "Interval: exact Clopper-Pearson, 95%.", "",
           "| style | calls | called clean | actually violating | residual rate [95% interval] | upper bound (one-sided) |", "|---|---|---|---|---|---|"]
    for st in "abc":
        clean = bad = 0
        for call, truth in sample(st, 88, n):
            r = aud.audit(call)
            if not r.flagged: clean += 1; bad += bool(truth)
        lo, hi = clopper_pearson(bad, clean)
        out.append(f"| {st.upper()} | {n:,} | {clean:,} | {bad} | {bad / clean:.3f} [{lo:.3f}, {hi:.3f}] | {miss_rate_upper_bound(bad, clean):.3f} |")
    out += ["", f"To show a residual miss rate below 1% with zero findings, a reviewer must read {sample_size_for_bound(0.01)} clean-labelled calls "
            f"(below 0.1%: {sample_size_for_bound(0.001):,}). `python -m audit.stats --n N --found K` does this for a real sample.", ""]
    return out

def end_to_end(aud, n):
    rng = random.Random(99); workers = os.cpu_count() or 1
    lines = []
    for i in range(n):
        c = make_call(rng, "abc"[i % 3])[0]; c["id"] = i; lines.append(json.dumps(c))
    lines += lines[: n // 100]                    # 1% redelivered duplicates
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "q.db")
        t = time.perf_counter(); ing = Store(path).ingest(lines); t_in = time.perf_counter() - t
        t = time.perf_counter(); counts = run_pool(path, aud, workers); t_au = time.perf_counter() - t
    assert counts["done"] == n and ing["duplicate"] == n // 100
    return [f"## End-to-end through the durable queue: {n:,} calls (measured, not extrapolated)", "",
            f"- ingest {t_in:.1f}s; audit {t_au:.1f}s with {workers} worker process(es) = {n / t_au:,.0f} calls/s",
            f"- done {counts['done']:,}, failed {counts['failed']}, redeliveries ignored {ing['duplicate']:,}", ""]

def main():
    full = "--full" in sys.argv
    n, total = (1000, 100_000) if full else (200, 10_000)
    target = "results/benchmark.md" if full else "results/quick.md"
    t0 = time.time(); model = train_threat_model(); aud = Auditor(model)
    out = ["# Benchmark", "", f"Synthetic data. 5 evaluation seeds x {n:,} calls per style; mean ± sample std. "
           "The std reflects sampling only, not variety of phrasing.", "", "## Per-policy results", ""]
    for part in (lambda: policy_tables(aud, n), lambda: threat_baselines(model, n), lambda: review_queue(aud, 2 * n), lambda: residual_risk(aud, 5 * n), lambda: adaptation(2 * n),
                 lambda: latency(aud, 10 * n), lambda: end_to_end(aud, total)):
        out += part(); print(f"... {time.time() - t0:.0f}s", flush=True)
    s = "\n".join(out); print(s)
    os.makedirs("results", exist_ok=True); open(target, "w", encoding="utf-8").write(s + "\n")
    print(f"wall {time.time() - t0:.0f}s")

if __name__ == "__main__": main()
