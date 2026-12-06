"""Exact binomial confidence bounds, pure Python (no scipy), for sampled human review.

Use: a reviewer reads `n` calls the auditor called clean and finds `k` real violations. What is the
largest residual miss rate still consistent with that, at confidence `conf`? CLI:
    python -m audit.stats --n 400 --found 0
"""
import argparse, math

def _log_pmf(i, n, p):
    if p <= 0: return 0.0 if i == 0 else -math.inf
    if p >= 1: return 0.0 if i == n else -math.inf
    return math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * math.log(p) + (n - i) * math.log1p(-p)

def binom_cdf(k, n, p):
    """P(X <= k) for X ~ Binomial(n, p)."""
    if k < 0: return 0.0
    if k >= n: return 1.0
    return min(1.0, sum(math.exp(_log_pmf(i, n, p)) for i in range(k + 1)))

def _bisect(f, lo=0.0, hi=1.0, iters=60):
    for _ in range(iters):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) else (lo, mid)
    return (lo + hi) / 2

def clopper_pearson(k, n, conf=0.95):
    """Two-sided exact interval for a binomial proportion (k events in n trials)."""
    if not (isinstance(n, int) and n > 0 and isinstance(k, int) and 0 <= k <= n): raise ValueError("need 0 <= k <= n, n > 0")
    if not 0 < conf < 1: raise ValueError("conf must be in (0, 1)")
    a = (1 - conf) / 2
    lo = 0.0 if k == 0 else _bisect(lambda p: 1 - binom_cdf(k - 1, n, p) < a)      # P(X >= k | p) rises with p
    hi = 1.0 if k == n else _bisect(lambda p: binom_cdf(k, n, p) > a)               # P(X <= k | p) falls with p
    return lo, hi

def miss_rate_upper_bound(k, n, conf=0.95):
    """One-sided upper bound on the residual miss rate: P(X <= k | n, p) = 1 - conf."""
    if not (isinstance(n, int) and n > 0 and isinstance(k, int) and 0 <= k <= n): raise ValueError("need 0 <= k <= n, n > 0")
    return 1.0 if k == n else _bisect(lambda p: binom_cdf(k, n, p) > 1 - conf)

def sample_size_for_bound(max_miss, conf=0.95):
    """Smallest n such that finding ZERO violations in n clean-labelled calls proves miss rate <= max_miss."""
    if not 0 < max_miss < 1: raise ValueError("max_miss must be in (0, 1)")
    return math.ceil(math.log(1 - conf) / math.log1p(-max_miss))

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--n", type=int, required=True, help="calls reviewed (all labelled clean by the auditor)")
    ap.add_argument("--found", type=int, default=0, help="violations the reviewer found among them")
    ap.add_argument("--conf", type=float, default=0.95)
    a = ap.parse_args(argv)
    lo, hi = clopper_pearson(a.found, a.n, a.conf); ub = miss_rate_upper_bound(a.found, a.n, a.conf)
    print(f"{a.found}/{a.n} found: residual miss rate {a.found / a.n:.4f}, {a.conf:.0%} interval [{lo:.4f}, {hi:.4f}], "
          f"one-sided upper bound {ub:.4f}")
    for t in (0.05, 0.01, 0.001): print(f"  to show miss rate <= {t:g} with 0 found: review {sample_size_for_bound(t, a.conf):,} calls")

if __name__ == "__main__": main()
