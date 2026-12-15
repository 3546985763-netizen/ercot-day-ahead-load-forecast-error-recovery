#!/usr/bin/env python3
"""Chronological descriptive check for the F4 persistence path."""
from pathlib import Path
import pandas as pd
import statsmodels.formula.api as smf

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/reproduced/mechanisms"

def main():
    w = pd.read_csv(ROOT / "data/processed/erco_event_hourly_feasible.csv")
    w["year"] = pd.to_datetime(w["event_end"]).dt.year
    rows = []
    for label, mask in [("2019_2021", w.year <= 2021), ("2023_2024", w.year >= 2023)]:
        d = w.loc[mask].copy()
        d = d[d.event_time_since_end.between(1, 24)]
        m = smf.ols("residual ~ pre_residual_mean + C(event_time_since_end)", d).fit(
            cov_type="cluster", cov_kwds={"groups": d.event_id})
        ci = m.conf_int().loc["pre_residual_mean"]
        rows.append({"slice": label, "n_rows": int(len(d)), "n_events": int(d.event_id.nunique()),
                     "beta": float(m.params["pre_residual_mean"]), "ci_low": float(ci.iloc[0]),
                     "ci_high": float(ci.iloc[1]), "p_cluster": float(m.pvalues["pre_residual_mean"])})
    pd.DataFrame(rows).to_csv(OUT / "formation_persistence_time_validation.csv", index=False)
    print(pd.DataFrame(rows).to_string(index=False))

if __name__ == "__main__":
    main()
