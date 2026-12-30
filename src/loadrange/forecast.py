"""A best guess from an area's own recent peaks, and a range from how wrong such guesses have been."""

import math

AHEAD = 10
LOW, HIGH = 0.1, 0.9  # an 80% range
MIN_YEARS = 3
MIN_ERRORS = 100  # past errors needed at one distance before its spread is used


def median(values):
    v = sorted(values)
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def quantile(values, q):
    v = sorted(values)
    at = q * (len(v) - 1)
    i = int(at)
    return v[i] + (at - i) * (v[min(i + 1, len(v) - 1)] - v[i])


def slope(points):
    """Growth per year of log peak: the median over all pairs of years, which one odd year cannot move much."""
    return median([(b - a) / (t - s) for i, (s, a) in enumerate(points) for t, b in points[i + 1 :]])


def recent(series, last, window):
    """[(year, log peak)] for the last `window` years up to `last`. Later years are never read."""
    return [(y, math.log(series[y])) for y in range(last - window + 1, last + 1) if y in series]


def guess(series, last, shared, setting):
    """Log peak for each of the next ten years, or None without enough recent history.

    The level is the average of the last few years, each moved forward at the growth rate.
    The growth rate leans towards `shared`, the typical growth of all areas."""
    if last not in series:
        return None
    points = recent(series, last, setting["trend_years"])
    if len(points) < MIN_YEARS:
        return None
    growth = setting["own"] * slope(points) + setting["shared"] * shared
    level = [v + growth * (last - y) for y, v in points if y > last - setting["level_years"]]
    return [sum(level) / len(level) + growth * h for h in range(1, AHEAD + 1)]


def shared_growth(table, last, window):
    got = [slope(p) for s in table.values() if last in s and len(p := recent(s, last, window)) >= MIN_YEARS]
    return median(got) if got else 0.0


def past_errors(table, last, setting, first):
    """{distance: [log error]} of the guesses this method would have made earlier, using only outcomes up to `last`."""
    out = {h: [] for h in range(1, AHEAD + 1)}
    for made in range(first, last):
        shared = shared_growth(table, made, setting["trend_years"])
        for series in table.values():
            g = guess(series, made, shared, setting)
            if g:
                for h in range(1, min(AHEAD, last - made) + 1):
                    if made + h in series:
                        out[h].append(math.log(series[made + h]) - g[h - 1])
    return out


def line(points):
    """Weighted straight line through (x, y, weight)."""
    w = sum(p[2] for p in points)
    mx, my = sum(p[0] * p[2] for p in points) / w, sum(p[1] * p[2] for p in points) / w
    sxx = sum(p[2] * (p[0] - mx) ** 2 for p in points)
    b = sum(p[2] * (p[0] - mx) * (p[1] - my) for p in points) / sxx if sxx else 0.0
    return my - b * mx, b


def spread(errors):
    """(low, high) log distance from the best guess for each year ahead. A straight line is fitted through
    the distances with enough past errors and carried on to the ones nobody has seen yet."""
    known = [h for h in errors if len(errors[h]) >= MIN_ERRORS]
    if not known:
        raise ValueError(f"needs at least {MIN_ERRORS} past errors to give a range")
    out = []
    for q in (LOW, HIGH):
        a, b = line([(h, quantile(errors[h], q), len(errors[h])) for h in known])
        b = min(b, 0.0) if q < 0.5 else max(b, 0.0)  # a range never narrows with distance
        out.append([a + b * h for h in range(1, AHEAD + 1)])
    return [(min(lo, 0.0), max(hi, 0.0)) for lo, hi in zip(*out, strict=True)]
