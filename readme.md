# Day-ahead load forecast error recovery after compound hot–humid events

[中文说明](readme_cn.md)

This study tracks how the error in ERCOT's reported day-ahead load forecasts evolves for 48 hours after compound hot–humid events in 2019–2024. It covers four questions. RQ1 evaluates the Event-Conditioned Robust Recovery Ensemble (ECRRE). RQ2 measures signed residuals and early absolute errors. RQ3 tests forecast-error persistence, cumulative heat and humidity exposure. RQ4 assesses historical recalibration and the association between realized cooling and forecast errors.

The repository provides the frozen raw and processed data, analysis code, saved model predictions and tables, manuscript sources, and editable figures. The manuscript PDFs are [main text](results/manuscript/main.pdf) and [supplement](results/manuscript/supplementary_material.pdf). Their Chinese LaTeX sources are the reference for figure numbering and reported values.

## 1. Repository layout

```text
data/
  raw/                    12 EIA ZIPs, one official EIA CSV, 30 NOAA CSVs
  raw_manifest.csv        Snapshot checksums, filenames and source URLs
  processed/              Frozen hourly panels, events and 48-hour windows
  figure_inputs/          Published plotting subsets
  exploration/            Historical strict-rule panel and data-build audit
  README.md               Data attribution, field definitions and units
code/
  reproduce.py            Reproduction entry point
  raw_inputs.py           Snapshot verification and optional retrieval
  data_build_fallback.py  Raw-to-hourly data and event builder
  main_analysis.py        Signed recovery and matched controls
  feasible_grid_analysis.py, positive_spec_analysis.py, finalize_results.py
  method_benchmark.py, apply_ecrre.py, method_spec.md
  deepening/              Persistence, exposure, calibration and cooling
  figures/                Editable recipes and rendering configuration
  paper_tables.py, verify_results.py
  exploration/            Historical analysis implementations
  README.md               Settings, seeds and model split details
results/
  manuscript/             Unchanged reference TeX and PDFs and reporting notes
  archived/
    method/               OOF predictions, benchmarks, ablations and splits
    recovery/             Saved main and sensitivity results
    mechanisms/           Saved formation, mitigation and holdout statistics
    figure_sources/       Source CSV copies for the paper
    figures/              Published figures
  exploration/            Earlier, sparse, null and alternative specifications
  reproduced/             Rerun data, statistics, table CSVs and figure exports
requirements.txt
reproduction_report.md
```

## 2. Environment

The workflow was exercised on Linux with Python 3.12.3 and the dependency versions in `requirements.txt`. Install Noto Sans CJK SC for the manuscript plots. On Debian or Ubuntu its package is `fonts-noto-cjk`. No GPU, external weights, R, or MATLAB is required. Allow roughly 1 GB for the data, environment and rerun outputs. The statistical stages take several minutes on a CPU.

Run from the repository root.

```bash
mkdir -p .runtime/tmp .runtime/pip .runtime/cache
export TMPDIR="$PWD/.runtime/tmp"
export PIP_CACHE_DIR="$PWD/.runtime/pip"
export XDG_CACHE_HOME="$PWD/.runtime/cache"
python3.12 -B -m venv .venv
source .venv/bin/activate
python -B -m pip --isolated install --index-url https://pypi.org/simple --cache-dir "$PIP_CACHE_DIR" -r requirements.txt
python -B -m pip check
```

The analysis workflow needs no LaTeX. For optional typesetting of the supplied manuscripts, use XeLaTeX with the TeX Live Chinese/Fandol fonts and the packages imported in the TeX files. The original figure PDF names are available in `results/archived/figures/`.

To typeset the reference copies with their original figures, run the following commands.

```bash
mkdir -p .runtime/tex .runtime/texmf-var .runtime/texmf-config results/reproduced/manuscript
export TEXINPUTS="$PWD/results/archived/figures:"
export TEXMFVAR="$PWD/.runtime/texmf-var"
export TEXMFCONFIG="$PWD/.runtime/texmf-config"
for doc in main supplementary_material; do
  for pass in 1 2; do
    xelatex -interaction=nonstopmode -halt-on-error -output-directory=.runtime/tex "results/manuscript/$doc.tex" || exit
  done
  cp ".runtime/tex/$doc.pdf" results/reproduced/manuscript/
done
```

## 3. Data preparation and definitions

`data/raw/` already contains the 2019–2024 study snapshot. EIA-930 provides the `ERCO` actual load and day-ahead forecast in MW, local and UTC hour-ending, and imputed and adjusted fields. NOAA Global Surface Hourly supplies temperature and dew point from Houston (72243012960), Austin (72254013904), Dallas–Fort Worth (72259003927), San Antonio (72253012921) and Midland (72265023023). The builder converts NOAA times to Central time and the EIA hour-ending key, decodes temperature and dew point in °C, averages the available stations and retains missing weather. Of 52,601 load hours, 52,590 have both weather aggregates. The [data guide](data/README.md) gives the exact files, download URLs, station IDs, version notes, field definitions, and EIA and NOAA attribution.

```bash
python -B code/raw_inputs.py
# Optional if an archived input is missing
python -B code/raw_inputs.py --download
```

The primary rule uses May–October P90 temperature (33.88 °C) and P75 dew point (20.90 °C), with two or more consecutive qualifying hours. P95/P90 gives only five joint hours. The primary rule yields 35 candidates and 19 complete recovery windows (912 hours). The P80/P70 alternative (31.56/20.56 °C) yields 61 candidates and 14 complete windows. A new compound event censors recovery, while hot-only conditions are permitted in the primary compound window. Training-threshold checks use 2019–2022 data to set thresholds. The analysis code and report describe the variant-specific baseline, controls and screening.

The signed residual is actual minus forecast, in MW. Overprediction is its negative, absolute error is its magnitude, and squared error is in MW². Summed hourly residuals are in MWh. A positive calibration gain means a smaller forecast error after adding the saved predicted residual to the reported forecast.

## 4. Reproduce the results

```bash
python -B code/reproduce.py all
```

The stage commands below can also be run individually in this order. They use the frozen analysis versions in `data/processed/` where the original analysis did, and put all new outputs under `results/reproduced/`. The raw rebuild independently verifies the frozen analysis inputs. It generates the full schema, while the archived `_feasible` inputs preserve the schemas of the mechanism analysis.

| Command | Reads | Produces under `results/reproduced/` |
|---|---|---|
| `python -B code/reproduce.py verify-data` | `data/raw_manifest.csv`, `data/raw/` | Source integrity result in the terminal |
| `python -B code/reproduce.py build-data` | `data/raw/` | `data/` hourly fusion panel, event windows, event candidates and build counts |
| `python -B code/reproduce.py recovery-main` | `data/processed/erco_hourly_full.csv` | `recovery/main_fixed/` event tables, controls, profiles and signed robustness |
| `python -B code/reproduce.py grid` | `data/processed/erco_hourly_feasible.csv` | `recovery/grid/` and `recovery/grid_train/` all-season and training-threshold sensitivity |
| `python -B code/reproduce.py alternative` | `data/processed/erco_hourly_full.csv` | `recovery/positive_spec/` and `recovery/positive_spec_train/` P80/P70 estimates, robustness and slices |
| `python -B code/reproduce.py recovery-summary` | Rerun recovery tables, frozen feasible panel and event data, existing method artifacts | `recovery/` joined results with variants and negative findings retained |
| `python -B code/reproduce.py formation` | `data/processed/*_feasible.csv` | `mechanisms/formation_*.csv` and `mechanisms/thermal_*.csv` |
| `python -B code/reproduce.py mitigation` | Archived grouped OOF predictions, chronological and phase results, feasible event hours | `mechanisms/mitigation_*.csv` and `mechanisms/cooling_*.csv` |
| `python -B code/reproduce.py tables` | Rerun data and statistics, frozen RQ1 and holdout tables | `tables/table_*.csv`, coverage and the hot-only comparison |
| `python -B code/reproduce.py figures` | Rerun statistics and archived model results | `figure_inputs/` CSVs and `figures/` PDF, SVG and PNG |
| `python -B code/reproduce.py check` | Full-precision outputs, archived sources and TeX tables | `numerical_checks.json` |

## 5. Paper crosswalk

The table below names outputs relative to `results/reproduced/`. Archive inputs and runnable commands for each item are indexed in [reproduction_report.md](reproduction_report.md). Full-precision CSVs preserve uncertainty and exact p values. Table display precision comes from the corresponding TeX table.

| Paper location | Result and row locator |
|---|---|
| §3.1, Table S7 | `data/build_summary_fallback.json`, `tables/table_S7.csv`, `tables/S7_by_event.csv`. 19 complete events, all five stations. |
| Table 1, Table S1, Figure S7 | `tables/table_1.csv`, `tables/table_S1_*.csv`, `figures/figure_S7.*`. Archived grouped MAE 940.25 MW and 41.59 MW advantage over random forest. Chronological ECRRE MAE 848.20 MW. |
| Table 2, Table S2 | `tables/table_2.csv`, `tables/table_S2.csv`. Archive-based pooled MAE increases +27.30, +1.21 and +1.55 MW. |
| Figure 1, Table S3 | `figures/rq2_recovery_main.*`, `tables/table_S3.csv`. Matched contrasts −55.08 and −77.39 MW are nonsignificant. Late change versus baseline is −717.39 MW. P80/P70 early matched absolute-error increase is +764.68 MW. |
| Figures S1, S2, S9, Table S4 | `figures/rq2_robustness_abs.*`, `figures/rq2_validation_abs.*`, `figures/figure_S9.*`, `tables/table_S4.csv`. Use the row's threshold, baseline and sample scope. |
| Figure 2, Figure S3, Table S5 | `figures/rq3_persistence_main.*`, `figures/rq3_persistence_validation.*`, `tables/table_S5.csv`. Coefficients 1.610 in hours 1–6 and 0.295 in hours 25–48. |
| Table 3, Figure S4, Table S6 | `tables/table_3_*.csv`, `figures/rq3_thermal_refutation.*`, `tables/table_S6.csv`. Early duration and cumulative dew-point rho are −0.711 and −0.712. Joint exposure remains exploratory. |
| Figure 3, Figures S5, S8, Table S8 | `figures/rq4_calibration_main.*`, `figures/rq4_calibration_validation.*`, `figures/figure_S8.*`, `tables/table_S8_*.csv`. Gains +204.42 MW for hours 1–3 and −33.82 MW in the 1–6 hour holdout. |
| Table 4, Figure S6, Table S9 | `tables/table_4_*.csv`, `figures/rq4_cooling_refutation.*`, `tables/table_S9_*.csv`. Temperature decline and absolute error coefficient +88.32 MW/°C. The controlled dew-point estimate is negative with a wide interval. |

## 6. ECRRE and verification scope

`code/method_benchmark.py` and `code/method_spec.md` describe ECRRE, six classic comparators and three ablations. The paper displays five comparators because the event-type and relative-hour profiles have the same four summary metrics. The 19 events, the five grouped test folds and the four-event chronological test are recorded in `results/archived/method/event_splits.csv`. The same folder contains the 912-hour grouped OOF predictions per method, benchmark summaries, bootstrap tables, fold-level ablation summaries and pooled ablation metrics. [Analysis settings](code/README.md) provides seeds, pooling formulas and model parameters.

RQ1, the chronological model fit and the phase-by-method comparison use existing results in this delivery. The workflow runs no model training, comparison, or ablation. RQ4 reruns historical calibration inference using the saved grouped predictions. Its chronological estimates are reused because hourly holdout predictions and fitted model weights were absent from the research archive.

## 7. Verified results and limits

The raw rebuild matches the three full-schema frozen processed CSVs. The run reproduced paper table values at their stated precision and all 12 plots from their underlying rows. Figure layout and fonts can vary slightly across Matplotlib versions. [The reproduction report](reproduction_report.md) records the separate status of each table, figure, and archived component.

Several implementation details affect interpretation. The general signed-recovery runner interleaves extra bootstrap draws. The manuscript table adapter restores the archived draw order. The signed recovery baseline uses a 24-hour lookback ending at the event end, whereas the manuscript describes the lookback before event start. The S2 slice numbers use event-versus-baseline one-sample tests despite the figure's matched-control label. S9 uses baseline-adjusted residuals and counts baseline-eligible candidates, giving 22 in the primary grid cell where the raw event list has 35. The report also documents the NOAA fieldwise selection and ECRRE's pooled shrinkage target.

The estimates describe historical associations with observed weather in a small event sample. Early historical calibration benefits and the nonsignificant negative chronological gains are both included. No license for the study's code or manuscript was supplied. Upstream data attribution and reuse are documented in the data guide.
