## rq2_recovery_main

Event-end recovery profile. Curves show mean signed residual change relative to each event-before baseline across 48 post-event hours. Shading is the source-reported between-event SD, not a confidence interval. The compound hot–humid profile fluctuates and remains below baseline in the later window. The matched non-event and hot-only profiles are shown as reference trajectories.

## rq2_robustness_abs

Absolute-error robustness. Points show early post-event absolute-error change relative to matched non-event windows under alternative measurement specifications. Error bars are 95% bootstrap confidence intervals. The source reports five specifications with differing event counts.

## rq2_validation_abs

Warm-season-threshold slice comparison. Points show early absolute-error change relative to matched non-event windows. The source reports point estimates, event counts and t-test p values but no confidence intervals. All four slices are positive, with precision varying by slice.

## rq3_persistence_main

Forecast-error persistence. Points show the coefficient linking the event-before residual baseline to post-event residuals across reported windows. Error bars are 95% cluster-robust confidence intervals. The coefficient declines from early to late windows, consistent with attenuating state carry-over.

## rq3_persistence_validation

Chronological validation of persistence. The later 2023–2024 slice supports positive carry-over, while the 2019–2021 slice is less precise and includes zero.

## rq3_thermal_refutation

Thermal-memory candidate check. Lines show event-level Spearman correlations between exposure and post-event overprediction. Negative early correlations for duration and cumulative dew-point excess run opposite to the predicted positive gradient. No interval was reported; the source reports two-sided permutation and Holm-adjusted p values.

## rq4_calibration_main

ECRRE calibration gains. Positive values indicate lower absolute error after adding the event-conditioned prediction correction to the report forecast. Points and 95% bootstrap intervals are shown by recovery window for 19 events in the grouped out-of-sample test. Gains are concentrated in early windows. The late-window interval includes zero.

## rq4_calibration_validation

Chronological validation of calibration. The historical event-group out-of-fold estimate is positive, whereas the four-event chronological holdout is slightly negative with a wide 95% bootstrap interval. This preserves the reported boundary on time-out generalization.

## rq4_cooling_refutation

Cooling candidate check. Coefficients relate post-event cooling measures to absolute residual in the event and relative-hour fixed-effects specification. Positive coefficients indicate that larger post-event drops in temperature or combined temperature and dew point are associated with larger absolute residuals. Error bars are 95% cluster-robust confidence intervals. The source also reports 19 positive leave-one-event-out temperature-drop coefficients, with range +67.06 to +108.05 MW per °C.
