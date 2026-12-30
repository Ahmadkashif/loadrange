"""Add large new customers, each with a size, a start year and a chance, on top of the range."""

import math
from statistics import NormalDist

from .forecast import AHEAD, HIGH, LOW, guess

PHI = NormalDist().cdf
Z = NormalDist().inv_cdf(HIGH)
MOST = 12  # requests; every mix of built and not built is counted


def parse(text):
    """'300:2028:0.4' -> (300.0, 2028, 0.4): megawatts, first year, chance of being built."""
    try:
        mw, year, chance = text.split(":")
        got = float(mw), int(year), float(chance)
    except ValueError:
        raise ValueError(f"a request must look like 300:2028:0.4 (MW:year:chance), got {text!r}") from None
    if not (got[0] > 0 and math.isfinite(got[0]) and 0 <= got[2] <= 1):
        raise ValueError(f"{text!r}: the size must be above 0 and the chance between 0 and 1")
    return got


def mixes(requests):
    """{added MW: chance} over every mix of requests that are built or not, each decided on its own."""
    out = {0.0: 1.0}
    for mw, chance in requests:
        new = {}
        for total, p in out.items():
            new[total] = new.get(total, 0) + p * (1 - chance)
            new[total + mw] = new.get(total + mw, 0) + p * chance
        out = new
    return out


def below(x, best, lo, hi):
    """Chance that the peak without new customers is under x MW. The two sides of the range can differ."""
    if x <= 0:
        return 0.0
    d = math.log(x) - best
    return PHI(Z * d / max(hi if d > 0 else -lo, 1e-9))


def level(q, best, lo, hi, added):
    """The MW that the peak stays under with chance q."""
    a, b = 0.0, math.exp(best + 6 * hi + 0.01) + max(added)
    for _ in range(60):
        mid = (a + b) / 2
        if sum(p * below(mid - mw, best, lo, hi) for mw, p in added.items()) < q:
            a = mid
        else:
            b = mid
    return (a + b) / 2


def outlook(series, model, season, requests=()):
    """[{year, low, best, high}] in MW for the ten years after the last peak in `series`."""
    last = max(series)
    g = guess(series, last, model["shared_growth"][season], model["setting"])
    if g is None:
        raise ValueError(f"needs at least 3 yearly peaks in the {model['setting']['trend_years']} years up to {last}")
    if len(requests) > MOST:
        raise ValueError(f"at most {MOST} requests")
    for mw, year, _ in requests:
        if not last < year <= last + AHEAD:
            raise ValueError(f"the request of {mw:g} MW starts in {year}; use a year from {last + 1} to {last + AHEAD}")
    out = []
    for h in range(1, AHEAD + 1):
        year, best, (lo, hi) = last + h, g[h - 1], model["spread"][season][h - 1]
        there = [(mw, chance) for mw, start, chance in requests if start <= year]
        added = mixes(there)
        out.append({
            "year": year, "low": level(LOW, best, lo, hi, added),
            "best": math.exp(best) + sum(mw * chance for mw, chance in there), "high": level(HIGH, best, lo, hi, added),
        })  # fmt: skip
    return out
