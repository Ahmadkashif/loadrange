"""Pick the settings on early years, test on later ones, then store what the forecaster needs."""

import json
import math
import random
from pathlib import Path
from statistics import NormalDist

from . import forecast as fc

DATA = Path(__file__).parent / "data"
FIRST = 2008  # the first year with three years of history behind it
TUNE_MADE, TUNE_LAST = range(2008, 2013), 2014
TEST_MADE, LAST = range(2014, 2025), 2025
SETTINGS = [
    {"level_years": level, "trend_years": trend, "own": own, "shared": shared}
    for level in (1, 3, 5) for trend in (5, 8) for own in (0, 0.25, 0.5) for shared in (0, 0.5)
]  # fmt: skip
Z = NormalDist().inv_cdf(fc.HIGH)
SAME_AREA = 1.5  # a filed forecast further than this from the last peak covers another area or was mistyped


def tables(frame):
    """{season: {area: {year: peak}}}"""
    out = {"summer": {}, "winter": {}}
    for area, year, season, peak in frame.select("area", "year", "season", "peak").iter_rows():
        out[season].setdefault(area, {})[year] = peak
    return out


def misses(table, setting, made, last):
    """Average miss over the distances ahead, each distance counting the same."""
    by = {}
    for m in made:
        shared = fc.shared_growth(table, m, setting["trend_years"])
        for series in table.values():
            g = fc.guess(series, m, shared, setting)
            for h in range(1, fc.AHEAD + 1):
                if g and m + h <= last and m + h in series:
                    by.setdefault(h, []).append(abs(math.log(series[m + h]) - g[h - 1]))
    return sum(sum(v) / len(v) for v in by.values()) / len(by)


def tune(data):
    scores = [sum(misses(t, s, TUNE_MADE, TUNE_LAST) for t in data.values()) / 2 for s in SETTINGS]
    best = min(range(len(SETTINGS)), key=scores.__getitem__)  # the first of any tie, which is the simplest
    return SETTINGS[best], scores


def simple_range(series, made, ahead):
    """The usual shortcut: the area's own year-to-year swings, widened with the square root of the distance."""
    p = [math.log(series[y]) for y in range(made - 7, made + 1) if y in series]
    steps = [b - a for a, b in zip(p, p[1:], strict=False)]
    return Z * math.sqrt(sum(s * s for s in steps) / len(steps) * ahead)


def cost(error, low, high):
    """Interval score: the width of the range plus ten times any miss outside it. Lower is better."""
    return high - low + (2 / 0.2) * (max(low - error, 0) + max(error - high, 0))


def test_rows(table, filed, setting, made=TEST_MADE, last=LAST):
    """One row per area, year made and year ahead that has an outcome and a filed forecast."""
    rows = []
    for m in made:
        shared = fc.shared_growth(table, m, setting["trend_years"])
        ranges = fc.spread(fc.past_errors(table, m, setting, FIRST))
        for area, series in table.items():
            g = fc.guess(series, m, shared, setting)
            own = filed.get((area, m), {})
            if not g or m + 1 not in own or not 1 / SAME_AREA < own[m + 1] / series[m] < SAME_AREA:
                continue
            for h in range(1, fc.AHEAD + 1):
                if m + h <= last and m + h in series and m + h in own:
                    real, (lo, hi) = math.log(series[m + h]), ranges[h - 1]
                    rows.append({"area": area, "made": m, "ahead": h, "error": real - g[h - 1],
                                 "filed_error": real - math.log(own[m + h]), "low": lo, "high": hi,
                                 "simple": simple_range(series, m, h)})  # fmt: skip
    return rows


def interval(rows, value, rounds=500, seed=40):
    """95% interval of an average. Whole areas are resampled."""
    by = {}
    for r in rows:
        by.setdefault(r["area"], []).append(value(r))
    sums = [(sum(v), len(v)) for _, v in sorted(by.items())]
    rng, got = random.Random(seed), []
    for _ in range(rounds):
        pick = rng.choices(sums, k=len(sums))
        got.append(sum(s for s, _ in pick) / sum(n for _, n in pick))
    got.sort()
    return [got[int(0.025 * rounds)], got[int(0.975 * rounds)]]


def score(rows):
    n = len(rows)
    mean = lambda f: sum(f(r) for r in rows) / n  # noqa: E731
    return {
        "forecasts": n, "areas": len({r["area"] for r in rows}),
        "miss": mean(lambda r: abs(r["error"])), "filed_miss": mean(lambda r: abs(r["filed_error"])),
        "bias": mean(lambda r: r["error"]), "filed_bias": mean(lambda r: r["filed_error"]),
        "inside": mean(lambda r: r["low"] <= r["error"] <= r["high"]),
        "below": mean(lambda r: r["error"] < r["low"]), "above": mean(lambda r: r["error"] > r["high"]),
        "cost": mean(lambda r: cost(r["error"], r["low"], r["high"])),
        "simple_cost": mean(lambda r: cost(r["error"], -r["simple"], r["simple"])),
        "simple_inside": mean(lambda r: abs(r["error"]) <= r["simple"]),
        "filed_too_high": mean(lambda r: r["filed_error"] < 0),
    }  # fmt: skip


def run(peaks_frame, filed_frame, out=DATA):
    data = tables(peaks_frame)
    filed = {"summer": {}, "winter": {}}
    for area, made, year, season, mw in filed_frame.select("area", "made", "year", "season", "mw").iter_rows():
        filed[season].setdefault((area, made), {})[year] = mw
    setting, scores = tune(data)
    result = {"setting": setting, "tuning_best": min(scores), "tuning_flat": scores[0], "tuning_worst": max(scores),
              "made": [TEST_MADE[0], TEST_MADE[-1]], "last": LAST, "seasons": {}}  # fmt: skip
    model = {"setting": setting, "last": LAST, "spread": {}, "shared_growth": {}}
    for season, table in data.items():
        rows = test_rows(table, filed[season], setting)
        result["seasons"][season] = score(rows) | {
            "gain_95": interval(rows, lambda r: abs(r["filed_error"]) - abs(r["error"])),
            "cost_gain_95": interval(rows, lambda r: cost(r["error"], -r["simple"], r["simple"]) - cost(r["error"], r["low"], r["high"])),
            "by_ahead": [{"ahead": h} | score([r for r in rows if r["ahead"] == h]) for h in range(1, fc.AHEAD + 1)],
            "by_made": [{"made": m} | score([r for r in rows if r["made"] == m]) for m in TEST_MADE],
        }  # fmt: skip
        model["spread"][season] = fc.spread(fc.past_errors(table, LAST, setting, FIRST))
        model["shared_growth"][season] = fc.shared_growth(table, LAST, setting["trend_years"])
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "model.json").write_text(json.dumps(model, indent=1) + "\n")
    (out / "results.json").write_text(json.dumps(result, indent=1) + "\n")
    return result
