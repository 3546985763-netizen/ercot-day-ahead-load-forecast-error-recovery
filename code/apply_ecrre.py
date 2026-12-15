#!/usr/bin/env python3
"""Apply leakage-safe ECRRE recovery predictions to the event table.

The benchmark trains/predicts by episode.  This small adapter joins its OOF
event summaries to ``erco_events.csv`` using the local event-end timestamp and
creates the model-calibrated recovery outcome used by the Idea analysis.  It
does not refit or alter any observed residual.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--predictions", type=Path, default=ROOT / "results/archived/method/ecrre_event_predictions.csv")
    ap.add_argument("--events", type=Path, default=ROOT / "data" / "processed" / "erco_events.csv")
    ap.add_argument("--out", type=Path, default=ROOT / "results/reproduced/method_application/ecrre_applied_event_analysis.csv")
    args = ap.parse_args()

    pred = pd.read_csv(args.predictions)
    ev = pd.read_csv(args.events)
    if "event_end" not in pred.columns:
        raise ValueError("ECRRE predictions must include event_end; rerun method_benchmark.py")
    pred["event_end_key"] = pd.to_datetime(pred["event_end"], errors="coerce", utc=True).dt.tz_localize(None)
    ev["event_end_key"] = pd.to_datetime(ev["event_end"], errors="coerce", utc=True).dt.tz_localize(None)
    # Keep one prediction row per event; duplicate keys indicate a malformed
    # input and are retained only after a deterministic first-row selection.
    pred = pred.sort_values(["event_end_key", "event_id"]).drop_duplicates("event_end_key", keep="first")
    out = ev.merge(pred, on="event_end_key", how="left", suffixes=("", "_ecrre"))
    out["ecrre_calibrated_mean_1_24"] = out["observed_mean_1_24"] - out["ecrre_pred_mean_1_24"]
    observed_cum_col = "post_residual_1_24_sum" if "post_residual_1_24_sum" in out.columns else "observed_cum_1_24"
    out["ecrre_calibrated_cum_1_24"] = out[observed_cum_col] - out["ecrre_pred_cum_1_24"]
    out["ecrre_prediction_abs_error_1_24"] = (
        out["observed_mean_1_24"] - out["ecrre_pred_mean_1_24"]
    ).abs()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.out, index=False)

    matched = out.loc[out["ecrre_pred_mean_1_24"].notna()].copy()
    summary = {
        "events_total": int(len(out)),
        "events_with_oof_ecrre": int(len(matched)),
        "observed_mean_1_24": float(matched["observed_mean_1_24"].mean()) if len(matched) else np.nan,
        "ecrre_pred_mean_1_24": float(matched["ecrre_pred_mean_1_24"].mean()) if len(matched) else np.nan,
        "calibrated_mean_1_24": float(matched["ecrre_calibrated_mean_1_24"].mean()) if len(matched) else np.nan,
        "calibrated_cum_1_24": float(matched["ecrre_calibrated_cum_1_24"].mean()) if len(matched) else np.nan,
        "mean_abs_prediction_error_1_24": float(matched["ecrre_prediction_abs_error_1_24"].mean()) if len(matched) else np.nan,
    }
    summary_path = args.out.with_name("ecrre_applied_event_analysis_summary.json")
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()

