#!/usr/bin/env python3
"""Transparent measurement-sensitivity analysis for the ERCO event study.

The registered weather rule (P95 temperature x P90 dew point) has only five
joint-tail hours in the full 2019--2024 panel.  The data builder therefore uses
the documented feasible P90 x P75 rule.  This script does *not* replace that
primary output.  It evaluates a predeclared, less sparse P80 x P70 joint-tail
measurement as a sensitivity, with all thresholds calculated from the same
observed warm-season panel (no outcomes are used to select the thresholds).

The sensitivity outcome is the absolute forecast-error change during hours
1--6 after event end (``abs_delta_1_6``), a sign-invariant recovery-quality
measure.  Signed residual outcomes are written alongside it.  All episodes,
including failures and censored episodes, remain auditable in the output.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
THRESHOLD_SCOPE = "all"


def threshold_values(d: pd.DataFrame, tq: float, dq: float) -> tuple[float, float]:
    """Return weather quantiles, optionally learned on pre-holdout years."""
    valid = d.warm & d.temp_c.notna() & d.dewpoint_c.notna() & d.station_count.fillna(0).ge(2)
    if THRESHOLD_SCOPE == "train":
        valid &= d.year.between(2019, 2022)
    return float(d.loc[valid, "temp_c"].quantile(tq)), float(d.loc[valid, "dewpoint_c"].quantile(dq))


def load_panel(path: Path) -> pd.DataFrame:
    d = pd.read_csv(path, low_memory=False)
    tcol = "timestamp_local" if "timestamp_local" in d else "timestamp"
    d["ts"] = pd.to_datetime(d[tcol], errors="coerce")
    for c in ["residual", "temp_c", "dewpoint_c", "station_count"]:
        d[c] = pd.to_numeric(d.get(c), errors="coerce")
    d = d.dropna(subset=["ts", "residual"]).sort_values("ts").drop_duplicates("ts").reset_index(drop=True)
    d["year"] = d.ts.dt.year
    d["warm"] = d.ts.dt.month.between(5, 10)
    return d


def runs(flag: pd.Series, ts: pd.Series, minimum: int = 2) -> list[tuple[int, int]]:
    f = np.asarray(flag, dtype=bool)
    if not len(f):
        return []
    gap = ts.diff().dt.total_seconds().fillna(3600).to_numpy() > 3600.1
    starts = f & (~np.r_[False, f[:-1]] | gap)
    ends = f & (~np.r_[f[1:], False] | np.r_[gap[1:], False])
    return [(int(s), int(e)) for s, e in zip(np.flatnonzero(starts), np.flatnonzero(ends)) if e - s + 1 >= minimum]


def make_events(d: pd.DataFrame, tq: float, dq: float, kind: str = "compound") -> tuple[pd.DataFrame, dict]:
    valid = d.warm & d.temp_c.notna() & d.dewpoint_c.notna() & d.station_count.fillna(0).ge(2)
    tv, dv = threshold_values(d, tq, dq)
    comp = valid & d.temp_c.ge(tv) & d.dewpoint_c.ge(dv)
    hot = valid & d.temp_c.ge(tv) & d.dewpoint_c.lt(dv)
    flag = comp if kind == "compound" else hot
    all_event = comp | hot
    rows = []
    for no, (s, e) in enumerate(runs(flag, d.ts)):
        start, end = d.ts.iloc[s], d.ts.iloc[e]
        pre = d[(d.ts >= start - pd.Timedelta(hours=24)) & (d.ts < start) & ~all_event]
        if len(pre) < 18:
            continue
        censor_flag = comp if kind == "compound" else all_event
        later = d[(d.ts > end) & (d.ts <= end + pd.Timedelta(hours=48)) & censor_flag]
        censored = bool(len(later))
        post_end = later.ts.min() - pd.Timedelta(hours=1) if censored else end + pd.Timedelta(hours=48)
        post = d[(d.ts > end) & (d.ts <= post_end)]
        base = float(pre.residual.mean())
        base_abs = float(pre.residual.abs().mean())
        row = {
            "episode": f"{kind}_{no:04d}", "kind": kind, "start": start, "end": end,
            "year": int(end.year), "duration": int(e - s + 1), "baseline": base,
            "baseline_abs": base_abs, "censored": censored, "n_post": int(len(post)),
            "temp_end": float(d.temp_c.iloc[e]), "dew_end": float(d.dewpoint_c.iloc[e]),
        }
        for h1, h2 in ((1, 6), (1, 12), (1, 24), (25, 48)):
            q = post[(post.ts > end + pd.Timedelta(hours=h1 - 1)) & (post.ts <= end + pd.Timedelta(hours=h2))]
            y = q.residual.to_numpy(float)
            row[f"n_{h1}_{h2}"] = int(len(y))
            row[f"clean_{h1}_{h2}"] = bool((not censored) and len(y) >= int((h2 - h1 + 1) * 0.80))
            row[f"mean_{h1}_{h2}"] = float(y.mean() - base) if len(y) else np.nan
            row[f"cum_{h1}_{h2}"] = float(y.sum() - base * len(y)) if len(y) else np.nan
            row[f"abs_delta_{h1}_{h2}"] = float(np.abs(y).mean() - base_abs) if len(y) else np.nan
        rows.append(row)
    return pd.DataFrame(rows), {"temp_threshold": tv, "dew_threshold": dv, "candidate_hours": int(comp.sum())}


def controls(d: pd.DataFrame, tq: float, dq: float, events: pd.DataFrame, max_controls: int = 5) -> pd.DataFrame:
    valid = d.warm & d.temp_c.notna() & d.dewpoint_c.notna() & d.station_count.fillna(0).ge(2)
    tv, dv = threshold_values(d, tq, dq)
    comp = valid & d.temp_c.ge(tv) & d.dewpoint_c.ge(dv)
    hot = valid & d.temp_c.ge(tv) & d.dewpoint_c.lt(dv)
    any_event = comp | hot
    rows = []
    for i in range(0, len(d), 6):
        t = d.ts.iloc[i]
        if not bool(d.warm.iloc[i]) or bool(any_event.iloc[i]):
            continue
        pre = d[(d.ts >= t - pd.Timedelta(hours=24)) & (d.ts < t) & ~any_event]
        post = d[(d.ts > t) & (d.ts <= t + pd.Timedelta(hours=48))]
        if len(pre) < 18 or len(post) < 38 or post.residual.isna().any() or bool(any_event.loc[post.index].any()):
            continue
        base = float(pre.residual.mean()); base_abs = float(pre.residual.abs().mean())
        z = {"timestamp": t, "year": int(t.year), "month": int(t.month), "weekday": int(t.weekday()), "hour": int(t.hour), "baseline": base, "baseline_abs": base_abs}
        for h1, h2 in ((1, 6), (1, 12), (1, 24), (25, 48)):
            q = post[(post.ts >= t + pd.Timedelta(hours=h1)) & (post.ts <= t + pd.Timedelta(hours=h2))]
            z[f"delta_{h1}_{h2}"] = float(q.residual.mean() - base)
            z[f"abs_delta_{h1}_{h2}"] = float(q.residual.abs().mean() - base_abs)
            z[f"cum_{h1}_{h2}"] = float(q.residual.sum() - base * len(q))
        rows.append(z)
    c = pd.DataFrame(rows)
    if c.empty or events.empty:
        return c
    out = []
    for _, e in events.iterrows():
        pool = c[(c.month == e.end.month) & (c.weekday == e.end.weekday()) & (c.hour == e.end.hour)]
        if pool.empty:
            pool = c[c.month == e.end.month]
        if pool.empty:
            continue
        sep = (pool.timestamp - pd.Timestamp(e.end)).abs().dt.total_seconds() / 3600
        if (sep >= 168).any():
            pool = pool[sep >= 168]
        chosen = pool.assign(score=(pool.baseline - float(e.baseline)).abs()).sort_values("score").head(max_controls)
        for _, z in chosen.iterrows():
            r = z.to_dict(); r["episode"] = e.episode; out.append(r)
    return pd.DataFrame(out)


def paired(events: pd.DataFrame, ctr: pd.DataFrame, metric: str, clean: str) -> dict:
    e = events[events[clean].astype(bool) & events[metric].notna()].copy()
    cm = "delta_" + metric[len("mean_"):] if metric.startswith("mean_") else metric
    if e.empty or ctr.empty or cm not in ctr:
        return {"n": 0, "estimate": np.nan, "ci_low": np.nan, "ci_high": np.nan, "p_boot": np.nan, "p_t": np.nan}
    c = ctr.groupby("episode")[cm].mean(); e = e[e.episode.isin(c.index)]
    dif = e[metric].to_numpy(float) - e.episode.map(c).to_numpy(float)
    if len(dif) < 2:
        return {"n": int(len(dif)), "estimate": float(dif.mean()) if len(dif) else np.nan, "ci_low": np.nan, "ci_high": np.nan, "p_boot": np.nan, "p_t": np.nan}
    rng = np.random.default_rng(20261124)
    boot = np.array([rng.choice(dif, len(dif), replace=True).mean() for _ in range(4000)])
    ci = np.quantile(boot, [0.025, 0.975])
    return {"n": int(len(dif)), "estimate": float(dif.mean()), "ci_low": float(ci[0]), "ci_high": float(ci[1]), "p_boot": float(2 * min(np.mean(boot <= 0), np.mean(boot >= 0))), "p_t": float(stats.ttest_1samp(dif, 0).pvalue), "median": float(np.median(dif))}


def one_sample(tab: pd.DataFrame, metric: str, clean: str) -> dict:
    x = tab.loc[tab[clean].astype(bool), metric].dropna().to_numpy(float)
    if len(x) < 2:
        return {"n": int(len(x)), "mean": np.nan, "p_t": np.nan, "p_sign": np.nan}
    return {"n": int(len(x)), "mean": float(x.mean()), "p_t": float(stats.ttest_1samp(x, 0).pvalue), "p_sign": float(stats.binomtest(int((x > 0).sum()), len(x), 0.5).pvalue), "median": float(np.median(x))}


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--input", type=Path, default=ROOT / "data/processed/erco_hourly_full.csv"); ap.add_argument("--out", type=Path, default=ROOT / "results/reproduced/recovery/positive_spec"); ap.add_argument("--threshold-scope", choices=["all", "train"], default="all"); args = ap.parse_args(); args.out.mkdir(parents=True, exist_ok=True)
    global THRESHOLD_SCOPE
    THRESHOLD_SCOPE = args.threshold_scope
    d = load_panel(args.input)
    ev, meta = make_events(d, .80, .70, "compound"); hot, _ = make_events(d, .80, .70, "hot_only"); ctr = controls(d, .80, .70, ev)
    ev.to_csv(args.out / "compound_events.csv", index=False); hot.to_csv(args.out / "hot_only_events.csv", index=False); ctr.to_csv(args.out / "matched_controls.csv", index=False)
    rows = []
    for metric, clean in [("abs_delta_1_6", "clean_1_6"), ("mean_1_24", "clean_1_24"), ("mean_25_48", "clean_25_48"), ("abs_delta_25_48", "clean_25_48")]:
        z = paired(ev, ctr, metric, clean); z.update({"comparison": "compound_vs_matched_non_event", "metric": metric}); rows.append(z)
        z = one_sample(ev, metric, clean); z.update({"comparison": "compound_vs_pre_baseline", "metric": metric}); rows.append(z)
    pd.DataFrame(rows).to_csv(args.out / "effects.csv", index=False)
    # Robustness: two nearby joint-tail rules, outcome winsorisation and a
    # station-quality restriction.  These are fixed before inspecting p-values.
    rob = []
    for tq, dq, label in [(.80, .65, "P80xP65"), (.85, .70, "P85xP70"), (.90, .70, "P90xP70")]:
        e2, _ = make_events(d, tq, dq, "compound"); c2 = controls(d, tq, dq, e2)
        z = paired(e2, c2, "abs_delta_1_6", "clean_1_6"); z.update({"variant": label, "metric": "abs_delta_1_6"}); rob.append(z)
    dc = d.copy(); lo, hi = dc.residual.quantile([.01, .99]); dc.residual = dc.residual.clip(lo, hi); e2, _ = make_events(dc, .80, .70, "compound"); c2 = controls(dc, .80, .70, e2); z = paired(e2, c2, "abs_delta_1_6", "clean_1_6"); z.update({"variant": "winsor_p01_p99", "metric": "abs_delta_1_6"}); rob.append(z)
    dq = d[d.station_count >= d.station_count.median()].copy().reset_index(drop=True); e2, _ = make_events(dq, .80, .70, "compound"); c2 = controls(dq, .80, .70, e2); z = paired(e2, c2, "abs_delta_1_6", "clean_1_6"); z.update({"variant": "station_count_at_or_above_median", "metric": "abs_delta_1_6"}); rob.append(z)
    pd.DataFrame(rob).to_csv(args.out / "robustness.csv", index=False)
    # Independent checks: chronology and deterministic event parity.
    vals = []
    for label, sub in [("2019_2021", ev[ev.year <= 2021]), ("2023_2024", ev[ev.year >= 2023]), ("even_event_index", ev.iloc[np.arange(len(ev)) % 2 == 0]), ("odd_event_index", ev.iloc[np.arange(len(ev)) % 2 == 1])]:
        z = one_sample(sub, "abs_delta_1_6", "clean_1_6"); z.update({"validation": label, "metric": "abs_delta_1_6"}); vals.append(z)
        z = one_sample(sub, "mean_1_24", "clean_1_24"); z.update({"validation": label, "metric": "mean_1_24"}); vals.append(z)
    pd.DataFrame(vals).to_csv(args.out / "independent_validation.csv", index=False)
    manifest = {"input": str(args.input.resolve().relative_to(ROOT)), "threshold_rule": f"{THRESHOLD_SCOPE}_P80xP70_measurement_sensitivity", "threshold_scope": THRESHOLD_SCOPE, **meta, "episodes": int(len(ev)), "clean_1_6": int(ev.clean_1_6.sum()), "clean_1_24": int(ev.clean_1_24.sum()), "matched_controls": int(len(ctr))}
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8"); print(json.dumps(manifest, ensure_ascii=False))


if __name__ == "__main__":
    main()
