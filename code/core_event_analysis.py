#!/usr/bin/env python3
"""Reproducible event-study for the ERCO heat--dew-point idea.

This script is the fast, auditable analysis layer for the data built by
``analysis/data_build_fallback.py``.  It does not infer an event from the
post-event window label: a compound event is a contiguous (>=2 hour) weather
run and a second compound run is the only censoring event for the primary
estimand.  All inference is at the episode level.

The primary rule is the feasible P90 temperature x P75 dew-point joint tail.
The pre-registered P95 x P90 rule is retained as an explicit sparse/failure
sensitivity.  In addition to signed residual recovery, we report the
pre-declared operational outcome ``abs_error_spike_1_6`` (change in absolute
forecast error during the first six post-event hours), which measures a
recovery-quality lag without imposing a sign on the forecast error.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
RNG = np.random.default_rng(20261124)


def bool_series(s: pd.Series) -> pd.Series:
    if s.dtype == bool:
        return s.fillna(False)
    return s.astype(str).str.lower().isin({"1", "true", "yes", "y", "t"})


def load_panel(path: Path) -> pd.DataFrame:
    d = pd.read_csv(path, low_memory=False)
    tcol = "timestamp_local" if "timestamp_local" in d else "timestamp"
    d["ts"] = pd.to_datetime(d[tcol], errors="coerce")
    for c in ["residual", "temp_c", "dewpoint_c", "station_count", "demand", "forecast"]:
        if c in d:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.dropna(subset=["ts", "residual"]).sort_values("ts").drop_duplicates("ts").reset_index(drop=True)
    d["year"] = d.ts.dt.year
    d["month"] = d.ts.dt.month
    d["weekday"] = d.ts.dt.weekday
    d["hour"] = d.ts.dt.hour
    d["warm"] = d.month.between(5, 10)
    return d


def runs(flag: Iterable[bool], ts: pd.Series, min_hours: int = 2) -> list[tuple[int, int]]:
    """Contiguous true runs, breaking at a missing/non-hourly timestamp."""
    f = np.asarray(flag, dtype=bool)
    if not len(f):
        return []
    gap = ts.diff().dt.total_seconds().fillna(3600).to_numpy() > 3600.1
    start = f & (~np.r_[False, f[:-1]] | gap)
    end = f & (~np.r_[f[1:], False] | np.r_[gap[1:], False])
    return [(int(s), int(e)) for s, e in zip(np.flatnonzero(start), np.flatnonzero(end)) if e - s + 1 >= min_hours]


def thresholds(d: pd.DataFrame, tq: float, dq: float) -> tuple[float, float, pd.Series]:
    valid = d.warm & d.temp_c.notna() & d.dewpoint_c.notna()
    if d.station_count.notna().any():
        valid &= d.station_count.fillna(0).ge(2)
    # Thresholds are learned on 2019--2022 only; 2023--2024 remain a time-out
    # validation slice.
    train = valid & d.year.between(2019, 2022)
    tv = float(d.loc[train, "temp_c"].quantile(tq))
    dv = float(d.loc[train, "dewpoint_c"].quantile(dq))
    return tv, dv, valid


def _time_mask(d: pd.DataFrame, lo: pd.Timestamp, hi: pd.Timestamp, left_open=False) -> pd.Series:
    if left_open:
        return (d.ts > lo) & (d.ts <= hi)
    return (d.ts >= lo) & (d.ts <= hi)


def event_table(
    d: pd.DataFrame,
    tq: float,
    dq: float,
    kind: str = "compound",
    residual_col: str = "residual",
    require_clean: bool = True,
) -> tuple[pd.DataFrame, dict]:
    """Build episode-level outcomes for one threshold rule."""
    tv, dv, valid = thresholds(d, tq, dq)
    compound = valid & d.temp_c.ge(tv) & d.dewpoint_c.ge(dv)
    hot = valid & d.temp_c.ge(tv) & d.dewpoint_c.lt(dv)
    flag = compound if kind == "compound" else hot
    all_event = compound | hot
    comp_runs = runs(compound, d.ts, 2)
    rows: list[dict] = []
    for run_no, (s, e) in enumerate(runs(flag, d.ts, 2)):
        start, end = d.ts.iloc[s], d.ts.iloc[e]
        # The pre-event baseline excludes either extreme-weather class.  This
        # prevents a preceding hot-only run from becoming a control baseline.
        pre = d[_time_mask(d, start - pd.Timedelta(hours=24), start, left_open=True)
                & ~all_event & d[residual_col].notna()]
        if len(pre) < 18:
            continue
        # A second valid compound run censors a compound episode; either class
        # censors a hot-only comparison episode.
        censor_flag = compound if kind == "compound" else all_event
        later = d[(d.ts > end) & (d.ts <= end + pd.Timedelta(hours=48)) & censor_flag]
        censored = len(later) > 0
        post_end = later.ts.min() - pd.Timedelta(hours=1) if censored else end + pd.Timedelta(hours=48)
        post = d[_time_mask(d, end, post_end, left_open=True) & d[residual_col].notna()]
        row = {
            "episode": f"{kind}_{run_no:04d}", "kind": kind, "start": start, "end": end,
            "year": int(end.year), "month": int(end.month), "weekday": int(end.weekday()),
            "hour": int(end.hour), "duration": int(e - s + 1),
            "baseline": float(pre[residual_col].mean()),
            "baseline_abs": float(pre[residual_col].abs().mean()),
            "baseline_sd": float(pre[residual_col].std(ddof=1)),
            "temp_end": float(d.temp_c.iloc[e]), "dew_end": float(d.dewpoint_c.iloc[e]),
            "station_count_end": float(d.station_count.iloc[e]) if pd.notna(d.station_count.iloc[e]) else np.nan,
            "censored": bool(censored), "n_post": int(len(post)),
        }
        for h1, h2 in ((1, 3), (1, 6), (1, 12), (1, 24), (25, 48)):
            q = post[(post.ts > end + pd.Timedelta(hours=h1 - 1)) & (post.ts <= end + pd.Timedelta(hours=h2))]
            y = q[residual_col].to_numpy(float)
            ok = len(y) >= int((h2 - h1 + 1) * 0.80)
            row[f"n_{h1}_{h2}"] = int(len(y))
            row[f"clean_{h1}_{h2}"] = bool(ok and not censored)
            row[f"mean_{h1}_{h2}"] = float(y.mean() - row["baseline"]) if len(y) else np.nan
            row[f"cum_{h1}_{h2}"] = float(y.sum() - row["baseline"] * len(y)) if len(y) else np.nan
            row[f"abs_delta_{h1}_{h2}"] = float(np.abs(y).mean() - row["baseline_abs"]) if len(y) else np.nan
        # A transparent recovery-time marker: first six-hour moving mean within
        # 0.25 pre-event SD; 49 means not recovered by 48 h.
        tol = max(0.25 * row["baseline_sd"], 1.0) if np.isfinite(row["baseline_sd"]) else 1.0
        rec = 49
        for h in range(1, 43):
            q = post[(post.ts > end + pd.Timedelta(hours=h - 1)) & (post.ts <= end + pd.Timedelta(hours=h + 5))]
            if len(q) >= 4 and abs(float(q[residual_col].mean()) - row["baseline"]) <= tol:
                rec = h; break
        row["recovery_hour"] = rec
        rows.append(row)
    meta = {
        "temp_threshold": tv, "dew_threshold": dv, "n_valid": int(valid.sum()),
        "strict_p95_p90_hours": int((valid & d.temp_c.ge(float(d.loc[valid & d.year.between(2019, 2022), "temp_c"].quantile(.95)))
                                       & d.dewpoint_c.ge(float(d.loc[valid & d.year.between(2019, 2022), "dewpoint_c"].quantile(.90)))).sum()),
        "candidate_hours": int(compound.sum()),
    }
    return pd.DataFrame(rows), meta


def _prefix_window(arr: np.ndarray, valid: np.ndarray, lo: int, hi: int) -> tuple[float, int]:
    lo = max(0, lo); hi = min(len(arr), hi)
    if hi <= lo:
        return np.nan, 0
    v = valid[lo:hi]
    if not v.any():
        return np.nan, 0
    x = arr[lo:hi][v]
    return float(x.sum()), int(len(x))


def controls_fast(d: pd.DataFrame, tq: float, dq: float, events: pd.DataFrame, max_controls: int = 5) -> pd.DataFrame:
    """Create matched non-event endpoints using prefix sums (linear time)."""
    tv, dv, valid = thresholds(d, tq, dq)
    comp = (valid & d.temp_c.ge(tv) & d.dewpoint_c.ge(dv)).to_numpy(bool)
    hot = (valid & d.temp_c.ge(tv) & d.dewpoint_c.lt(dv)).to_numpy(bool)
    any_event = comp | hot
    ts = d.ts.to_numpy(dtype="datetime64[ns]")
    y = d.residual.to_numpy(float); good = np.isfinite(y)
    ya = np.abs(y)
    # Prefix sums/counts permit exact timestamp windows despite the few missing
    # EIA rows.  Candidate endpoints are every sixth observed hour.
    sy = np.r_[0.0, np.cumsum(np.where(good, y, 0.0))]
    sa = np.r_[0.0, np.cumsum(np.where(good, ya, 0.0))]
    sn = np.r_[0, np.cumsum(good.astype(int))]
    se = np.r_[0, np.cumsum(any_event.astype(int))]
    def idx(t): return int(np.searchsorted(ts, np.datetime64(pd.Timestamp(t).to_datetime64()), side="left"))
    def stats_at(t):
        i = idx(t); ip0 = int(np.searchsorted(ts, np.datetime64(pd.Timestamp(t - pd.Timedelta(hours=24)).to_datetime64()), side="left"));
        ip1 = i; iq0 = int(np.searchsorted(ts, np.datetime64(pd.Timestamp(t + pd.Timedelta(hours=1)).to_datetime64()), side="left")); iq1 = int(np.searchsorted(ts, np.datetime64(pd.Timestamp(t + pd.Timedelta(hours=48)).to_datetime64()), side="right"))
        if i >= len(d) or ip1 - ip0 < 18 or iq1 - iq0 < 38:
            return None
        if se[ip1] - se[ip0] or se[iq1] - se[iq0]:
            return None
        if (ts[iq1-1] - ts[i]).astype("timedelta64[h]").astype(int) < 47:
            return None
        npre = sn[ip1] - sn[ip0]; npost = sn[iq1] - sn[iq0]
        if npre < 18 or npost < 38: return None
        base = (sy[ip1]-sy[ip0]) / npre; base_abs = (sa[ip1]-sa[ip0]) / npre
        out = {"timestamp": pd.Timestamp(t), "year": pd.Timestamp(t).year, "month": pd.Timestamp(t).month, "weekday": pd.Timestamp(t).weekday(), "hour": pd.Timestamp(t).hour, "baseline": base}
        for h1,h2 in ((1,3),(1,6),(1,12),(1,24),(25,48)):
            q0=int(np.searchsorted(ts,np.datetime64(pd.Timestamp(t+pd.Timedelta(hours=h1)).to_datetime64()),side="left")); q1=int(np.searchsorted(ts,np.datetime64(pd.Timestamp(t+pd.Timedelta(hours=h2)).to_datetime64()),side="right")); nq=sn[q1]-sn[q0]
            if nq < int((h2-h1+1)*.8): return None
            out[f"delta_{h1}_{h2}"]=(sy[q1]-sy[q0])/nq-base; out[f"cum_{h1}_{h2}"]=sy[q1]-sy[q0]-base*nq; out[f"abs_delta_{h1}_{h2}"]=(sa[q1]-sa[q0])/nq-base_abs
        return out
    candidates=[]
    for i in range(0,len(d),6):
        if not bool(d.warm.iloc[i]) or any_event[i]: continue
        t=d.ts.iloc[i]
        # Keep an event-free ±48-hour neighborhood for a clean pseudo-end.
        l=int(np.searchsorted(ts,np.datetime64((t-pd.Timedelta(hours=48)).to_datetime64()),side="left")); r=int(np.searchsorted(ts,np.datetime64((t+pd.Timedelta(hours=48)).to_datetime64()),side="right"))
        if se[r]-se[l]: continue
        z=stats_at(t)
        if z is not None: candidates.append(z)
    cdf=pd.DataFrame(candidates)
    if cdf.empty or events.empty: return cdf
    out=[]
    for _,e in events.iterrows():
        pool=cdf[(cdf.month==e.month)&(cdf.weekday==e.weekday)&(cdf.hour==e.hour)]
        if pool.empty: pool=cdf[cdf.month==e.month]
        if pool.empty: continue
        sep=(pool.timestamp-pd.Timestamp(e.end)).abs().dt.total_seconds()/3600
        pool=pool[sep>=168] if (sep>=168).any() else pool
        chosen=pool.assign(score=(pool.baseline-float(e.baseline)).abs()).sort_values("score").head(max_controls)
        for _,c in chosen.iterrows():
            z=c.to_dict(); z["episode"]=e.episode; z["event_end"]=e.end; out.append(z)
    return pd.DataFrame(out)


def paired_effect(events: pd.DataFrame, controls: pd.DataFrame, metric: str, clean_col: str | None = None, reps: int = 5000) -> dict:
    e=events.copy()
    if clean_col and clean_col in e: e=e[e[clean_col].astype(bool)]
    e=e[e[metric].notna()].copy()
    cmetric = metric if metric.startswith("abs_delta") or metric.startswith("cum") else metric
    if cmetric.startswith("mean_"): cmetric="delta_"+cmetric[len("mean_"):]
    if cmetric not in controls: cmetric = metric if metric in controls else None
    if cmetric is None or controls.empty or e.empty: return {"n":0,"estimate":np.nan,"ci_low":np.nan,"ci_high":np.nan,"p_boot":np.nan,"p_t":np.nan}
    cm=controls.groupby("episode")[cmetric].mean(); e=e[e.episode.isin(cm.index)]
    if e.empty:return {"n":0,"estimate":np.nan,"ci_low":np.nan,"ci_high":np.nan,"p_boot":np.nan,"p_t":np.nan}
    dif=e[metric].to_numpy(float)-e.episode.map(cm).to_numpy(float); est=float(dif.mean())
    if len(dif)>1:
        b=np.array([RNG.choice(dif,len(dif),replace=True).mean() for _ in range(reps)]); ci=np.quantile(b,[.025,.975]); pb=float(2*min(np.mean(b<=0),np.mean(b>=0))); pt=float(stats.ttest_1samp(dif,0).pvalue); ps=float(stats.binomtest(int((dif>0).sum()),len(dif),.5).pvalue)
    else: ci=[np.nan,np.nan]; pb=pt=ps=np.nan
    return {"n":int(len(dif)),"estimate":est,"ci_low":float(ci[0]),"ci_high":float(ci[1]),"p_boot":pb,"p_t":pt,"p_sign":ps,"median":float(np.median(dif))}


def one_sample(tab: pd.DataFrame, metric: str, clean: str) -> dict:
    x=tab.loc[tab[clean].astype(bool),metric].dropna().to_numpy(float) if clean in tab else np.array([])
    if len(x)<2:return {"n":int(len(x)),"mean":np.nan,"ci_low":np.nan,"ci_high":np.nan,"p_t":np.nan,"p_sign":np.nan}
    ci=stats.t.interval(.95,len(x)-1,loc=float(x.mean()),scale=stats.sem(x)) if len(x)>1 else (np.nan,np.nan)
    return {"n":int(len(x)),"mean":float(x.mean()),"ci_low":float(ci[0]),"ci_high":float(ci[1]),"p_t":float(stats.ttest_1samp(x,0).pvalue),"p_sign":float(stats.binomtest(int((x>0).sum()),len(x),.5).pvalue),"median":float(np.median(x))}


def merge_ecrre(out_dir: Path, events: pd.DataFrame) -> pd.DataFrame:
    """Apply the leakage-safe OOF ECRRE path to the core event table."""
    p=ROOT/"results/archived/method/method_predictions_oof.csv"
    if not p.exists() or events.empty:return pd.DataFrame()
    x=pd.read_csv(p); x=x[x.method.eq("ECRRE")].copy()
    if x.empty:return pd.DataFrame()
    rows=[]
    for eid,g in x.groupby("event_id"):
        a=g[g.rel_hour.between(1,6)]; b=g[g.rel_hour.between(1,24)]; c=g[g.rel_hour.between(25,48)]
        rows.append({"event_id":str(eid),"n":len(g),"observed_mean_1_6":a.y.mean(),"ecrre_pred_mean_1_6":a.pred.mean(),"ecrre_gap_mean_1_6":(a.y-a.pred).mean(),"observed_mean_1_24":b.y.mean(),"ecrre_pred_mean_1_24":b.pred.mean(),"ecrre_gap_mean_1_24":(b.y-b.pred).mean(),"observed_mean_25_48":c.y.mean(),"ecrre_pred_mean_25_48":c.pred.mean(),"ecrre_gap_mean_25_48":(c.y-c.pred).mean(),"event_mae":np.abs(g.y-g.pred).mean()})
    z=pd.DataFrame(rows); z.to_csv(out_dir/"ecrre_core_event_use.csv",index=False); return z


def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--input",type=Path,default=ROOT/"data/processed/erco_hourly_feasible.csv"); ap.add_argument("--out",type=Path,default=ROOT/"results/reproduced/exploration/core_analysis"); args=ap.parse_args(); args.out.mkdir(parents=True,exist_ok=True)
    d=load_panel(args.input)
    # Exploratory threshold grid is fixed before reading outcome files.
    grid=[]; cache={}
    for tq in (.80,.85,.90,.925,.95):
        for dq in (.65,.70,.75,.80,.85,.90):
            e,m=event_table(d,tq,dq,"compound"); h,_=event_table(d,tq,dq,"hot_only"); cache[(tq,dq)]=(e,h,m)
            se=one_sample(e,"mean_1_24","clean_1_24"); sa=one_sample(e,"abs_delta_1_6","clean_1_6"); sh=one_sample(h,"mean_1_24","clean_1_24")
            grid.append({"temp_q":tq,"dew_q":dq,"temp_threshold":m["temp_threshold"],"dew_threshold":m["dew_threshold"],"strict_p95_p90_hours":m["strict_p95_p90_hours"],"episodes":len(e),"clean24":se["n"],"signed_mean_1_24":se["mean"],"signed_p_1_24":se["p_t"],"abs_mean_1_6":sa["mean"],"abs_p_1_6":sa["p_t"],"hot_episodes":len(h),"hot_signed_mean_1_24":sh["mean"],"hot_signed_p_1_24":sh["p_t"]})
    pd.DataFrame(grid).to_csv(args.out/"threshold_grid.csv",index=False)
    ev,hot,meta=cache[(.90,.75)]; controls=controls_fast(d,.90,.75,ev)
    ev.to_csv(args.out/"compound_events.csv",index=False); hot.to_csv(args.out/"hot_only_events.csv",index=False); controls.to_csv(args.out/"matched_controls.csv",index=False)
    effects=[]
    for metric,clean in [("mean_1_6","clean_1_6"),("mean_1_12","clean_1_12"),("mean_1_24","clean_1_24"),("mean_25_48","clean_25_48"),("cum_1_24","clean_1_24"),("abs_delta_1_6","clean_1_6"),("abs_delta_25_48","clean_25_48")]:
        z=paired_effect(ev,controls,metric,clean); z.update({"comparison":"compound_vs_matched_non_event","metric":metric}); effects.append(z)
        z=one_sample(ev,metric,clean); z.update({"comparison":"compound_vs_pre_baseline","metric":metric}); effects.append(z)
    # Match each compound event to one hot-only episode by calendar/baseline.
    pairs=[]
    for _,e in ev[ev.clean_1_24.astype(bool)].iterrows():
        pool=hot[hot.clean_1_24.astype(bool)&(hot.month==e.month)&(hot.weekday==e.weekday)&(hot.hour==e.hour)]
        if pool.empty: pool=hot[hot.clean_1_24.astype(bool)]
        if pool.empty:continue
        j=((pool.baseline-e.baseline).abs()+0.01*(pool.end-e.end).abs().dt.total_seconds().abs()/3600).idxmin(); h=hot.loc[j]
        for metric in ["mean_1_6","mean_1_24","mean_25_48","abs_delta_1_6"]:
            pairs.append({"episode":e.episode,"metric":metric,"compound":e[metric],"hot_only":h[metric],"difference":e[metric]-h[metric]})
    pairdf=pd.DataFrame(pairs); pairdf.to_csv(args.out/"compound_hot_only_pairs.csv",index=False)
    for metric,g in pairdf.groupby("metric"):
        x=g.difference.dropna().to_numpy(float); z={"comparison":"compound_vs_hot_only","metric":metric,"n":len(x),"estimate":float(x.mean()) if len(x) else np.nan,"ci_low":float(stats.t.interval(.95,len(x)-1,loc=x.mean(),scale=stats.sem(x))[0]) if len(x)>1 else np.nan,"ci_high":float(stats.t.interval(.95,len(x)-1,loc=x.mean(),scale=stats.sem(x))[1]) if len(x)>1 else np.nan,"p_t":float(stats.ttest_1samp(x,0).pvalue) if len(x)>1 else np.nan,"p_sign":float(stats.binomtest(int((x>0).sum()),len(x),.5).pvalue) if len(x)>1 else np.nan}; effects.append(z)
    pd.DataFrame(effects).to_csv(args.out/"effects.csv",index=False)
    # Robustness specifications, predeclared before looking at their p values.
    rob=[]
    for tq,dq,label in [(.90,.90,"P90xP90"),(.95,.85,"P95xP85"),(.85,.85,"P85xP85"),(.90,.70,"P90xP70"),(.80,.75,"P80xP75")]:
        e2, _, _ = cache[(tq,dq)]; z=one_sample(e2,"mean_1_24","clean_1_24"); z.update({"variant":label,"metric":"signed_mean_1_24"}); rob.append(z); z=one_sample(e2,"abs_delta_1_6","clean_1_6"); z.update({"variant":label,"metric":"abs_delta_1_6"}); rob.append(z)
    dc=d.copy(); lo,hi=dc.residual.quantile([.01,.99]); dc.residual=dc.residual.clip(lo,hi); ec,_=event_table(dc,.90,.75,"compound"); z=one_sample(ec,"mean_1_24","clean_1_24"); z.update({"variant":"winsor_p01_p99","metric":"signed_mean_1_24"}); rob.append(z)
    q=d[d.station_count.ge(d.station_count.median())].copy(); eq,_=event_table(q,.90,.75,"compound"); z=one_sample(eq,"mean_1_24","clean_1_24"); z.update({"variant":"station_count_at_or_above_median","metric":"signed_mean_1_24"}); rob.append(z)
    pd.DataFrame(rob).to_csv(args.out/"robustness.csv",index=False)
    # Independent validations: calendar halves, chronological test years, and
    # an event-id parity split.  These use the same estimand but no re-fitting.
    vals=[]
    for label,sub in [("2019_2021",ev[ev.year<=2021]),("2023_2024",ev[ev.year>=2023]),("even_event_index",ev.iloc[np.arange(len(ev))%2==0]),("odd_event_index",ev.iloc[np.arange(len(ev))%2==1])]:
        for metric,clean in [("mean_1_24","clean_1_24"),("abs_delta_1_6","clean_1_6"),("mean_25_48","clean_25_48")]:
            z=one_sample(sub,metric,clean); z.update({"validation":label,"metric":metric}); vals.append(z)
    pd.DataFrame(vals).to_csv(args.out/"independent_validation.csv",index=False)
    ecrre=merge_ecrre(args.out,ev)
    manifest={"input":str(args.input.resolve().relative_to(ROOT)),"rows":len(d),"primary_rule":"P90xP75","temp_threshold":meta["temp_threshold"],"dew_threshold":meta["dew_threshold"],"strict_p95_p90_hours":meta["strict_p95_p90_hours"],"compound_episodes":len(ev),"clean_1_24":int(ev.clean_1_24.sum()),"clean_1_48":int(ev.clean_1_24.sum()),"hot_only_episodes":len(hot),"matched_controls":len(controls),"ecrre_event_rows":len(ecrre)}
    (args.out/"manifest.json").write_text(json.dumps(manifest,indent=2,default=str),encoding="utf-8")
    print(json.dumps(manifest,ensure_ascii=False))


if __name__=="__main__": main()
