"""Error bars for pass rates. Standard library only.

wilson(k, n):   95% Wilson score interval for k passes out of n scored rows. Unlike the plain k/n +/- 2 SE interval
                it stays inside 0..1 and behaves at 0/n and n/n, which is where small agent evals usually sit.
pass_hat_k(c, n, k): unbiased estimate of pass^k (the chance that k independent runs ALL pass) from c passes in n runs:
                C(c, k) / C(n, k). pass^1 is the plain pass rate; pass^3 is what the trust ladder asks for.
"""
from __future__ import annotations

from math import comb, sqrt

Z95 = 1.959963984540054


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    if n <= 0:
        return 0.0, 1.0
    if not 0 <= k <= n:
        raise ValueError(f"k={k} must be between 0 and n={n}")
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    lo = 0.0 if k == 0 else max(0.0, centre - half)
    hi = 1.0 if k == n else min(1.0, centre + half)
    return lo, hi


def pass_hat_k(c: int, n: int, k: int) -> float:
    if k <= 0 or n <= 0 or k > n:
        raise ValueError(f"need 0 < k <= n (k={k}, n={n})")
    if not 0 <= c <= n:
        raise ValueError(f"c={c} must be between 0 and n={n}")
    return comb(c, k) / comb(n, k)


def fmt_rate(k: int, n: int) -> str:
    """'7/9 = 78% (95% CI 45-94%)'; '0/0' when nothing was scored."""
    if n <= 0:
        return "0/0"
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {round(100 * k / n)}% (95% CI {round(100 * lo)}-{round(100 * hi)}%)"


def fmt_ci(k: int, n: int) -> str:
    """Short form for table cells: '45-94%'."""
    if n <= 0:
        return "-"
    lo, hi = wilson(k, n)
    return f"{round(100 * lo)}-{round(100 * hi)}%"
