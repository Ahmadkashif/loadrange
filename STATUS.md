# Status: done

- **Tests:** `uv run pytest` in a clean copy: `26 passed, 1 skipped in 1.21s`. The skipped test repeats the published results from the real files. With `LOADRANGE_DATA` set it ran too: `27 passed in 11.49s`.
- **Demo:** `uv run loadrange demo` (offline, under a second, writes `demo/index.html`). Looked at in desktop and phone widths.

| Criterion | Evidence |
|---|---|
| 1. Peaks in local time, gaps dropped | `test_seasons_follow_local_time`, `test_seasons_with_gaps_or_many_filled_hours_are_dropped` |
| 2. Nothing from later years | `test_past_errors_use_only_outcomes_known_by_then`, `test_a_guess_follows_steady_growth_and_ignores_later_years` |
| 3. Range checked and compared | `test_range_covers_about_eight_in_ten_on_invented_areas`, `test_published_results_repeat_on_the_real_files`, README results |
| 4. Large customers as scenarios | `test_large_customers_raise_the_range_only_from_their_first_year`, `test_chances_of_every_mix_are_counted` |
| 5. Clear messages | `test_bad_input_is_explained`, `test_missing_files_are_explained` |
| 6. Offline, labelled demo | `test_demo_is_self_contained_and_labelled`, `test_no_demand_records_are_shipped` |

## Known gaps

- The best guess is the last peak, with no growth. It does not beat the areas' own filed forecasts.
- The large-customer scenarios are not tested against real requests, which are private.
- Coverage fell to 72% to 74% for summer forecasts made in 2019 to 2021, and to 64% for winter forecasts made in 2023.
- One range width, in percent, for every area.
