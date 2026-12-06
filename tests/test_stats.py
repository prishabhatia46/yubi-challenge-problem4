import pytest
from audit import stats

@pytest.mark.parametrize("k,n", [(0, 50), (3, 400), (10, 100), (99, 100), (1, 1), (0, 1)])
def test_interval_matches_scipy_beta_form(k, n):
    beta = pytest.importorskip("scipy.stats").beta
    lo, hi = stats.clopper_pearson(k, n)
    assert lo == pytest.approx(0 if k == 0 else beta.ppf(0.025, k, n - k + 1), abs=1e-7)
    assert hi == pytest.approx(1 if k == n else beta.ppf(0.975, k + 1, n - k), abs=1e-7)

def test_zero_found_follows_rule_of_three():
    assert stats.miss_rate_upper_bound(0, 100) == pytest.approx(3 / 100, rel=0.05)
    assert stats.sample_size_for_bound(0.01) == 299

def test_bounds_contain_the_estimate_and_tighten_with_n():
    lo, hi = stats.clopper_pearson(5, 100); assert lo <= 0.05 <= hi
    w = lambda n: (lambda r: r[1] - r[0])(stats.clopper_pearson(n // 20, n))
    assert w(2000) < w(200) < w(20)

def test_higher_confidence_gives_wider_interval():
    a, b = stats.clopper_pearson(3, 50, 0.90), stats.clopper_pearson(3, 50, 0.99)
    assert b[0] <= a[0] and b[1] >= a[1]

@pytest.mark.parametrize("k,n", [(-1, 10), (11, 10), (0, 0)])
def test_invalid_counts_rejected(k, n):
    with pytest.raises(ValueError): stats.clopper_pearson(k, n)

def test_cdf_edge_cases():
    assert stats.binom_cdf(-1, 10, 0.5) == 0.0 and stats.binom_cdf(10, 10, 0.5) == 1.0
    assert stats.binom_cdf(0, 3, 0.5) == pytest.approx(0.125)

def test_cli_prints_a_bound(capsys):
    stats.main(["--n", "400", "--found", "0"]); assert "upper bound 0.0075" in capsys.readouterr().out
