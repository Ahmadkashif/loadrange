"""Show the recorded test results and a made-up utility with made-up large customers, offline."""

import json
from pathlib import Path

from .scenario import outlook

DATA = Path(__file__).parent / "data"
# Not a real utility and not real customers.
PEAKS = {2018: 5010, 2019: 4890, 2020: 5120, 2021: 5080, 2022: 5230, 2023: 5150, 2024: 5310, 2025: 5260}
REQUESTS = [("Data centre A", 600, 2028, 0.5), ("Data centre B", 900, 2030, 0.3), ("Battery plant", 250, 2029, 0.6)]


def run(out="demo/index.html"):
    r = json.loads((DATA / "results.json").read_text())
    m = json.loads((DATA / "model.json").read_text())
    asks = [q[1:] for q in REQUESTS]
    plain, busy = outlook(PEAKS, m, "summer"), outlook(PEAKS, m, "summer", asks)
    data = {"r": r, "m": m, "peaks": sorted(PEAKS.items()), "requests": REQUESTS, "check": busy}
    page = (DATA / "page.html").read_text().replace("/*DATA*/null", json.dumps(data).replace("</", "<\\/"))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page)
    return summary(r, plain, busy)


def summary(r, plain, busy):
    lines = [
        "Recorded results of the held-out test (not recomputed here).",
        f"Forecasts made with data up to {r['made'][0]} to {r['made'][1]}, one to ten years ahead, checked up to {r['last']}.", "",
        f"{'':<8}{'forecasts':>10}{'inside the 80% range':>22}{'average miss':>14}{'own filed forecast':>20}",
    ]  # fmt: skip
    for season, s in r["seasons"].items():
        lines.append(f"{season:<8}{s['forecasts']:>10,}{s['inside']:>21.1%} {s['miss']:>13.1%}{s['filed_miss']:>20.1%}")
    lines += ["", f"Scored now: a made-up utility with a {PEAKS[2025]:,} MW summer peak in 2025."]
    for name, rows in (("no new large customers", plain), ("three made-up requests", busy)):
        e = rows[-1]
        lines.append(f"  {e['year']}, {name:<24}{e['low']:>7,.0f} to {e['high']:,.0f} MW, best guess {e['best']:,.0f}")
    return "\n".join(lines)
