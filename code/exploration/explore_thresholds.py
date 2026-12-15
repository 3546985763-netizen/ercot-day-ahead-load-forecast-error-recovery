#!/usr/bin/env python3
"""Exploratory threshold/horizon grid (does not overwrite registered outputs)."""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
PANEL = ROOT / "data/processed/erco_hourly_feasible.csv"
OUT = ROOT / "results/reproduced/exploration/threshold_grid.csv"

def episodes(flag):
    f = np.asarray(flag, dtype=bool)
    if len(f) == 0:
        return []
    starts = np.flatnonzero(f & np.r_[True, ~f[:-1]])
    ends = np.flatnonzero(f & np.r_[~f[1:], True])
    return [(int(s), int(e)) for s, e in zip(starts, ends) if e - s + 1 >= 2]

def event_metrics(d, flag, compound, min_post=38):
    rows = []
    for eid, (s, e) in enumerate(episodes(flag)):
        start, end = d.loc[s, "timestamp_local"], d.loc[e, "timestamp_local"]
        nxt = d.loc[(d.timestamp_local > end)
                    & (d.timestamp_local <= end + pd.Timedelta(hours=48))
                    & compound, "timestamp_local"]
        censor = nxt.min() if len(nxt) else pd.NaT
        post_end = end + pd.Timedelta(hours=48) if pd.isna(censor) else censor - pd.Timedelta(hours=1)
        post = d[(d.timestamp_local > end) & (d.timestamp_local <= post_end)]
        pre = d[(d.timestamp_local < start)
                & (d.timestamp_local >= start - pd.Timedelta(hours=24))
                & ~compound]
        if len(pre) < 18 or len(post) < min_post:
            continue
        base = float(pre.residual.mean())
        row = {"eid": eid, "start": start, "end": end, "year": end.year,
               "hour": end.hour, "month": end.month, "duration": e-s+1,
               "baseline": base, "n_post": len(post),
               "temp_end": d.loc[e, "temp_c"], "dew_end": d.loc[e, "dewpoint_c"]}
        for a, b in [(1, 3), (1, 6), (1, 12), (1, 24), (25, 48)]:
            q = post[(post.timestamp_local > end + pd.Timedelta(hours=a-1))
                     & (post.timestamp_local <= end + pd.Timedelta(hours=b))]
            row[f"delta_{a}_{b}"] = float(q.residual.mean() - base)
            row[f"abs_delta_{a}_{b}"] = float(q.residual.abs().mean() - pre.residual.abs().mean())
        rows.append(row)
    return pd.DataFrame(rows)

def main():
    d = pd.read_csv(PANEL, parse_dates=["timestamp_local"])
    d = d.sort_values("timestamp_local").reset_index(drop=True)
    d["warm"] = d.timestamp_local.dt.month.between(5, 10)
    d["year"] = d.timestamp_local.dt.year
    valid = d.warm & d.temp_c.notna() & d.dewpoint_c.notna() & d.station_count.ge(2)
    train = valid & d.year.between(2019, 2022)
    rows = []
    for tq, dq in [(q1, q2) for q1 in (.95, .90, .85, .80) for q2 in (.95, .90, .85, .80, .75) if q2 <= q1]:
        tval, dval = d.loc[train, "temp_c"].quantile(tq), d.loc[train, "dewpoint_c"].quantile(dq)
        compound = valid & d.temp_c.ge(tval) & d.dewpoint_c.ge(dval)
        hot = valid & d.temp_c.ge(tval) & d.dewpoint_c.lt(dval)
        e = event_metrics(d, compound, compound)
        h = event_metrics(d, hot, compound)
        if e.empty or h.empty:
            continue
        for metric in ["delta_1_3", "delta_1_6", "delta_1_12", "delta_1_24", "delta_25_48", "abs_delta_1_6", "abs_delta_25_48"]:
            t = stats.ttest_ind(e[metric], h[metric], equal_var=False, nan_policy="omit")
            rows.append({"temp_q": tq, "dew_q": dq, "temp_threshold": tval,
                         "dew_threshold": dval, "n_compound": len(e), "n_hot": len(h),
                         "metric": metric, "compound_mean": e[metric].mean(),
                         "hot_only_mean": h[metric].mean(),
                         "difference": e[metric].mean()-h[metric].mean(),
                         "welch_p": t.pvalue})
    out = pd.DataFrame(rows).sort_values(["metric", "welch_p"])
    OUT.parent.mkdir(exist_ok=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, index=False)
    print(out.to_string(index=False))

if __name__ == "__main__":
    main()
