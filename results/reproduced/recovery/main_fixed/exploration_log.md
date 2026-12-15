# Analysis exploration log

- Run date: 2026-12-01
- Input: `data/processed/erco_hourly_full.csv`; hourly rows: 52601; usable compound episodes: 19; matched pseudo-controls: 73.
- Primary estimand: event-end residual minus pre-event baseline, averaged over hours 1–24; inference uses event-level bootstrap.

## Main result

 n_event  n_control      estimate        ci_low      ci_high  p_value  p_welch    event_mean  control_mean        metric                       specification
      19       73.0    -55.082008   -470.110773   360.740554    0.833 0.810590   -467.189314   -412.107306  mean_MW_1_24 primary_compound_vs_matched_control
      19        NaN   -467.189314   -783.403224  -124.301334    0.005 0.014777   -467.189314      0.000000  mean_MW_1_24      compound_vs_pre_event_baseline
      19       73.0  -1321.968190 -12137.244906  8513.809694    0.770 0.810590 -11212.543533  -9890.575342  cum_MWh_1_24 primary_compound_vs_matched_control
      19        NaN -11212.543533 -18725.145305 -3584.580211    0.005 0.014777 -11212.543533      0.000000  cum_MWh_1_24      compound_vs_pre_event_baseline
      19       73.0    -77.389446   -595.393847   423.735089    0.794 0.770264   -717.388875   -639.999429 mean_MW_25_48 primary_compound_vs_matched_control
      19        NaN   -717.388875  -1100.337274  -332.721422    0.000 0.001649   -717.388875      0.000000 mean_MW_25_48      compound_vs_pre_event_baseline
      19       35.0    -16.630739   -531.006571   482.440044    0.941 0.949719   -467.189314   -450.558575  mean_MW_1_24                compound_vs_hot_only

## Robustness specifications

 n_event  n_control    estimate      ci_low     ci_high  p_value                  robustness                      variant  p_welch  event_mean  control_mean
       1        1.0         NaN         NaN         NaN      NaN       alternative_threshold                      p90_p90      NaN         NaN           NaN
       1        NaN -740.896930         NaN         NaN      NaN event_vs_pre_event_baseline                      p90_p90      NaN         NaN           NaN
       1        5.0         NaN         NaN         NaN      NaN       alternative_threshold                      p95_p85      NaN         NaN           NaN
       1        NaN -482.159091         NaN         NaN      NaN event_vs_pre_event_baseline                      p95_p85      NaN         NaN           NaN
      19       73.0 -111.620026 -525.137077  328.891991    0.594         winsorized_residual                      p01_p99 0.613605 -500.117743   -388.497717
      19        NaN -500.117743 -826.190824 -181.827388    0.000 event_vs_pre_event_baseline  winsorized_residual_p01_p99 0.006806 -500.117743      0.000000
      19       70.0   19.983483 -389.431966  429.420611    0.889             station_quality   above_median_station_count 0.928444 -466.613215   -486.596697
      19        NaN -466.613215 -790.154034 -130.979689    0.010 event_vs_pre_event_baseline station_quality_above_median 0.014846 -466.613215      0.000000

## Independent validation

 n_event  n_control     estimate       ci_low     ci_high  p_value  p_welch   event_mean  control_mean                validation         held_out           metric
       6        5.0   261.535158 -1363.809803 1865.769361    0.766 0.780026  -497.473175   -759.008333 leave_year_out_test_slice             2019              NaN
       1        9.0          NaN          NaN         NaN      NaN      NaN          NaN           NaN leave_year_out_test_slice             2020              NaN
       3       30.0   578.306496    68.317572 1079.622964    0.022 0.078738  -270.706004   -849.012500 leave_year_out_test_slice             2021              NaN
       3        2.0   309.129270 -1003.551630 1129.969548    0.496 0.688446  -389.849896   -698.979167 leave_year_out_test_slice             2023              NaN
       6       16.0  -672.082328 -1341.278093    3.505988    0.056 0.090510  -401.741183    270.341146 leave_year_out_test_slice             2024              NaN
       6        NaN  -247.119008 -1033.226555  342.880337    0.450 0.550849  -247.119008      0.000000 event_baseline_year_slice             2019 delta_mean_25_48
       1        NaN  -770.351449          NaN         NaN      NaN      NaN          NaN           NaN event_baseline_year_slice             2020 delta_mean_25_48
       3        NaN  -494.844893  -905.373188  256.445652    0.082 0.318929  -494.844893      0.000000 event_baseline_year_slice             2021 delta_mean_25_48
       3        NaN  -627.863785 -1211.114130 -285.863095    0.000 0.165437  -627.863785      0.000000 event_baseline_year_slice             2023 delta_mean_25_48
       6        NaN -1334.866183 -1918.041046 -775.249414    0.000 0.009699 -1334.866183      0.000000 event_baseline_year_slice             2024 delta_mean_25_48
       9       29.0  -455.411041 -1115.272077  159.495548    0.129 0.180963  -397.777421     57.633621        time_out_of_sample            >2021              NaN
       9       30.0  -365.299914 -1077.506127  314.879643    0.321 0.346958  -534.930469   -169.630556     event_id_even_holdout even_episode_ids              NaN

## Pre-specified failure/limitations

- Episodes with fewer than two qualifying hours, fewer than 18 valid pre-hours, fewer than 80% of post-hours, or a second event inside the 48-hour window are excluded rather than imputed.
- If a threshold or validation slice has no estimable event/control pairs, it remains recorded as missing and is not silently replaced.
- This is a retrospective correlation diagnostic using realized weather; it is not a causal estimate or an operational-vintage forecast evaluation.
