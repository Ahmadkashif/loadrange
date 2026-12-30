"""Peak electricity demand for the next ten years, with a low, best and high guess."""

import argparse
import csv
import json
import sys
import time
from pathlib import Path

from . import __version__

DATA = Path(__file__).parent / "data"


def read_peaks(path):
    """{year: MW} from a CSV with the columns year and peak_mw."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = csv.DictReader(f)
        if not {"year", "peak_mw"} <= set(rows.fieldnames or []):
            raise ValueError(f"{path} needs the columns year and peak_mw")
        out = {}
        for line, r in enumerate(rows, 2):
            try:
                year, mw = int(r["year"]), float(r["peak_mw"])
            except (TypeError, ValueError):
                raise ValueError(f"line {line}: year and peak_mw must be numbers") from None
            if not 0 < mw < 1e7:
                raise ValueError(f"line {line}: peak_mw must be above 0")
            if year in out:
                raise ValueError(f"line {line}: {year} appears twice")
            out[year] = mw
    if not out:
        raise ValueError(f"{path} has no peaks")
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(prog="loadrange", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("demo", help="show the recorded test results and write a page, offline")
    p.add_argument("--out", default="demo/index.html")
    p = sub.add_parser("forecast", help="ten years ahead for your own yearly peaks, as CSV")
    p.add_argument("peaks", help="CSV with the columns year,peak_mw")
    p.add_argument("--season", choices=["summer", "winter"], default="summer")
    p.add_argument("--request", action="append", default=[], metavar="MW:YEAR:CHANCE", help="a large new customer; repeat for more")
    p = sub.add_parser("train", help="tune, test and store the ranges")
    p.add_argument("--hourly", required=True, help="out_ferc714__hourly_planning_area_demand.parquet")
    p.add_argument("--filed", required=True, help="core_ferc714__yearly_planning_area_demand_forecast.parquet")
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            from . import demo

            start = time.time()
            print(demo.run(args.out))
            print(f"wrote {args.out} in {time.time() - start:.1f}s")
        elif args.command == "forecast":
            from .scenario import outlook, parse

            model = json.loads((DATA / "model.json").read_text())
            rows = outlook(read_peaks(args.peaks), model, args.season, [parse(t) for t in args.request])
            w = csv.writer(sys.stdout)
            w.writerow(["year", "low_mw", "best_mw", "high_mw"])
            w.writerows([r["year"], *(round(r[k], 1) for k in ("low", "best", "high"))] for r in rows)
        else:
            from .peaks import filed, peaks
            from .train import run

            for path in (args.hourly, args.filed):
                if not Path(path).is_file():
                    raise ValueError(f"no such file: {path}")
            run(peaks(args.hourly), filed(args.filed))
    except (ValueError, OSError) as e:
        print(f"loadrange: {e}", file=sys.stderr)
        return 2
    return 0
