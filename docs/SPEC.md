# loadrange: what it must do

**User:** a utility planner or regulator's analyst who needs a peak demand forecast with a fair range, for the next ten years.

**Core idea:** measure how wrong a plain forecast has been at each distance in the past, use that as the range, and check on later years how often the real peak fell inside.

## Criteria

1. Yearly summer (June to September) and winter (January to March) peaks come from hourly demand in local time. Seasons with gaps, or with more than 5% of hours filled in, are not used.
2. A forecast made in a given year uses nothing from later years, including the errors that set its range.
3. On held-out years the 80% range is checked at every distance from one to ten years, and compared with a simple range and with the forecasts the areas filed themselves.
4. Large new customers can be added as scenarios with a size, a start year and a chance. They change the range only from their first year.
5. Bad input gets a clear message and exit code 2.
6. The demo runs offline, writes one self-contained page, and labels what is recorded and what is made up.

## Out of scope

Substation forecasts, weather, real customer requests (these are private), and advice on what to build.
