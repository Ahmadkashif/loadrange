"""Yearly summer and winter peaks per planning area, from hourly demand."""

from pathlib import Path

import polars as pl

SEASONS = {"summer": (6, 9), "winter": (1, 3)}  # the months FERC Form 714 uses for its forecasts
MAX_FILLED = 0.05  # a season with more than this share of filled-in hours is not used


def peaks(path):
    """One row per area, year and season: the largest hourly demand in MW."""
    t = pl.scan_parquet(Path(path)).select(
        area="respondent_id_ferc714", at="datetime_utc", zone="timezone",
        mw="demand_imputed_pudl_mwh", filled=pl.col("demand_imputed_pudl_mwh_imputation_code").is_not_null(),
    ).filter(pl.col("mw") > 0)  # fmt: skip
    parts = []
    zones = t.select(pl.col("zone").cast(pl.String)).unique().collect()["zone"].drop_nulls().sort()
    for zone in zones:
        local = t.filter(pl.col("zone").cast(pl.String) == zone).with_columns(
            local=pl.col("at").dt.replace_time_zone("UTC").dt.convert_time_zone(zone)
        )
        for season, (first, last) in SEASONS.items():
            hours = local.filter(pl.col("local").dt.month().is_between(first, last))
            parts.append(
                hours.group_by("area", pl.col("local").dt.year().alias("year"))
                .agg(peak=pl.col("mw").max(), hours=pl.len(), filled=pl.col("filled").mean())
                .with_columns(season=pl.lit(season))
                .collect(engine="streaming")
            )
    # Zones can change for one area, so a season split over two zones is dropped by the hour count.
    return (
        pl.concat(parts)
        .filter((pl.col("hours") >= 2100) & (pl.col("filled") <= MAX_FILLED))
        .select("area", "year", "season", "peak")
        .unique(["area", "year", "season"], keep="first", maintain_order=True)
        .sort("area", "season", "year")
    )


def filed(path):
    """The peak forecasts that planning areas filed themselves: area, made (last year known), year, season, mw."""
    t = pl.read_parquet(path).select(
        area="respondent_id_ferc714", made=pl.col("report_year").cast(pl.Int32), year=pl.col("forecast_year").cast(pl.Int32),
        summer="summer_peak_demand_forecast_mw", winter="winter_peak_demand_forecast_mw",
    )  # fmt: skip
    return (
        t.unpivot(["summer", "winter"], index=["area", "made", "year"], variable_name="season", value_name="mw")
        .filter((pl.col("mw") > 0) & (pl.col("year") > pl.col("made")) & (pl.col("year") <= pl.col("made") + 10))
        .sort("area", "season", "made", "year")
    )
