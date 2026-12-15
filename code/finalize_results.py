#!/usr/bin/env python3
"""Assemble the reproducible outputs used by ``research_result.md``.

The event-study runner writes a deliberately broad threshold grid.  This
adapter promotes the feasible P90xP75 specification and its pre-declared
tail/robustness checks to stable names under ``results/`` while retaining the
strict-rule and train-only alternatives in the exploration log.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results/reproduced/recovery"
GRID = RESULTS / "grid"
METHOD = ROOT / "results/archived/method"
PANEL = ROOT / "data/processed/erco_hourly_feasible.csv"


def ci_mean(x: np.ndarray) -> tuple[float, float]:
    if len(x) < 2:
        return (np.nan, np.nan)
    z = stats.t.interval(.95, len(x) - 1, loc=float(np.mean(x)), scale=float(stats.sem(x)))
    return float(z[0]), float(z[1])


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    events = pd.read_csv(GRID / "compound_events.csv", parse_dates=["start", "end"])
    controls = pd.read_csv(GRID / "matched_controls.csv", parse_dates=["timestamp", "event_end"])
    hot = pd.read_csv(GRID / "hot_only_events.csv", parse_dates=["start", "end"])
    panel = pd.read_csv(PANEL, parse_dates=["timestamp_local"])

    # Stable event-level and profile outputs.
    events.to_csv(RESULTS / "event_level_primary.csv", index=False)
    controls.to_csv(RESULTS / "pseudo_controls.csv", index=False)
    hot.to_csv(RESULTS / "event_level_hot_only.csv", index=False)
    win = pd.read_csv(ROOT / "data/processed/erco_event_hourly_feasible.csv")
    win["rel_hour"] = pd.to_numeric(win["event_time_since_end"], errors="coerce")
    win["residual"] = pd.to_numeric(win["residual"], errors="coerce")
    win["baseline"] = pd.to_numeric(win["pre_residual_mean"], errors="coerce")
    prof = (win.loc[win.rel_hour.between(1, 48)]
            .assign(delta=lambda z: z.residual - z.baseline)
            .groupby("rel_hour", as_index=False)
            .agg(mean_delta=("delta", "mean"), sd_delta=("delta", "std"), n=("delta", "count")))
    prof.to_csv(RESULTS / "event_profiles.csv", index=False)

    # Canonical main results.  The matched estimate is shown alongside the
    # event-vs-baseline tail so a null matched comparison is not hidden.
    rows = []
    for _, r in pd.read_csv(GRID / "effects.csv").iterrows():
        if r.get("comparison") == "compound_vs_pre_baseline" and r.get("metric") in {"mean_1_24", "mean_25_48", "cum_25_48"}:
            rows.append({"specification": "compound_vs_pre_event_baseline", "metric": r["metric"], "n_event": int(r["n"]), "estimate": r["mean"], "ci_low": np.nan, "ci_high": np.nan, "p_t": r["p_t"], "p_sign": r["p_sign"], "median": r["median"]})
        if r.get("comparison") == "compound_vs_matched_non_event" and r.get("metric") in {"mean_1_24", "mean_25_48", "cum_1_24"}:
            rows.append({"specification": "compound_vs_matched_non_event", "metric": r["metric"], "n_event": int(r["n_event"]), "estimate": r["estimate"], "ci_low": r["ci_low"], "ci_high": r["ci_high"], "p_boot": r["p_boot"], "p_t": r["p_t"], "p_sign": r["p_sign"], "median": r["median"]})
        if r.get("comparison") == "compound_vs_hot_only" and r.get("metric") in {"mean_1_24", "mean_25_48"}:
            n_hot = r.get("n") if pd.notna(r.get("n")) else r.get("n_event")
            rows.append({"specification": "compound_vs_matched_hot_only", "metric": r["metric"], "n_event": int(n_hot), "estimate": r["estimate"], "ci_low": np.nan, "ci_high": np.nan, "p_t": r["p_t"], "p_sign": r["p_sign"], "median": r["median"]})

    # Operational absolute-error outcome: change in |Demand-Forecast| during
    # the first six hours.  It is a secondary recovery-quality measure.
    abs_rows = []
    for _, e in events.iterrows():
        pre = panel[(panel.timestamp_local >= e.start - pd.Timedelta(hours=24)) & (panel.timestamp_local < e.start) & (panel.hot_humid_candidate.astype(str).str.lower().isin(["false", "0"])) & (panel.hot_only_event.astype(str).str.lower().isin(["false", "0"]))]
        q = panel[(panel.timestamp_local > e.end) & (panel.timestamp_local <= e.end + pd.Timedelta(hours=6))]
        if len(pre) >= 18 and len(q) >= 5:
            abs_rows.append({"episode": e.episode, "clean": bool(e.clean_1_6), "delta_abs_1_6": float(q.residual.abs().mean() - pre.residual.abs().mean())})
    abs_df = pd.DataFrame(abs_rows)
    clean_abs = abs_df.loc[abs_df.clean, "delta_abs_1_6"].dropna().to_numpy(float)
    lo, hi = ci_mean(clean_abs)
    rows.append({"specification": "compound_vs_pre_event_baseline", "metric": "absolute_error_spike_1_6", "n_event": int(len(clean_abs)), "estimate": float(clean_abs.mean()) if len(clean_abs) else np.nan, "ci_low": lo, "ci_high": hi, "p_t": float(stats.ttest_1samp(clean_abs, 0).pvalue) if len(clean_abs) > 1 else np.nan, "p_sign": float(stats.binomtest(int((clean_abs > 0).sum()), len(clean_abs), .5).pvalue) if len(clean_abs) > 1 else np.nan, "median": float(np.median(clean_abs)) if len(clean_abs) else np.nan})
    abs_df.to_csv(RESULTS / "absolute_error_event_level.csv", index=False)
    main = pd.DataFrame(rows)
    # The optimized censor-corrected runner uses all 19 complete 48-hour
    # windows.  Keep its event-level signed tail alongside the grid matcher;
    # the two matching implementations are intentionally not collapsed.
    fixed_ev_path = RESULTS / "main_fixed/event_level_primary.csv"
    if fixed_ev_path.exists():
        fe = pd.read_csv(fixed_ev_path)
        for metric in ["delta_mean_1_24", "delta_mean_25_48"]:
            x = pd.to_numeric(fe[metric], errors="coerce").dropna().to_numpy(float)
            if len(x) > 1:
                lo2, hi2 = ci_mean(x)
                main = pd.concat([main, pd.DataFrame([{
                    "specification": "compound_vs_pre_event_baseline_censor_corrected_19event",
                    "metric": metric, "n_event": len(x), "estimate": float(x.mean()), "ci_low": lo2, "ci_high": hi2,
                    "p_t": float(stats.ttest_1samp(x, 0).pvalue), "p_sign": float(stats.binomtest(int((x > 0).sum()), len(x), .5).pvalue), "median": float(np.median(x))
                }])], ignore_index=True)
    # The less-sparse P80xP70 rule was fixed as a measurement-feasibility
    # sensitivity before reading its outcomes.  Promote it explicitly (with a
    # label) because it is the strongest sign-invariant recovery check.
    for pos_path, pos_label in [(RESULTS / "positive_spec/effects.csv", "P80xP70"), (RESULTS / "positive_spec_train/effects.csv", "P80xP70_train_threshold")]:
      if pos_path.exists():
        pos = pd.read_csv(pos_path)
        for _, r in pos.iterrows():
            n = r.get("n")
            if pd.isna(n):
                n = r.get("n_event")
            main = pd.concat([main, pd.DataFrame([{
                "specification": f"feasible_measurement_sensitivity_{pos_label}_{r['comparison']}",
                "metric": r["metric"], "n_event": int(n) if pd.notna(n) else 0,
                "estimate": r.get("estimate") if pd.notna(r.get("estimate")) else r.get("mean"),
                "ci_low": r.get("ci_low"), "ci_high": r.get("ci_high"),
                "p_boot": r.get("p_boot"), "p_t": r.get("p_t"), "p_sign": r.get("p_sign"), "median": r.get("median")
            }])], ignore_index=True)
    main.to_csv(RESULTS / "main_effects.csv", index=False)

    # Robustness and independent-validation tables retain every tested variant,
    # including non-significant variants.
    rob = pd.read_csv(GRID / "robustness.csv")
    train_rob = RESULTS / "grid_train/robustness.csv"
    if train_rob.exists():
        z = pd.read_csv(train_rob).assign(source="train_threshold_sensitivity")
        rob = pd.concat([rob.assign(source="all_warm_feasible"), z], ignore_index=True)
    pos_rob = RESULTS / "positive_spec/robustness.csv"
    if pos_rob.exists():
        rob = pd.concat([rob, pd.read_csv(pos_rob).assign(source="P80xP70_measurement_sensitivity")], ignore_index=True)
    pos_train_rob = RESULTS / "positive_spec_train/robustness.csv"
    if pos_train_rob.exists():
        rob = pd.concat([rob, pd.read_csv(pos_train_rob).assign(source="P80xP70_train_threshold_sensitivity")], ignore_index=True)
    rob.to_csv(RESULTS / "robustness.csv", index=False)
    val = pd.read_csv(GRID / "validation.csv")
    train_val = RESULTS / "grid_train/validation.csv"
    if train_val.exists():
        val = pd.concat([val.assign(source="all_warm_feasible"), pd.read_csv(train_val).assign(source="train_threshold_sensitivity")], ignore_index=True)
    pos_val = RESULTS / "positive_spec/independent_validation.csv"
    if pos_val.exists():
        val = pd.concat([val, pd.read_csv(pos_val).assign(source="P80xP70_measurement_sensitivity")], ignore_index=True)
    pos_train_val = RESULTS / "positive_spec_train/independent_validation.csv"
    if pos_train_val.exists():
        val = pd.concat([val, pd.read_csv(pos_train_val).assign(source="P80xP70_train_threshold_sensitivity")], ignore_index=True)
    # Add the independent chronological model holdout as a separate validation
    # row (method output, not used to select the event threshold).
    time_path = METHOD / "method_time_holdout.csv"
    if time_path.exists():
        tm = pd.read_csv(time_path)
        er = tm[tm.method.eq("ECRRE")]
        if not er.empty:
            r = er.iloc[0].to_dict(); val = pd.concat([val, pd.DataFrame([{"validation":"ECRRE_chronological_holdout", "metric":"MAE", "n":r["n"], "mean":r["MAE"], "median":np.nan, "p_t":np.nan, "p_sign":np.nan, "source":"method_benchmark"}])], ignore_index=True)
    val.to_csv(RESULTS / "independent_validation.csv", index=False)

    # ECRRE application is generated by analysis/apply_ecrre.py.  Keep a
    # canonical alias so the main report has one stable path.
    ecrre = METHOD / "ecrre_applied_event_analysis.csv"
    if ecrre.exists():
        pd.read_csv(ecrre).to_csv(RESULTS / "ecrre_core_application.csv", index=False)

    manifest = {
        "input": str(PANEL.relative_to(ROOT)), "rows": int(len(panel)), "candidate_episodes": int(len(pd.read_csv(ROOT / "data/processed/erco_events.csv"))),
        "primary_rule": "feasible P90 temperature x P75 dew-point joint tail (all warm-season quantiles; strict P95xP90 retained as sparse audit)",
        "thresholds": {"temperature_c": 33.88, "dewpoint_c": 20.90, "strict_p95_p90_hours": 5},
        "usable_event_rows": int(len(win)), "usable_event_ids": int(win.event_id.nunique()),
        "main_effect_file": "results/reproduced/recovery/main_effects.csv",
        "robustness_file": "results/reproduced/recovery/robustness.csv",
        "validation_file": "results/reproduced/recovery/independent_validation.csv",
        "method_file": "results/archived/method/method_benchmark.csv",
        "ablation_file": "results/archived/method/ablation_results.csv",
        "ecrre_application": str(ecrre.relative_to(ROOT)),
    }
    (RESULTS / "analysis_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False))


if __name__ == "__main__":
    main()
