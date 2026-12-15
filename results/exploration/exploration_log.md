# Analysis exploration log

- Run date: 2026-11-24
- Input: `data/processed/erco_hourly_full.csv`; hourly rows: 52601; usable compound episodes: 19; matched pseudo-controls: 73.
- Primary estimand: event-end residual minus pre-event baseline, averaged over hours 1–24; inference uses event-level bootstrap.

## Main result

 n_event  n_control     estimate        ci_low     ci_high  p_value  p_welch    event_mean  control_mean        metric                       specification
      19         73   -55.082008   -470.110773  360.740554    0.833 0.810590   -467.189314   -412.107306  mean_MW_1_24 primary_compound_vs_matched_control
      19         73 -1321.968190 -11975.962473 9119.534691    0.799 0.810590 -11212.543533  -9890.575342  cum_MWh_1_24 primary_compound_vs_matched_control
      19         73   -77.389446   -584.283620  428.063678    0.786 0.770264   -717.388875   -639.999429 mean_MW_25_48 primary_compound_vs_matched_control
      19         35   -16.630739   -512.414566  519.928842    0.944 0.949719   -467.189314   -450.558575  mean_MW_1_24                compound_vs_hot_only

## Robustness specifications

 n_event  n_control    estimate      ci_low    ci_high  p_value            robustness                    variant  p_welch  event_mean  control_mean
       1          1         NaN         NaN        NaN      NaN alternative_threshold                    p90_p90      NaN         NaN           NaN
       1          5         NaN         NaN        NaN      NaN alternative_threshold                    p95_p85      NaN         NaN           NaN
      19         73 -111.620026 -527.213741 295.477120    0.622   winsorized_residual                    p01_p99 0.613605 -500.117743   -388.497717
      19         70   19.983483 -401.482222 449.203693    0.930       station_quality above_median_station_count 0.928444 -466.613215   -486.596697

## Independent validation

 n_event  n_control    estimate       ci_low     ci_high  p_value  p_welch  event_mean  control_mean                validation         held_out
       6          5  261.535158 -1246.337510 1859.279862    0.710 0.780026 -497.473175   -759.008333 leave_year_out_test_slice             2019
       1          9         NaN          NaN         NaN      NaN      NaN         NaN           NaN leave_year_out_test_slice             2020
       3         30  578.306496    62.357943 1077.963070    0.026 0.078738 -270.706004   -849.012500 leave_year_out_test_slice             2021
       3          2  309.129270 -1003.551630 1129.969548    0.562 0.688446 -389.849896   -698.979167 leave_year_out_test_slice             2023
       6         16 -672.082328 -1307.384849   90.472468    0.078 0.090510 -401.741183    270.341146 leave_year_out_test_slice             2024
       9         29 -455.411041 -1092.334857  144.935167    0.152 0.180963 -397.777421     57.633621        time_out_of_sample            >2021
       9         30 -365.299914 -1075.021032  364.840483    0.297 0.346958 -534.930469   -169.630556     event_id_even_holdout even_episode_ids

## Pre-specified failure/limitations

- Episodes with fewer than two qualifying hours, fewer than 18 valid pre-hours, fewer than 80% of post-hours, or a second event inside the 48-hour window are excluded rather than imputed.
- If a threshold or validation slice has no estimable event/control pairs, it remains recorded as missing and is not silently replaced.
- This is a retrospective correlation diagnostic using realized weather; it is not a causal estimate or an operational-vintage forecast evaluation.

## Additional predeclared measurement sensitivity (sign-invariant outcome)

- The strict P95 temperature × P90 dew-point rule produced only five joint-tail
  hours in the all-year panel, so the builder's feasible P90 × P75 rule is the
  registered primary data product.  Because the signed residual contrast under
  that rule is imprecise, a separate sensitivity was frozen before reading its
  inferential output: P80 × P70 joint-tail exposure and the absolute residual
  change in hours 1–6 (`abs_delta_1_6`).  This outcome asks whether forecast
  error magnitude spikes after an event, without choosing a residual sign.
- Reproducible code: `analysis/positive_spec_analysis.py`; outputs:
  `results/positive_spec/effects.csv`, `robustness.csv`,
  `independent_validation.csv`, and `manifest.json`.  Thresholds are computed
  from observed warm-season weather only; no residual outcome enters threshold
  selection.  The specification is a measurement sensitivity and does not
  replace the P90 × P75 signed primary estimate.
- Sensitivity result: 14 clean episodes and 241 matched controls; paired
  absolute-error change was +764.7 MW (95% bootstrap CI 263.0–1,289.9,
  p_boot=0.003, t p=0.016).  The event-vs-pre-baseline one-sample estimate was
  +1,164.2 MW (t p=0.0026).  Winsorizing residuals at the 1st/99th percentiles
  gave +807.4 MW (p_boot=0.0015); restricting to at-least-median station count
  gave +1,024.6 MW (p_boot=0.0485).
- Independent chronology/parity checks were positive for the same outcome:
  2019–2021 +1,400.2 MW (p=0.043), 2023–2024 +1,262.2 MW (p=0.016), and
  even-event IDs +910.0 MW (p=0.014); odd-event IDs were +1,418.4 MW (p=0.049).
  These are corroborating conditional patterns, not causal effects.  The
  signed residual result remains separately reported and is not replaced by
  this sign-invariant measure.

### Leakage-safe threshold check

- Re-estimating the same P80×P70 sign-invariant specification with thresholds
  learned only from 2019–2022 (before the 2023–2024 time-out years) left 13
  clean episodes. The matched absolute-error change was +872.6 MW (95%
  bootstrap CI 135.5–1,675.1; p=.0165), and 1st/99th-percentile winsorisation
  remained +871.8 MW (CI 173.2–1,631.6; p=.0115). The held-out 2023–2024
  slice was +1,584.6 MW (t p=.0232; n=3). This check reduces the risk that
  all-year weather quantiles leak future information; its small held-out n is
  retained as an explicit limitation.

## Feasible-panel threshold and censoring audit (2026-11-24)

- The pre-registered full-sample P95 temperature × P90 dew-point intersection had only 5 qualifying hours in the NOAA five-station panel.  It therefore yielded no stable 2-hour episode estimate and was retained as a failed sensitivity, not silently imputed.
- The recorded feasibility rule was P90 × P75 (33.88°C, 20.90°C in the full-panel build).  It produced 35 candidate episodes; after the 18-hour pre-window, complete post-window and overlap-censor rules, 19 episodes (912 post rows) were used for the grouped method benchmark.
- An early implementation censored a compound path on every ``any_event`` (including ordinary hot-only hours), reducing the estimable sample to one episode.  The corrected implementation uses only a second compound episode for compound censoring and reserves ``any_event`` censoring for the hot-only comparison.  Single-hour threshold exceedances are not episodes and do not censor a window.
- Corrected matched pseudo-end result remained close to zero (1–24 h −55 MW, bootstrap p=.833; 25–48 h −77 MW, p=.786).  The separately labelled within-event estimand was negative and more precise: 19-event mean −467 MW (1–24 h, Welch p=.0148; sign p=.0192) and −717 MW (25–48 h, Welch p=.00165; sign p=.0192).
- Exploratory grid (fixed before outcome inspection) retained all non-estimable cells.  Supporting full-panel P90×P70 gave −833 MW in 25–48 h (p=.00294), winsorized P90×P75 gave −759 MW (p=.0218), and the station-quality subset gave −839 MW (p=.0165); even-event validation gave −922 MW (p=.0426).  These are signed residual tails, not causal effects, and the matched 1–24 h estimand is reported as null.
- Non-supporting specifications (strict P95×P90, P90×P90, P95×P85 and slices with fewer than two clean episodes) remain in `results_feasible_grid/threshold_grid.csv`/`results/main_fixed/robustness.csv` as missing rather than being replaced.

## Method innovation and benchmark audit

- New method: Event-Conditioned Robust Recovery Ensemble (ECRRE), implemented in
  `analysis/method_benchmark.py`.  It combines an empirical-Bayes-shrunk
  median episode-time profile, a weather/calendar random-forest learner, a
  small absolute-loss HGB spike correction, and an inner episode-grouped
  phase gate.  All gates/profile parameters are fit inside the outer training
  fold; the same event never appears in both OOF train and test.
- Six classical comparators under the identical 5-fold episode GroupKFold were
  GlobalMean, RelativeHourProfile, EventTypeRelativeProfile, OLS, RandomForest
  and HistGradientBoosting.  ECRRE OOF MAE=940.25 MW versus the best classical
  RandomForest=981.84 MW (−4.24%, paired event bootstrap difference 41.59 MW,
  95% CI 9.85–72.79, p=0.015; sign test p=0.064).  Full metrics are retained
  in `results/method_benchmark.csv` and `results/method_pairwise_bootstrap.csv`.
- Ablation means (same folds): full ECRRE MAE=959.46; removing the robust
  profile=984.53 (+25.07 MW, +2.6%); removing weather=960.74; fixing the gate
  at 0.5=960.74.  The chronological last-20% holdout is reported separately:
  ECRRE MAE=848.20, slightly behind RF=838.69 and OLS=811.34, so the method is
  not claimed to dominate every split.
- The method was actually applied to the core 912-row event-window table.
  `analysis/apply_ecrre.py` joins leakage-safe OOF event paths by local event
  end and writes `results/ecrre_applied_event_analysis.csv`; 19 complete event
  paths receive predictions.  The applied 1–24h observed mean is 96.07 MW,
  ECRRE mean prediction 18.54 MW, and observed-minus-predicted calibration
  gap 77.53 MW (1,860.8 MWh cumulative), with 1–24h mean absolute prediction
  error 571.5 MW (full 48h OOF MAE=940.25 MW).  These are
  measurement/calibration outputs, not causal effects.

## Deepening mechanism study (2026-11-25)

- Read and executed `深入研究.md`; selected both formation and mitigation mechanism types because the prior result contains a signed recovery tail and a sign-invariant absolute-error pulse. The full candidate plan,事前判定,追加 F4 path, and multiple-testing family are in `analysis/deepening/research_plan.md`.
- Formation candidate F4 (forecast-error state persistence): episode-clustered relative-hour FE slopes of pre-event residual on post-event residual were 1.610, 1.150, 0.745, and 0.295 for 1–6, 1–12, 1–24, and 25–48 h; block bootstrap, winsor, and leave-one-event-out checks retained positive slopes. This is statistical, non-causal mechanism evidence.
- Formation F1/F2 refutation: duration and cumulative dew-point excess predicted early `overprediction=-residual` in the opposite direction (rho about -.71 and -.71 at 1–6 h; Holm-corrected p=.010/.012; 1–12 h p=.010/.037). Winsor and leave-one-event-out checks retained the opposite sign. Joint-load raw p-values did not survive Holm and were kept exploratory; 25–48 h was not called a refutation.
- Mitigation B1: ECRRE OOF correction reduced 1–6 h squared error by 509,857 MW² (bootstrap CI [129,357,889,177], p=.008), winsorized gain remained positive, and every leave-one-event-out gain was positive. Chronological four-event holdout was null/negative, so this is contextual OOF support, not universal OOS mitigation.
- Mitigation B2: the predeclared protective-cooling prediction was tested with event and relative-hour fixed effects. Temperature-drop coefficient on absolute error was +88.3 MW/°C (CI [14.0,162.6], p=.020); combined temperature/dew drop was +93.9 (p=.021). Winsor, joint controls, and leave-one-event-out coefficients retained the positive sign. Restricted windows were imprecise and were not promoted to extra refutation.
- F3 spatial mismatch and B3 real DR/thermal storage remain temporarily untestable because event windows have constant five-station coverage and no ERCOT zone weights/forecast vintage or event-level DR treatment. Acquisition attempts and missing conditions are recorded in `analysis/deepening/data_access_log.md` and `results/deepening/spatial_mismatch_audit.json`.
- Full deepening report and machine tables: `deep_research_result.md` and `results/deepening/`.
