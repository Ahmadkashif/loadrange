# loadrange

Utilities must plan for the highest demand of the year up to ten years ahead, while large new customers may or may not arrive. loadrange gives a best guess with a low and a high, and shows how often the real peak landed between them.

![The demo page](demo/screenshot.png)

## Quick start

```sh
uv run loadrange demo          # offline, writes demo/index.html
uv run loadrange forecast my_peaks.csv --season summer --request 300:2028:0.4
uv run pytest
```

`my_peaks.csv` has the columns `year,peak_mw`. A request is `MW:first year:chance of being built`, and can be repeated.

## How it works

1. Take each area's summer and winter peak from 20 years of hourly demand.
2. The best guess is the last peak. Growth rules were tried on early years (forecasts made in 2008 to 2012, checked up to 2014) and none did better.
3. For the range, go back to each earlier year, make the same guess, and collect how far off it was. The 10% and 90% points of those misses, smoothed over the distance, give an 80% range.
4. New customers are scenarios. Every mix of built and not built is counted, using the chances you give and treating each request as separate from the others.

No language model is used.

## Measured results

Forecasts made as if in each year from 2014 to 2024, one to ten years ahead, checked against real peaks up to 2025.

| | Summer | Winter |
|---|---|---|
| Forecasts (areas) | 5,318 (100) | 5,215 (99) |
| Real peak inside the 80% range | 80.6% | 79.0% |
| Above the range / below it | 14.2% / 5.2% | 14.2% / 6.7% |
| Simple range: inside | 75.7% | 88.6% |
| Interval score, loadrange (lower is better) | 0.374 | 0.517 |
| Interval score, simple range | 0.428 | 0.582 |
| Average miss of the best guess | 8.0% | 10.3% |
| Average miss of the area's own filed forecast | 7.6% | 11.4% |

- **The ranges beat the simple range.** That one uses the area's own year-to-year swings, widened with the square root of the distance. The gain in interval score is 0.054 in summer (95% interval 0.018 to 0.086) and 0.065 in winter (0.024 to 0.104), resampling whole areas.
- **The best guess does not beat the areas' own forecasts.** The difference is not proven in either season. In summer it is closer for the first three years and worse after that: ten years out it missed by 13.9% against 9.8%.

Misses are the size of the log ratio of real to forecast peak, which is close to a percentage.

## Limits

- The best guess has no growth in it. In summer the real peak was 5% above it on average. If demand grows faster than in 2006 to 2025, the range will be too low.
- Coverage is an average. For summer forecasts made in 2019 to 2021 it was only 72% to 74%, and for winter forecasts made in 2023 it was 64%.
- The range is the same width, in percent, for every area.
- Some planning areas overlap, and all share the same weather and economy, so the forecasts are not independent.
- Filed forecasts more than 1.5 times above or below the last peak were left out of the comparison, because they often describe a different area.
- Missing hours were filled in by the data's publisher, sometimes using neighbouring hours or areas. Seasons with over 5% of such hours were dropped.
- Real requests from large customers are private. The scenario part has not been tested against any, and it assumes requests are independent.
- This is not planning or investment advice.

## Data

FERC Form 714 (hourly demand and filed forecasts), cleaned and published by Catalyst Cooperative in PUDL under CC BY 4.0. No data file is in this repo. See [DATA_LICENSES.md](DATA_LICENSES.md). The code is under the [MIT licence](LICENSE).

To repeat the test, download the two files named there and run `uv run loadrange train --hourly <file> --filed <file>`.
