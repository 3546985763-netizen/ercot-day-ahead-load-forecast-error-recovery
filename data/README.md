# Data sources and variables

## Frozen study inputs

`raw_manifest.csv` lists the 43 required files, their sizes, SHA-256 digests and recovery URLs. `raw/` contains byte-for-byte copies from the experiment archive. Run `python -B code/raw_inputs.py` from the repository root to verify the snapshot. Add `--download` to restore missing files. The downloader accepts files only if their digests match, so an updated upstream file may require restoring the archived copy.

| Source | Snapshot and local names | Attribution |
|---|---|---|
| U.S. Energy Information Administration, Form EIA-930 Hourly Electric Grid Monitor | Balance files 2019 H1–2024 H2, `raw/eia930-YYYYhalfN.zip`, plus `raw/EIA930_BALANCE_2024_Jul_Dec.csv`. The valid 2024 H2 ZIP is named `eia930-2024half2_retry.zip`. All 12 ZIP MD5 digests match the cited Zenodo version. The source workspace's empty first 2024 H2 download was omitted. | Acknowledge U.S. Energy Information Administration and the publication period/date when available. Cite Catalyst Cooperative for the archived copy. [EIA source](https://www.eia.gov/electricity/930-content/about.html), [EIA reuse terms](https://www.eia.gov/about/copyrights_reuse.php), [Catalyst Cooperative archive](https://zenodo.org/records/22525116), [official 2024 H2 CSV](https://www.eia.gov/electricity/gridmonitor/sixMonthFiles/EIA930_BALANCE_2024_Jul_Dec.csv). |
| NOAA National Centers for Environmental Information (2001), Global Surface Hourly, five Texas stations, 2019–2024 | 30 annual NODD CSV objects, `raw/noaa_STATION_YEAR_s3.csv`. The research inventory records access on 2026-11-24. Annual records can have observation gaps. | Credit NOAA/NCEI and identify the subset and access date. The processed CSVs contain derived observations. [NCEI citation and use constraints](https://www.ncei.noaa.gov/metadata/geoportal/rest/metadata/item/gov.noaa.ncdc:C00532/html), [NOAA NODD access and attribution](https://registry.opendata.aws/noaa-isd/). |

Both upstream download routes are public HTTPS and require no keys for these files. The NOAA object URL is `https://noaa-global-hourly-pds.s3.amazonaws.com/YEAR/STATION.csv`. The superseded ISD product is used for the frozen historical series.

| Location | NOAA USAF/WBAN key |
|---|---|
| Houston Intercontinental | 72243012960 |
| Austin Bergstrom | 72254013904 |
| Dallas–Fort Worth | 72259003927 |
| San Antonio International | 72253012921 |
| Midland International | 72265023023 |

## Raw and processed field guide

| Files | Fields and meaning |
|---|---|
| EIA balance files | `Balancing Authority=ERCO`, original `Data Date` and `Hour Number`, local and UTC hour-ending, actual `Demand (MW)`, and `Demand Forecast (MW)` as reported. `(Imputed)` and `(Adjusted)` fields are retained as supplied for audit. |
| NOAA annual CSVs | `STATION`, UTC `DATE`, `TMP` and `DEW` (signed value in tenths of °C plus quality code), `LATITUDE`, `LONGITUDE`. All raw columns are retained in the source CSVs. |
| `processed/erco_hourly_full.csv`, `processed/erco_hourly_feasible.csv` | 52,601 sorted local hour-ending rows from 2019-01-01 01:00 to 2024-12-31 23:00. Parsed `timestamp_local`, audit `timestamp_utc`, `demand`, `forecast`, and `residual=demand-forecast` in MW. `temp_c` and `dewpoint_c` are the available-station means in °C. `station_count` counts unique contributing stations. The 11 load rows without matched weather are retained as missing. |
| `processed/erco_events.csv`, `processed/erco_events_feasible.csv` | The 35 event candidates, stable event ID, local start/end, duration in hours, at-end temperatures, thresholds in °C and strict-rule count. These two archived files are byte-identical. |
| `processed/erco_event_hourly.csv`, `processed/erco_event_hourly_feasible.csv` | The same 19 complete 48-hour windows, 912 rows. `event_time_since_end` (alias `rel_hour` in the full schema), `pre_residual_mean` (MW), `event_end`, `event_duration`. The full schema also exports `event_type` and marks attached recovery rows in `hot_humid_event`. The `_feasible` analysis snapshot uses the earlier label schema. Use `hot_humid_candidate` for the threshold-exceedance flag. `split` records calendar years through 2022 vs 2023–2024. ECRRE uses its separate event assignments. |
| `figure_inputs/*.csv` | Published figure data with stable `row_id`, estimates and uncertainty. `sd` in Figure 1 means the sample SD across windows, in MW. For forest plots, `ci_low` and `ci_high` follow the article's indicated inference procedure. |
| `exploration/` | Earlier strict-rule panel and saved data-build audit outputs with their original schemas. These are historical evidence for the sparse specification. |

Load rows are deduplicated on naive Central hour-ending, retaining the UTC timestamp for daylight-saving audits. The fallback builder maps each NOAA observation from UTC to `America/Chicago`, then floors to the local hour and adds one hour. The archived implementation drops records only when both `TMP` and `DEW` are missing and uses the last non-missing value per field within each station-hour. It decodes missing sentinels and leaves quality codes in the raw files. The paper describes the last row with both fields valid. See the reproduction report for this difference.

The main event rule uses May–October hours with both weather variables and at least two stations. P90 temperature is 33.88 °C and P75 dew point is 20.90 °C. At least two successive qualifying hours form a compound event. P95/P90 produced five joint hours. The main post-event sample requires 48 hours before the next compound event. Hot-only hours are allowed in the main compound recovery window. Observed weather gaps are left as missing. The absolute-error alternative uses P80/P70 (31.56/20.56 °C), 61 candidates and 14 complete windows. The training-threshold check fits on 2019–2022 (31.24/20.48 °C). The archived truncated multi-year NOAA API downloads were audit backups and are omitted from this repository. The 30 annual snapshots cover the verified build.

## Analysis and prediction fields

- `e` or `y` is signed error (actual minus report forecast, MW). `abs_residual=|e|` in MW, `sq_residual=e²` in MW², and `overprediction=-e` in MW. A one-hour sum of residuals has units MWh.
- `mean_1_24` and similar names are window averages. In grid event tables, these are changes from the corresponding baseline. `delta_mean_1_24` explicitly denotes that change in the signed recovery tables. `n_pre` and `n_post` are valid hours or retained window lengths. `episode` links matched control CSVs to their event. Full reports specify the comparison population and test.
- `duration_h` is exposure duration. `heat_load_degree_h` and `moisture_load_degree_h` sum positive temperature and dew-point excess over the event, in °C·h. `joint_heat_moisture_load` sums their hourly products, in °C²·h. `cool_temp` and `cool_combined` measure drops from the first post-event hour in °C.
- `method_predictions_oof.csv` stores test fold, observation index, event ID, event end, relative hour, method, observed residual `y`, and predicted residual `pred`, both in MW. The `END_...` ID is a code-generated label. Use `event_end` for the local calendar time. `gain_abs=|y|-|y-pred|` (MW) and `gain_sq=y²-(y-pred)²` (MW²). Positive gains mean lower forecast error after calibration.
- `MAE` and `RMSE` are in MW, `R2` and `SignAccuracy` are dimensionless, and `MeanError` in the method code is `pred-y`, in MW. In paired method results, the advantage is comparator MAE minus ECRRE MAE.
- Use the row's specific `p_boot`, `p_t`, `p_sign`, `p_cluster`, `p_permutation` or `holm_p_family`. Archived blanks represent missing or inapplicable estimates. A zero from finite bootstrap draws is displayed as `<0.001` where the paper does so.

`source_inventory.md` is a historical research record with paths as they were in the research workspace. Current entry points and paper crosswalk appear in the repository README.
