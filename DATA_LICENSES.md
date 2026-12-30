# Data sources and licences

The MIT licence covers the code only.

| Table | URL |
|---|---|
| Hourly demand | https://s3.us-west-2.amazonaws.com/pudl.catalyst.coop/stable/out_ferc714__hourly_planning_area_demand.parquet |
| Filed peak forecasts | https://s3.us-west-2.amazonaws.com/pudl.catalyst.coop/stable/core_ferc714__yearly_planning_area_demand_forecast.parquet |
| Licence and descriptions | https://s3.us-west-2.amazonaws.com/pudl.catalyst.coop/stable/pudl_parquet_datapackage.json |

- **Publisher:** Catalyst Cooperative, Public Utility Data Liberation project (PUDL). Original source: FERC Form 714.
- **Licence:** the package file lists "Creative Commons Attribution 4.0" (CC-BY-4.0, https://creativecommons.org/licenses/by/4.0), for the package and for each table. Read 2026-12-31. The package was created 2026-12-09.
- **Fetched:** 2026-12-31, one plain download of each file from the public links above, with a generic client name.
- **Changes made:** yearly peaks were taken from the hourly demand, and errors and averages were worked out from those.
- **In this repo:** no data file. `src/loadrange/data/model.json` holds the learned ranges, and `results.json` holds summary scores over all areas. The utility and customers in the demo are made up.

Credit: Catalyst Cooperative, PUDL, CC BY 4.0. Catalyst Cooperative does not endorse this project.
