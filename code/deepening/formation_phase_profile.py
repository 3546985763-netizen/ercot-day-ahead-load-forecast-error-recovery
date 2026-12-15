#!/usr/bin/env python3
"""Event-level phase-decay audit for the post-termination error pulse."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/reproduced/mechanisms"
OUT.mkdir(parents=True, exist_ok=True)
PHASES = [("1_6", 1, 6), ("7_12", 7, 12), ("13_24", 13, 24), ("25_48", 25, 48)]


def phase_table(w: pd.DataFrame, winsor: bool = False) -> pd.DataFrame:
    x = w.copy()
    x["h"] = pd.to_numeric(x["event_time_since_end"], errors="coerce")
    x["r"] = pd.to_numeric(x["residual"], errors="coerce")
    if winsor:
        lo, hi = x.r.quantile([.01, .99])
        x["r"] = x.r.clip(lo, hi)
    rows = []
    for eid, g in x.groupby("event_id"):
        z = {"event_id": eid}
        for name, lo, hi in PHASES:
            z[name] = float(g.loc[g.h.between(lo, hi), "r"].abs().mean())
        rows.append(z)
    return pd.DataFrame(rows)


def stat_row(d: pd.Series, contrast: str, check: str) -> dict:
    z = d.dropna().to_numpy(float)
    if len(z) < 2:
        return {"contrast": contrast, "check": check, "n_events": len(z), "estimate_mw": np.nan}
    rng = np.random.default_rng(20261125 + len(contrast) + len(check))
    boot = np.array([rng.choice(z, len(z), replace=True).mean() for _ in range(10000)])
    ci = np.quantile(boot, [.025, .975])
    return {"contrast": contrast, "check": check, "n_events": int(len(z)),
            "estimate_mw": float(z.mean()), "ci_low": float(ci[0]), "ci_high": float(ci[1]),
            "p_boot": float(2 * min(np.mean(boot <= 0), np.mean(boot >= 0))),
            "p_t": float(stats.ttest_1samp(z, 0).pvalue),
            "p_wilcoxon": float(stats.wilcoxon(z).pvalue),
            "p_sign": float(stats.binomtest(int((z > 0).sum()), len(z), .5).pvalue)}


def main() -> None:
    w = pd.read_csv(ROOT / "data/processed/erco_event_hourly_feasible.csv")
    base = phase_table(w)
    win = phase_table(w, winsor=True)
    rows = []
    for later in ["7_12", "13_24", "25_48"]:
        rows.append(stat_row(base["1_6"] - base[later], f"1_6_minus_{later}", "raw"))
        rows.append(stat_row(win["1_6"] - win[later], f"1_6_minus_{later}", "winsor_1_99"))
        vals = []
        for eid in base.event_id:
            keep = base.event_id.ne(eid)
            vals.append(float((base.loc[keep, "1_6"] - base.loc[keep, later]).mean()))
        rows.append({"contrast": f"1_6_minus_{later}", "check": "leave_one_event_out_mean_range",
                     "n_events": len(vals), "estimate_mw": float((base["1_6"] - base[later]).mean()),
                     "ci_low": float(np.min(vals)), "ci_high": float(np.max(vals))})
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "formation_phase_profile.csv", index=False)
    manifest = {"n_events": int(len(base)), "phases": [x[0] for x in PHASES],
                "file": "results/deepening/formation_phase_profile.csv"}
    (OUT / "formation_phase_profile_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
