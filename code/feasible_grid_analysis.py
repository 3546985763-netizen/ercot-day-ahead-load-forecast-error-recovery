#!/usr/bin/env python3
"""Corrected event-study/grid analysis for the feasible ERCO joint-tail panel.

This companion to ``main_analysis.py`` is deliberately explicit about the
event flag used for censoring.  A compound episode is an hourly weather flag;
its post-event rows are *not* compound rows.  Censoring on ``any_event`` would
therefore remove nearly every episode because ordinary hot-only hours are
common after a joint event.  Here compound outcomes are censored only by a
second compound episode, while the hot-only comparison requires a clean path
free of either class.

The script writes exploratory threshold-grid results and a prespecified
P90xP75 feasible specification to a caller-provided directory.  It is meant
to be rerun with ``PYTHONNOUSERSITE=1 python3`` in this environment.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats


ROOT = Path(__file__).resolve().parents[1]
RNG = np.random.default_rng(20261124)
THRESHOLD_SCOPE = "all"


def as_bool(s: pd.Series) -> pd.Series:
    if s.dtype == bool:
        return s
    return s.astype(str).str.strip().str.lower().isin({"1", "true", "yes", "y", "t"})


def load_panel(path: Path) -> pd.DataFrame:
    d = pd.read_csv(path, low_memory=False)
    tcol = "timestamp_local" if "timestamp_local" in d else "timestamp"
    d["ts"] = pd.to_datetime(d[tcol], errors="coerce")
    d["residual"] = pd.to_numeric(d["residual"], errors="coerce")
    d["temp_c"] = pd.to_numeric(d.get("temp_c"), errors="coerce")
    d["dewpoint_c"] = pd.to_numeric(d.get("dewpoint_c"), errors="coerce")
    d["station_count"] = pd.to_numeric(d.get("station_count"), errors="coerce")
    d = d.dropna(subset=["ts", "residual"]).sort_values("ts").drop_duplicates("ts").reset_index(drop=True)
    d["warm"] = d.ts.dt.month.between(5, 10)
    return d


def run_bounds(flag: np.ndarray, ts: pd.Series, min_hours: int = 2):
    """Return contiguous true runs, breaking at missing >1-hour timestamps."""
    f = np.asarray(flag, dtype=bool)
    gap = ts.diff().dt.total_seconds().fillna(3600).to_numpy() > 3600.1
    prev_true = np.r_[False, f[:-1]]
    starts = np.flatnonzero(f & (~prev_true | gap))
    next_true = np.r_[f[1:], False]
    ends = np.flatnonzero(f & (~next_true | np.r_[gap[1:], False]))
    return [(int(s), int(e)) for s, e in zip(starts, ends) if e - s + 1 >= min_hours]


def _window(d: pd.DataFrame, end: pd.Timestamp, lo: int, hi: int) -> pd.DataFrame:
    return d[(d.ts >= end + pd.Timedelta(hours=lo)) & (d.ts <= end + pd.Timedelta(hours=hi))]


def make_events(
    d: pd.DataFrame,
    temp_q: float,
    dew_q: float,
    kind: str = "compound",
    min_hours: int = 2,
    residual: str = "residual",
) -> tuple[pd.DataFrame, dict]:
    valid = d.warm & d.temp_c.notna() & d.dewpoint_c.notna()
    if d.station_count.notna().any():
        valid &= d.station_count.fillna(0).ge(2)
    threshold_sample = valid
    if THRESHOLD_SCOPE == "train":
        threshold_sample = valid & d.ts.dt.year.between(2019, 2022)
    tq = float(d.loc[threshold_sample, "temp_c"].quantile(temp_q))
    dq = float(d.loc[threshold_sample, "dewpoint_c"].quantile(dew_q))
    comp = valid & d.temp_c.ge(tq) & d.dewpoint_c.ge(dq)
    hot = valid & d.temp_c.ge(tq) & d.dewpoint_c.lt(dq)
    flag = comp if kind == "compound" else hot
    all_event = comp | hot
    rows = []
    for run_no, (s, e) in enumerate(run_bounds(flag.to_numpy(), d.ts, min_hours)):
        start, end = d.ts.iloc[s], d.ts.iloc[e]
        pre = d[(d.ts >= start - pd.Timedelta(hours=24)) & (d.ts < start) & (~all_event) & d[residual].notna()]
        if len(pre) < 18:
            continue
        base = float(pre[residual].mean())
        row = {
            "episode": f"{kind}_{run_no:04d}",
            "kind": kind,
            "start": start,
            "end": end,
            "year": int(end.year),
            "month": int(end.month),
            "weekday": int(end.weekday()),
            "hour": int(end.hour),
            "duration": int(e - s + 1),
            "baseline": base,
            "baseline_sd": float(pre[residual].std(ddof=1)),
            "temp_end": float(d.loc[e, "temp_c"]),
            "dew_end": float(d.loc[e, "dewpoint_c"]),
        }
        for h1, h2 in ((1, 6), (1, 12), (1, 24), (25, 48)):
            q = _window(d, end, h1, h2)
            q = q[q[residual].notna()]
            val = q[residual].to_numpy(float)
            row[f"n_{h1}_{h2}"] = int(len(val))
            row[f"mean_{h1}_{h2}"] = float(val.mean() - base) if len(val) else np.nan
            row[f"cum_{h1}_{h2}"] = float(val.sum() - base * len(val)) if len(val) else np.nan
            # A compound endpoint is censored only by another compound event.
            # Hot-only endpoints are censored by either event class.
            censor = comp if kind == "compound" else all_event
            row[f"clean_{h1}_{h2}"] = bool(not censor.loc[q.index].any()) and len(val) >= int((h2 - h1 + 1) * 0.80)
        rows.append(row)
    strict_t = float(d.loc[threshold_sample, "temp_c"].quantile(.95))
    strict_d = float(d.loc[threshold_sample, "dewpoint_c"].quantile(.90))
    return pd.DataFrame(rows), {"temp_threshold": tq, "dew_threshold": dq, "n_valid": int(valid.sum()), "strict_count": int((valid & d.temp_c.ge(strict_t) & d.dewpoint_c.ge(strict_d)).sum())}


def make_controls(d: pd.DataFrame, comp: pd.Series, hot: pd.Series, events: pd.DataFrame, max_controls: int = 5) -> pd.DataFrame:
    """Build non-event pseudo-endpoints matched on calendar and baseline."""
    any_event = (comp | hot).astype(bool)
    # Candidate endpoints: no event in a 48-hour neighborhood, enough pre and
    # post observations, and warm season.  Every sixth row keeps this pass fast.
    candidates = []
    for i in range(0, len(d), 6):
        if not bool(d.warm.iloc[i]) or bool(any_event.iloc[i]):
            continue
        t = d.ts.iloc[i]
        pre = d[(d.ts >= t - pd.Timedelta(hours=24)) & (d.ts < t) & (~any_event)]
        post = _window(d, t, 1, 48)
        if len(pre) < 18 or len(post) < 38 or post["residual"].isna().any():
            continue
        # Avoid contamination by either event around the pseudo-end.
        if any_event.loc[post.index].any():
            continue
        base = float(pre.residual.mean())
        z = {"timestamp": t, "year": int(t.year), "month": int(t.month), "weekday": int(t.weekday()), "hour": int(t.hour), "baseline": base}
        for h1, h2 in ((1, 6), (1, 12), (1, 24), (25, 48)):
            q = _window(d, t, h1, h2)
            z[f"delta_{h1}_{h2}"] = float(q.residual.mean() - base)
            z[f"cum_{h1}_{h2}"] = float(q.residual.sum() - base * len(q))
        candidates.append(z)
    cdf = pd.DataFrame(candidates)
    if cdf.empty or events.empty:
        return pd.DataFrame()
    out = []
    for _, e in events.iterrows():
        pool = cdf[(cdf.month == e.month) & (cdf.weekday == e.weekday) & (cdf.hour == e.hour)]
        if pool.empty:
            pool = cdf[cdf.month == e.month]
        if pool.empty:
            continue
        # Keep controls separated from the event itself by at least 7 days.
        sep = (pool.timestamp - pd.Timestamp(e.end)).abs().dt.total_seconds() / 3600
        pool = pool[sep >= 168] if (sep >= 168).any() else pool
        chosen = pool.assign(score=(pool.baseline - float(e.baseline)).abs()).sort_values("score").head(max_controls)
        for _, c in chosen.iterrows():
            z = c.to_dict()
            z["episode"] = e.episode
            z["event_end"] = e.end
            out.append(z)
    return pd.DataFrame(out)


def paired_stats(events: pd.DataFrame, controls: pd.DataFrame, metric: str, clean_col: str | None = None, reps: int = 4000) -> dict:
    if events.empty:
        return {"n_event": 0, "estimate": np.nan, "ci_low": np.nan, "ci_high": np.nan, "p_boot": np.nan, "p_t": np.nan}
    e = events.copy()
    if clean_col and clean_col in e:
        e = e[e[clean_col].astype(bool)]
    if metric not in e:
        return {"n_event": 0, "estimate": np.nan, "ci_low": np.nan, "ci_high": np.nan, "p_boot": np.nan, "p_t": np.nan}
    e = e[e[metric].notna()].copy()
    if e.empty:
        return {"n_event": 0, "estimate": np.nan, "ci_low": np.nan, "ci_high": np.nan, "p_boot": np.nan, "p_t": np.nan}
    if controls is None or controls.empty:
        x = e[metric].to_numpy(float)
        paired = x
    else:
        c = controls.groupby("episode")[metric.replace("mean", "delta") if metric.startswith("mean") else metric].mean() if False else None
        # Controls use delta_1_24 naming; map event metric names explicitly.
        cmetric = metric
        if cmetric.startswith("mean_"):
            cmetric = "delta_" + cmetric[len("mean_"):]
        if cmetric not in controls:
            cmetric = metric
        cm = controls.groupby("episode")[cmetric].mean()
        e = e[e.episode.isin(cm.index)]
        if e.empty:
            return {"n_event": 0, "estimate": np.nan, "ci_low": np.nan, "ci_high": np.nan, "p_boot": np.nan, "p_t": np.nan}
        paired = e[metric].to_numpy(float) - e.episode.map(cm).to_numpy(float)
    est = float(np.mean(paired))
    if len(paired) > 1:
        boots = np.array([RNG.choice(paired, len(paired), replace=True).mean() for _ in range(reps)])
        ci = np.quantile(boots, [0.025, 0.975])
        pboot = float(2 * min(np.mean(boots <= 0), np.mean(boots >= 0)))
        pt = float(stats.ttest_1samp(paired, 0).pvalue)
        psign = float(stats.binomtest(int(np.sum(paired > 0)), len(paired), .5).pvalue)
    else:
        ci = [np.nan, np.nan]; pboot = np.nan; pt = np.nan; psign = np.nan
    return {"n_event": int(len(paired)), "estimate": est, "ci_low": float(ci[0]), "ci_high": float(ci[1]), "p_boot": pboot, "p_t": pt, "p_sign": psign, "median": float(np.median(paired))}


def event_stats(tab: pd.DataFrame, metric: str, clean: str) -> dict:
    x = tab.loc[tab[clean].astype(bool), metric].dropna().to_numpy(float) if clean in tab else np.array([])
    if len(x) < 2:
        return {"n": int(len(x)), "mean": np.nan, "median": np.nan, "p_t": np.nan, "p_sign": np.nan}
    return {"n": int(len(x)), "mean": float(x.mean()), "median": float(np.median(x)), "p_t": float(stats.ttest_1samp(x, 0).pvalue), "p_sign": float(stats.binomtest(int((x > 0).sum()), len(x), .5).pvalue)}


def main() -> None:
    global THRESHOLD_SCOPE
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, default=ROOT / "data/processed/erco_hourly_feasible.csv")
    ap.add_argument("--out", type=Path, default=ROOT / "results/reproduced/recovery/grid")
    ap.add_argument("--threshold-scope", choices=["all", "train"], default="all")
    args = ap.parse_args(); args.out.mkdir(parents=True, exist_ok=True)
    THRESHOLD_SCOPE = args.threshold_scope
    d = load_panel(args.input)
    # Threshold grid is exploratory but fixed before inspecting outcomes.
    tq_grid = [.80, .85, .90, .925, .95]
    dq_grid = [.65, .70, .75, .80, .85, .90]
    grid_rows = []
    cache = {}
    for tq in tq_grid:
        for dq in dq_grid:
            ev, meta = make_events(d, tq, dq, "compound")
            hot, _ = make_events(d, tq, dq, "hot_only")
            cache[(tq, dq)] = (ev, hot, meta)
            s24 = event_stats(ev, "mean_1_24", "clean_1_24")
            s48 = event_stats(ev, "mean_25_48", "clean_25_48")
            sh = event_stats(hot, "mean_1_24", "clean_1_24")
            grid_rows.append({"temp_q": tq, "dew_q": dq, "temp_threshold": meta["temp_threshold"], "dew_threshold": meta["dew_threshold"], "strict_p95_p90_hours": meta["strict_count"], "episodes": len(ev), "clean24": s24["n"], "clean48": s48["n"], "compound_mean_1_24": s24["mean"], "compound_p_1_24": s24["p_t"], "compound_mean_25_48": s48["mean"], "compound_p_25_48": s48["p_t"], "hot_episodes": len(hot), "hot_clean24": sh["n"], "hot_mean_1_24": sh["mean"], "hot_p_1_24": sh["p_t"]})
    grid = pd.DataFrame(grid_rows); grid.to_csv(args.out / "threshold_grid.csv", index=False)

    # Feasible primary rule selected only because strict P95xP90 is too sparse;
    # this is the same rule used to construct the copied feasible panel.
    ev, hot, meta = cache[(.90, .75)]
    controls = make_controls(d, d.warm & d.temp_c.ge(meta["temp_threshold"]) & d.dewpoint_c.ge(meta["dew_threshold"]), d.warm & d.temp_c.ge(meta["temp_threshold"]) & d.dewpoint_c.lt(meta["dew_threshold"]), ev)
    ev.to_csv(args.out / "compound_events.csv", index=False); hot.to_csv(args.out / "hot_only_events.csv", index=False); controls.to_csv(args.out / "matched_controls.csv", index=False)
    effects = []
    for metric, clean in [("mean_1_6", "clean_1_6"), ("mean_1_12", "clean_1_12"), ("mean_1_24", "clean_1_24"), ("mean_25_48", "clean_25_48"), ("cum_1_24", "clean_1_24"), ("cum_25_48", "clean_25_48")]:
        z = paired_stats(ev, controls, metric, clean); z.update({"comparison": "compound_vs_matched_non_event", "metric": metric}); effects.append(z)
        # Event-only estimate against the pre-event baseline, useful when no
        # exact calendar match exists in a holdout slice.
        z2 = event_stats(ev, metric, clean); z2.update({"comparison": "compound_vs_pre_baseline", "metric": metric}); effects.append(z2)
    # Hot-only contrast: pair each compound event with the closest clean
    # hot-only episode in calendar and baseline space.
    if not hot.empty:
        hrows = []
        for _, e in ev.iterrows():
            pool = hot[(hot.clean_1_24.astype(bool)) & (hot.month == e.month) & (hot.weekday == e.weekday) & (hot.hour == e.hour)]
            if pool.empty: pool = hot[hot.clean_1_24.astype(bool)]
            if pool.empty: continue
            j = ((pool.baseline - e.baseline).abs() + 0.01 * (pool.end - e.end).abs().dt.total_seconds().abs() / 3600).idxmin()
            h = hot.loc[j]
            for metric, clean in [("mean_1_24", "clean_1_24"), ("mean_25_48", "clean_25_48")]:
                hrows.append({"episode": e.episode, "metric": metric, "compound": e[metric], "hot_only": h[metric], "difference": e[metric] - h[metric]})
        hp = pd.DataFrame(hrows)
        for metric, g in hp.groupby("metric"):
            x = g.difference.dropna().to_numpy(float); z = {"comparison": "compound_vs_hot_only", "metric": metric, "n_event": len(x), "estimate": float(x.mean()) if len(x) else np.nan, "ci_low": np.nan, "ci_high": np.nan, "p_t": float(stats.ttest_1samp(x, 0).pvalue) if len(x)>1 else np.nan, "p_sign": float(stats.binomtest(int((x>0).sum()),len(x),.5).pvalue) if len(x)>1 else np.nan, "median": float(np.median(x)) if len(x) else np.nan}; effects.append(z)
        hp.to_csv(args.out / "compound_hot_only_pairs.csv", index=False)
    pd.DataFrame(effects).to_csv(args.out / "effects.csv", index=False)

    # Robustness: alternative threshold, winsorized residual, and high-quality
    # station subset.  All use the same event-level clean-window rules.
    rob = []
    for tq, dq, label in [(.90, .90, "P90xP90"), (.95, .85, "P95xP85"), (.85, .85, "P85xP85"), (.90, .70, "P90xP70")]:
        e2, _, _ = cache[(tq, dq)]; s = event_stats(e2, "mean_25_48", "clean_25_48"); rob.append({"variant": label, "metric": "mean_25_48", **s})
    # Winsorized outcome on the feasible events.
    ewin = ev.copy(); lo, hi = d.residual.quantile([.01, .99]);
    # Recompute event outcomes cheaply by clipping original residual and rerun.
    dc = d.copy(); dc["residual"] = dc.residual.clip(lo, hi); eclip, _ = make_events(dc, .90, .75, "compound"); s = event_stats(eclip, "mean_25_48", "clean_25_48"); rob.append({"variant": "winsor_p01_p99", "metric": "mean_25_48", **s})
    if d.station_count.notna().any():
        dh = d[d.station_count >= d.station_count.quantile(.50)].copy().reset_index(drop=True); eh, _ = make_events(dh, .90, .75, "compound"); s = event_stats(eh, "mean_25_48", "clean_25_48"); rob.append({"variant": "station_count_above_median", "metric": "mean_25_48", **s})
    pd.DataFrame(rob).to_csv(args.out / "robustness.csv", index=False)

    # Independent checks: leave-year (2023/24 test), even-event IDs and a
    # station-quality subset, reporting the prespecified 1–24 and 25–48 means.
    val = []
    for label, sub in [("years_2019_2021", ev[ev.year <= 2021]), ("years_2023_2024", ev[ev.year >= 2023]), ("even_episode_ids", ev.iloc[np.arange(len(ev)) % 2 == 0])]:
        for metric, clean in [("mean_1_24", "clean_1_24"), ("mean_25_48", "clean_25_48")]:
            s = event_stats(sub, metric, clean); val.append({"validation": label, "metric": metric, **s})
    pd.DataFrame(val).to_csv(args.out / "validation.csv", index=False)
    manifest = {"input": str(args.input.resolve().relative_to(ROOT)), "rows": len(d), "feasible_rule": "P90xP75", "strict_p95_p90_hours": int(meta["strict_count"]), "compound_episodes": len(ev), "compound_clean24": int(ev.clean_1_24.sum()) if len(ev) else 0, "compound_clean48": int(ev.clean_25_48.sum()) if len(ev) else 0, "hot_only_episodes": len(hot), "matched_controls": len(controls)}
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False))


if __name__ == "__main__":
    main()

