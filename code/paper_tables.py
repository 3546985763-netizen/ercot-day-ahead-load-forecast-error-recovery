"""Generate CSVs for the manuscript tables from rerun and archived results."""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from main_analysis import bootstrap_diff

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "results/archived"
RUN = ROOT / "results/reproduced"
TABLES = RUN / "tables"


def select_row(frame, **keys):
    for field, value in keys.items():
        frame = frame.loc[frame[field].eq(value)]
    if len(frame) != 1:
        raise ValueError(f"Expected one row for {keys}, got {len(frame)}")
    return frame.iloc[0]


def table_s3(recovery):
    fixed = recovery / "main_fixed"
    events = pd.read_csv(fixed / "event_level_primary.csv")
    controls = pd.read_csv(fixed / "pseudo_controls.csv")
    hot = pd.read_csv(fixed / "event_level_hot_only.csv")
    alternative = pd.read_csv(recovery / "positive_spec/effects.csv")
    rows = []
    # Replay the original matched-only RNG call order. The later general runner
    # interleaves one-sample draws, which changes the second and third intervals.
    rng = np.random.default_rng(20261124)
    for metric, unit in (("delta_mean_1_24", "MW"), ("delta_cum_1_24", "MWh"),
                         ("delta_mean_25_48", "MW")):
        r = bootstrap_diff(events, controls, metric, rng=rng)
        rows.append(dict(metric=metric, comparison="P90/P75 matched", unit=unit,
                         n=r["n_event"], controls=r["n_control"], estimate=r["estimate"],
                         ci_low=r["ci_low"], ci_high=r["ci_high"], p=r["p_value"],
                         p_method="bootstrap"))
    hot_comparison = bootstrap_diff(events, hot, "delta_mean_1_24", rng=rng)
    pd.DataFrame([hot_comparison]).to_csv(TABLES / "signed_hot_only_comparison.csv", index=False)
    for metric in ("delta_mean_1_24", "delta_mean_25_48"):
        values = events[metric].dropna().to_numpy()
        lo, hi = stats.t.interval(.95, len(values)-1, loc=values.mean(), scale=stats.sem(values))
        rows.append(dict(metric=metric, comparison="P90/P75 pre-event", unit="MW",
                         n=len(values), estimate=values.mean(), ci_low=lo, ci_high=hi,
                         p=stats.ttest_1samp(values, 0).pvalue, p_method="t"))
    for comparison, source in (("matched_non_event", "matched"), ("pre_baseline", "pre-event")):
        r = select_row(alternative, comparison=f"compound_vs_{comparison}", metric="abs_delta_1_6")
        rows.append(dict(metric="abs_delta_1_6", comparison=f"P80/P70 {source}", unit="MW",
                         n=r.n, estimate=r.estimate if source == "matched" else r["mean"],
                         ci_low=r.ci_low, ci_high=r.ci_high,
                         p=r.p_boot if source == "matched" else r.p_t,
                         p_method="bootstrap" if source == "matched" else "t"))
    return pd.DataFrame(rows)


def table_s4(recovery):
    table = pd.read_csv(recovery / "positive_spec/robustness.csv")
    rows = table[["variant", "n", "estimate", "ci_low", "ci_high", "p_boot"]].rename(
        columns={"variant": "specification", "p_boot": "p"}).assign(p_method="bootstrap")
    slices = []
    for scope, folder in (("all", "positive_spec"), ("train", "positive_spec_train")):
        val = pd.read_csv(recovery / folder / "independent_validation.csv").query("metric == 'abs_delta_1_6'")
        sl = val[["validation", "n", "mean", "p_t"]].rename(
            columns={"validation": "specification", "mean": "estimate", "p_t": "p"})
        slices.append(sl.assign(specification=scope + ":" + sl.specification, p_method="t"))
    return pd.concat([rows, *slices], ignore_index=True)


def table_s5(mechanisms):
    main = pd.read_csv(mechanisms / "formation_persistence_main.csv")
    r = pd.read_csv(mechanisms / "formation_persistence_robustness.csv").query("window == '1_6'")
    t = pd.read_csv(mechanisms / "formation_persistence_time_validation.csv")
    return pd.concat([
        main.rename(columns={"window": "analysis", "beta_baseline_residual": "estimate"}),
        r.rename(columns={"check": "analysis"}),
        t.rename(columns={"slice": "analysis", "beta": "estimate"}),
    ], ignore_index=True)[["analysis", "n_events", "estimate", "ci_low", "ci_high", "p_cluster"]]


def table_s7():
    w = pd.read_csv(RUN / "data/erco_event_hourly.csv")
    coverage = w.groupby("event_id").agg(hours=("rel_hour", "size"),
                                         min_stations=("station_count", "min"),
                                         max_stations=("station_count", "max"))
    coverage.to_csv(TABLES / "S7_by_event.csv")
    complete = coverage.loc[coverage.hours.eq(48)]
    return pd.DataFrame([dict(complete_events=len(complete), post_event_hours=int(complete.hours.sum()),
                              min_stations=int(complete.min_stations.min()),
                              max_stations=int(complete.max_stations.max()),
                              five_station_window_fraction=float(complete.min_stations.eq(5).mean()))])


def main():
    TABLES.mkdir(parents=True, exist_ok=True)
    method = ARCHIVE / "method"
    mechanisms = RUN / "mechanisms"
    recovery = RUN / "recovery"
    benchmarks = pd.read_csv(method / "method_benchmark.csv")
    pairwise = pd.read_csv(method / "method_pairwise_bootstrap.csv")
    holdout = pd.read_csv(method / "method_time_holdout.csv")
    ablation = pd.read_csv(method / "ablation_pooled_from_saved_folds.csv")
    persistence = table_s5(mechanisms)
    thermal = pd.read_csv(mechanisms / "thermal_memory_refutation_main.csv").query(
        "exposure in ['duration_h', 'moisture_load_degree_h', 'joint_heat_moisture_load']")
    gains = pd.read_csv(mechanisms / "mitigation_ecrre.csv")
    gains_holdout = pd.read_csv(ARCHIVE / "mechanisms/mitigation_ecrre_chronological.csv")
    phase = pd.read_csv(ARCHIVE / "mechanisms/ecrre_phase_comparison.csv").query("phase == '1_6'")
    cooling = pd.read_csv(mechanisms / "cooling_refutation.csv")
    leave_one = cooling.dropna(subset=["omitted_event"])
    phase_cooling = pd.read_csv(mechanisms / "cooling_event_phase_contrast.csv")
    s9_phase = phase_cooling.query("cooling_measure in ['cool_temp_3', 'cool_combined_3'] and outcome == 'delta_sq_early_minus_late'")
    combined = pd.concat([gains.query("metric in ['gain_abs', 'gain_sq']"), gains_holdout.iloc[::-1]], ignore_index=True)
    filtered = "method != 'RelativeHourProfile'"
    tables = {
        "1": benchmarks.query(filtered),
        "2": ablation,
        "3_persistence": persistence.query("analysis in ['1_6', '25_48', 'event_block_bootstrap', '1_99_percent_winsor', 'leave_one_event_out_range', '2023_2024']"),
        "3_exposure": thermal.query("window == '1_6'"),
        "4_calibration": pd.concat([gains.query("(window == '1_3' and metric == 'gain_abs') or metric == 'gain_sq_winsor_1_99'"),
                                    gains_holdout.query("metric == 'gain_abs'")]),
        "4_cooling": cooling.query("omitted_event.isna() and outcome in ['abs_residual', 'abs_residual_winsor_1_99']"),
        "S1_pairwise": pairwise.query("method_b != 'RelativeHourProfile'"),
        "S1_holdout": holdout.query(filtered),
        "S2": ablation,
        "S3": table_s3(recovery),
        "S4": table_s4(recovery),
        "S5": persistence,
        "S6": thermal,
        "S7": table_s7(),
        "S8_gains": combined,
        "S8_phase": phase.query("classic_method != 'RelativeHourProfile'"),
        "S8_tests": gains.query("window == '1_6' and metric == 'gain_abs'")[["p_t", "p_sign"]],
        "S9_regression": cooling.loc[cooling.omitted_event.isna()],
        "S9_loo": pd.DataFrame([dict(positive=int(leave_one.coefficient.gt(0).sum()),
                                     low=leave_one.coefficient.min(), high=leave_one.coefficient.max())]),
        "S9_phase": s9_phase,
    }
    for name, table in tables.items():
        table.to_csv(TABLES / f"table_{name}.csv", index=False)
    print(f"Wrote {len(tables)} table sections to results/reproduced/tables")


if __name__ == "__main__":
    main()
