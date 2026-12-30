"""All peaks and hourly demand here are invented."""

import csv
import datetime as dt
import io
import json
import math
import os
import random
import re

import polars as pl
import pytest

from loadrange import demo, train
from loadrange import forecast as fc
from loadrange.cli import main
from loadrange.peaks import filed, peaks
from loadrange.scenario import mixes, outlook, parse

DATA = train.DATA
MODEL = json.loads((DATA / "model.json").read_text())
TREND = {"level_years": 3, "trend_years": 8, "own": 1, "shared": 0}


def hourly(tmp_path, year=2023, skip=0, filled=0, spike=None, zone="America/New_York"):
    start = dt.datetime(year, 1, 1)
    at = [start + dt.timedelta(hours=h) for h in range(8760)][skip:]
    mw = [100.0] * len(at)
    if spike:
        mw[at.index(spike)] = 900.0
    code = ["x"] * filled + [None] * (len(at) - filled)
    t = pl.DataFrame({"respondent_id_ferc714": [7] * len(at), "datetime_utc": at, "timezone": [zone] * len(at),
                      "demand_imputed_pudl_mwh": mw, "demand_imputed_pudl_mwh_imputation_code": code},
                     schema_overrides={"demand_imputed_pudl_mwh_imputation_code": pl.String})  # fmt: skip
    t.write_parquet(tmp_path / "h.parquet")
    return tmp_path / "h.parquet"


def test_seasons_follow_local_time(tmp_path):
    # 03:00 UTC on 1 October is still 30 September in New York.
    got = peaks(hourly(tmp_path, spike=dt.datetime(2023, 10, 1, 3)))
    assert {r["season"]: r["peak"] for r in got.iter_rows(named=True)} == {"summer": 900, "winter": 100}
    got = peaks(hourly(tmp_path, spike=dt.datetime(2023, 10, 1, 4)))
    assert got["peak"].max() == 100


def test_seasons_with_gaps_or_many_filled_hours_are_dropped(tmp_path):
    assert peaks(hourly(tmp_path, skip=300))["season"].to_list() == ["summer"]
    assert peaks(hourly(tmp_path, filled=300))["season"].to_list() == ["summer"]


def test_filed_forecasts_keep_one_to_ten_years_ahead(tmp_path):
    t = pl.DataFrame({"respondent_id_ferc714": [1] * 4, "report_year": [2015] * 4, "forecast_year": [2015, 2016, 2025, 2026],
                      "summer_peak_demand_forecast_mw": [5.0] * 4, "winter_peak_demand_forecast_mw": [0.0, None, 4.0, 4.0]})  # fmt: skip
    t.write_parquet(tmp_path / "f.parquet")
    got = [(r["season"], r["year"]) for r in filed(tmp_path / "f.parquet").iter_rows(named=True)]
    assert got == [("summer", 2016), ("summer", 2025), ("winter", 2025)]


def test_a_guess_follows_steady_growth_and_ignores_later_years():
    s = {y: 100 * 1.02 ** (y - 2010) for y in range(2010, 2021)}
    g = fc.guess(s, 2018, 0.0, TREND)
    assert math.exp(g[1]) == pytest.approx(s[2020]) and len(g) == 10
    assert fc.guess(s | {2019: 1.0, 2020: 1.0}, 2018, 0.0, TREND) == g
    assert fc.guess(s, 2021, 0.0, TREND) is None and fc.guess({2018: 1, 2017: 1}, 2018, 0.0, TREND) is None


def test_one_odd_year_barely_moves_the_trend():
    s = [(y, 0.02 * y) for y in range(8)]
    assert fc.slope(s[:4] + [(4, 5.0)] + s[5:]) == pytest.approx(0.02, abs=0.01)


def invented_areas(n=60, seed=2):
    rng, out = random.Random(seed), {}
    for a in range(n):
        level, out[a] = rng.uniform(5, 9), {}
        for y in range(2006, 2026):
            level += rng.gauss(0, 0.03)
            out[a][y] = math.exp(level + rng.gauss(0, 0.02))
    return out


def test_past_errors_use_only_outcomes_known_by_then():
    t = invented_areas()
    a = fc.past_errors(t, 2015, train.SETTINGS[0], 2008)
    changed = {k: {y: v * (9 if y > 2015 else 1) for y, v in s.items()} for k, s in t.items()}
    assert fc.past_errors(changed, 2015, train.SETTINGS[0], 2008) == a
    assert len(a[7]) == 60 and not a[8]


def test_range_covers_about_eight_in_ten_on_invented_areas():
    t = invented_areas(300)  # with 60 areas the share moves between 0.71 and 0.84 from one seed to the next
    ahead = {(a, m): {m + h: t[a][m] for h in range(1, 11)} for a in t for m in range(2014, 2025)}
    s = train.score(train.test_rows(t, ahead, train.SETTINGS[0]))
    assert s["inside"] == pytest.approx(0.8, abs=0.04) and s["miss"] == pytest.approx(s["filed_miss"])


def test_ranges_never_narrow_and_need_enough_errors():
    rng = random.Random(1)
    e = {h: [rng.gauss(0, 0.05) for _ in range(200)] if h < 4 else [] for h in range(1, 11)}
    s = fc.spread(e)
    assert all(a[0] >= b[0] and a[1] <= b[1] for a, b in zip(s, s[1:], strict=False)) and all(lo <= 0 <= hi for lo, hi in s)
    with pytest.raises(ValueError, match="past errors"):
        fc.spread({h: [0.1] for h in range(1, 11)})


def test_filed_forecasts_for_another_area_are_left_out():
    t = invented_areas(5) | {a: s for a, s in invented_areas(60, 3).items() if a >= 5}
    right = {m + h: t[0][m] for m in [2014] for h in range(1, 11)}
    wrong = {y: 3 * v for y, v in right.items()}
    assert train.test_rows(t, {(0, 2014): right}, train.SETTINGS[0]) and not train.test_rows(t, {(0, 2014): wrong}, train.SETTINGS[0])


def test_large_customers_raise_the_range_only_from_their_first_year():
    a, b = outlook(demo.PEAKS, MODEL, "summer"), outlook(demo.PEAKS, MODEL, "summer", [(1000, 2030, 0.5)])
    assert a[:4] == b[:4] and b[4]["best"] == pytest.approx(a[4]["best"] + 500)
    assert b[4]["high"] > a[4]["high"] + 300 and a[4]["low"] <= b[4]["low"] < a[4]["low"] + 500
    sure = outlook(demo.PEAKS, MODEL, "summer", [(1000, 2030, 1.0)])[4]
    assert sure["low"] == pytest.approx(a[4]["low"] + 1000, rel=0.002) and sure["high"] == pytest.approx(a[4]["high"] + 1000, rel=0.002)


def test_chances_of_every_mix_are_counted():
    got = mixes([(100, 0.5), (100, 0.5), (50, 0.2)])
    assert got[200] == pytest.approx(0.2) and got[100] == pytest.approx(0.4) and sum(got.values()) == pytest.approx(1)


def test_interval_score_charges_for_width_and_misses():
    assert train.cost(0.0, -0.1, 0.1) == pytest.approx(0.2) and train.cost(0.15, -0.1, 0.1) == pytest.approx(0.7)


def write(tmp_path, text):
    (tmp_path / "p.csv").write_text(text)
    return str(tmp_path / "p.csv")


GOOD = "year,peak_mw\n2021,100\n2022,104\n2023,103\n"


def test_forecast_command(tmp_path, capsys):
    assert main(["forecast", write(tmp_path, GOOD), "--season", "winter", "--request", "50:2026:0.5"]) == 0
    rows = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
    assert [r["year"] for r in rows] == [str(y) for y in range(2024, 2034)]
    assert all(float(r["low_mw"]) < float(r["best_mw"]) < float(r["high_mw"]) for r in rows)


@pytest.mark.parametrize("text, extra, message", [
    ("year,mw\n1,2\n", [], "needs the columns"), ("year,peak_mw\n2021,abc\n", [], "line 2"), ("year,peak_mw\n", [], "no peaks"),
    ("year,peak_mw\n2021,5\n2021,6\n", [], "twice"), ("year,peak_mw\n2021,-5\n", [], "above 0"), ("year,peak_mw\n2023,5\n", [], "at least 3"),
    (GOOD, ["--request", "50:2026"], "must look like"), (GOOD, ["--request", "50:2026:1.5"], "between 0 and 1"),
    (GOOD, ["--request", "50:2026:0.5"] * 13, "at most 12"),
    (GOOD, ["--request", "50:2023:0.5"], "use a year from 2024 to 2033")])  # fmt: skip
def test_bad_input_is_explained(text, extra, message, tmp_path, capsys):
    assert main(["forecast", write(tmp_path, text), *extra]) == 2
    assert message in capsys.readouterr().err


def test_missing_files_are_explained(capsys):
    assert main(["forecast", "gone.csv"]) == 2 and main(["train", "--hourly", "gone.parquet", "--filed", "x"]) == 2
    assert capsys.readouterr().err.count("gone") == 2
    assert parse("300:2028:0.4") == (300, 2028, 0.4)


def test_demo_is_self_contained_and_labelled(tmp_path):
    out = tmp_path / "p.html"
    text = demo.run(out)
    page = out.read_text()
    assert not re.search(r"""(src|href)=|https?://|@import|url\(""", page)
    assert "Recorded results" in text and "made-up" in text and "are made up" in page and "Catalyst Cooperative" in page


def test_no_demand_records_are_shipped():
    assert sorted(p.name for p in DATA.iterdir()) == ["model.json", "page.html", "results.json"]


@pytest.mark.skipif("LOADRANGE_DATA" not in os.environ, reason="set LOADRANGE_DATA to the folder with both downloads to repeat the real test")
def test_published_results_repeat_on_the_real_files(tmp_path):
    folder = os.environ["LOADRANGE_DATA"]
    got = train.run(peaks(f"{folder}/hourly.parquet"), filed(f"{folder}/core_ferc714__yearly_planning_area_demand_forecast.parquet"), tmp_path)
    assert got["seasons"] == json.loads((DATA / "results.json").read_text())["seasons"]
