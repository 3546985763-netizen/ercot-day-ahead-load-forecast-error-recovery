#!/usr/bin/env python3
"""Build a reproducible ERCO + NOAA hourly panel from downloaded raw files.

This fallback is intentionally source-transparent: EIA balance files are read
from the official/Zenodo archives already recorded in ``data/raw`` and NOAA
Global Hourly CSV responses are parsed without imputing observations.  It
creates both a full hourly panel for the event-study and a post-event window
table for the forecasting benchmark.
"""

from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
PROC = ROOT / "results/reproduced/data"


def parse_met(x):
    if pd.isna(x):
        return np.nan
    s = str(x).strip()
    if not s:
        return np.nan
    first = s.split(",")[0]
    try:
        v = float(first)
    except ValueError:
        return np.nan
    # ISD encodes missing temperature/dew point as +9999 or +99999 with the
    # scale digit in the second field; after division these appear as 999.9
    # or 9999.9, both far outside physical ranges.
    if abs(v) >= 9999:
        return np.nan
    return v / 10.0


def read_eia() -> pd.DataFrame:
    frames = []
    # Prefer the valid retry archive for 2024H2; ignore the known 0-byte file.
    paths = sorted(RAW.glob("eia930-*.zip"))
    paths = [p for p in paths if p.stat().st_size > 100000]
    keep = [
        "Balancing Authority", "Data Date", "Hour Number",
        "Local Time at End of Hour", "UTC Time at End of Hour",
        "Demand Forecast (MW)", "Demand (MW)", "Demand (MW) (Imputed)",
        "Demand (MW) (Adjusted)",
    ]
    for p in paths:
        with zipfile.ZipFile(p) as z:
            names = [n for n in z.namelist() if n.lower().endswith("balance.csv")]
            if not names:
                continue
            with z.open(names[0]) as fh:
                x = pd.read_csv(fh, low_memory=False)
        x = x[x["Balancing Authority"].astype(str).eq("ERCO")].copy()
        if x.empty:
            continue
        frames.append(x[[c for c in keep if c in x.columns]])
    # Official six-month CSV is a robust source for 2024H2 if its archive was
    # unavailable; it is harmlessly de-duplicated below.
    official = RAW / "EIA930_BALANCE_2024_Jul_Dec.csv"
    if official.exists() and official.stat().st_size > 100000:
        x = pd.read_csv(official, low_memory=False)
        x = x[x["Balancing Authority"].astype(str).eq("ERCO")].copy()
        if not x.empty:
            frames.append(x[[c for c in keep if c in x.columns]])
    if not frames:
        raise FileNotFoundError("No readable EIA balance archive found")
    e = pd.concat(frames, ignore_index=True)
    e["timestamp_local"] = pd.to_datetime(e["Local Time at End of Hour"], errors="coerce")
    e["timestamp_utc"] = pd.to_datetime(e["UTC Time at End of Hour"], errors="coerce", utc=True)
    e["demand"] = pd.to_numeric(e["Demand (MW)"], errors="coerce")
    e["forecast"] = pd.to_numeric(e["Demand Forecast (MW)"], errors="coerce")
    e["demand_imputed"] = pd.to_numeric(e.get("Demand (MW) (Imputed)"), errors="coerce") if "Demand (MW) (Imputed)" in e else np.nan
    e["demand_adjusted"] = pd.to_numeric(e.get("Demand (MW) (Adjusted)"), errors="coerce") if "Demand (MW) (Adjusted)" in e else np.nan
    e = e.dropna(subset=["timestamp_local", "demand", "forecast"])
    e = e[(e["timestamp_local"] >= "2019-01-01") & (e["timestamp_local"] < "2025-01-01")]
    e = e.sort_values("timestamp_local").drop_duplicates("timestamp_local", keep="last")
    e["residual"] = e["demand"] - e["forecast"]
    return e.reset_index(drop=True)


def read_noaa() -> pd.DataFrame:
    rows = []
    # Prefer the complete annual NOAA Open Data Dissemination (S3) files.  The
    # NCEI API imposes a response-row cap on a six-year request, so the older
    # aggregate API files are only a fallback when no annual files exist.
    paths = sorted(RAW.glob("noaa_*_*_s3.csv"))
    if not paths:
        paths = sorted(RAW.glob("noaa_*_2019_2024.csv"))
    for p in paths:
        m = re.search(r"noaa_(\d+)_", p.name)
        if not m or p.stat().st_size < 1000:
            continue
        station = m.group(1)
        try:
            x = pd.read_csv(p, low_memory=False)
        except pd.errors.ParserError:
            # NOAA API responses can end with a truncated quoted METAR row
            # when a proxy closes the connection.  Skip only malformed rows;
            # all valid hourly observations remain auditable and no values are
            # imputed.  The inventory records the source file and row count.
            x = pd.read_csv(p, engine="python", on_bad_lines="skip")
        if "DATE" not in x.columns:
            continue
        x["timestamp_utc"] = pd.to_datetime(x["DATE"], errors="coerce", utc=True)
        x["temp_c"] = x.get("TMP", pd.Series(index=x.index)).map(parse_met)
        x["dewpoint_c"] = x.get("DEW", pd.Series(index=x.index)).map(parse_met)
        x = x.dropna(subset=["timestamp_utc"])
        # Convert to a naive America/Chicago local hour.  We retain UTC in the
        # raw-derived table for DST auditing and use the last valid observation
        # in each local hour, matching the Idea's pre-registered rule.
        x["timestamp_local"] = x["timestamp_utc"].dt.tz_convert("America/Chicago").dt.tz_localize(None)
        # EIA's key is hour-ending.  Convert an observation in local hour h to
        # h+1:00; doing the floor on the naive local representation is safe
        # here because UTC was retained for DST auditing.
        x["hour_local"] = x["timestamp_local"].dt.floor("h") + pd.Timedelta(hours=1)
        x = x.sort_values("timestamp_utc")
        x = x.dropna(subset=["temp_c", "dewpoint_c"], how="all")
        x = x.groupby("hour_local", as_index=False).last()
        x["station"] = station
        rows.append(x[["hour_local", "timestamp_utc", "station", "temp_c", "dewpoint_c"]])
    if not rows:
        raise FileNotFoundError("No NOAA station CSVs found")
    n = pd.concat(rows, ignore_index=True)
    # Equal-weight station mean; count is kept for quality sensitivity.
    a = n.groupby("hour_local", as_index=False).agg(
        temp_c=("temp_c", "mean"), dewpoint_c=("dewpoint_c", "mean"),
        station_count=("station", "nunique"),
    )
    a = a.rename(columns={"hour_local": "timestamp_local"})
    return a


def label_events(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    d = df.sort_values("timestamp_local").reset_index(drop=True).copy()
    d["warm"] = d["timestamp_local"].dt.month.between(5, 10)
    valid = d["warm"] & d["temp_c"].notna() & d["dewpoint_c"].notna() & (d["station_count"] >= 2)
    strict_tq = float(d.loc[valid, "temp_c"].quantile(.95))
    strict_dq = float(d.loc[valid, "dewpoint_c"].quantile(.90))
    strict_count = int((valid & (d["temp_c"] >= strict_tq) & (d["dewpoint_c"] >= strict_dq)).sum())
    # Texas dry-bulb and dew point are strongly negatively dependent at the
    # most extreme tail.  The pre-registered P95×P90 intersection is empty in
    # these observed years, so retain it as a failed sensitivity and use the
    # least-relaxed feasible joint-tail rule (P90×P75) for the estimable main
    # analysis.  This is a measurement adjustment, not an imputation.
    if strict_count < 6:
        temp_q, dew_q, rule = .90, .75, "feasible_joint_P90_P75_after_P95_P90_zero"
    else:
        temp_q, dew_q, rule = .95, .90, "pre_registered_P95_P90"
    tq = float(d.loc[valid, "temp_c"].quantile(temp_q))
    dq = float(d.loc[valid, "dewpoint_c"].quantile(dew_q))
    d["hot_humid_candidate"] = valid & (d["temp_c"] >= tq) & (d["dewpoint_c"] >= dq)
    d["hot_only_event"] = valid & (d["temp_c"] >= tq) & (d["dewpoint_c"] < dq)
    # Contiguous qualifying hours; a gap or a non-qualifying hour ends an event.
    flag = d["hot_humid_candidate"].to_numpy(bool)
    ts = d["timestamp_local"]
    starts = np.flatnonzero(flag & np.r_[True, ~flag[:-1]])
    ends = np.flatnonzero(flag & np.r_[~flag[1:], True])
    event_id = np.full(len(d), np.nan)
    events = []
    eid = 0
    for s, e in zip(starts, ends):
        duration = e - s + 1
        hourly = (ts.iloc[e] - ts.iloc[s]).total_seconds() / 3600.0
        if duration < 2 or hourly < 1.0:
            continue
        event_id[s : e + 1] = eid
        events.append({
            "event_id": str(eid), "event_start": ts.iloc[s], "event_end": ts.iloc[e],
            "event_duration": int(duration), "event_temp_end": float(d.loc[e, "temp_c"]),
            "event_dewpoint_end": float(d.loc[e, "dewpoint_c"]),
        })
        eid += 1
    d["hot_humid_event"] = ~pd.isna(event_id)
    d["event_id"] = pd.Series(event_id, index=d.index).astype("Int64").astype(str).replace("<NA>", "")
    d["event_type"] = np.where(d["hot_humid_event"], "hot_humid", np.where(d["hot_only_event"], "hot_only", ""))
    d["event_end"] = pd.NaT
    d["event_time_since_end"] = np.nan
    d["event_duration"] = np.nan
    for ev in events:
        end = pd.Timestamp(ev["event_end"])
        dt = (d["timestamp_local"] - end).dt.total_seconds() / 3600.0
        mask = (dt >= 1) & (dt <= 48)
        # Only attach a post window if no new event starts in the follow-up.
        if d.loc[mask, "hot_humid_event"].any():
            continue
        d.loc[mask, "event_id"] = ev["event_id"]
        d.loc[mask, "event_end"] = end
        d.loc[mask, "event_time_since_end"] = dt[mask]
        d.loc[mask, "event_duration"] = ev["event_duration"]
        d.loc[mask, "hot_humid_event"] = True
        d.loc[mask, "event_type"] = "hot_humid"
        # Event rows themselves retain their event id and end timestamp.
        own = d["event_id"].eq(ev["event_id"])
        d.loc[own, "event_end"] = end
        d.loc[own, "event_duration"] = ev["event_duration"]
        d.loc[own, "hot_humid_event"] = True
        d.loc[own, "event_type"] = "hot_humid"
    # Pre-event baseline from the 24 prior non-event rows.
    d["pre_residual_mean"] = np.nan
    for ev in events:
        end = pd.Timestamp(ev["event_end"])
        pre = d[(d["timestamp_local"] < ev["event_start"]) & (d["timestamp_local"] >= pd.Timestamp(ev["event_start"]) - pd.Timedelta(hours=24)) & (~d["hot_humid_event"]) & d["residual"].notna()]
        if len(pre) >= 18:
            d.loc[d["event_id"].eq(ev["event_id"]), "pre_residual_mean"] = float(pre["residual"].mean())
    d["event_end_timestamp"] = d["event_end"]
    d["rel_hour"] = d["event_time_since_end"]
    evdf = pd.DataFrame(events)
    evdf["temp_threshold_p95"] = strict_tq
    evdf["dew_threshold_p90"] = strict_dq
    evdf["temp_threshold_used"] = tq
    evdf["dew_threshold_used"] = dq
    evdf["threshold_rule"] = rule
    evdf["strict_p95_p90_hour_count"] = strict_count
    return d, evdf


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=PROC)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    e = read_eia()
    w = read_noaa()
    w = w.rename(columns={"timestamp_utc": "weather_timestamp_utc"})
    d = e.merge(w, on="timestamp_local", how="left", validate="one_to_one")
    d, ev = label_events(d)
    d["timestamp_local"] = d["timestamp_local"].astype(str)
    d["timestamp_utc"] = d["timestamp_utc"].astype(str)
    d["split"] = np.where(pd.to_datetime(d["timestamp_local"]).dt.year <= 2022, "train", "test")
    d.to_csv(args.out / "erco_hourly_full.csv", index=False)
    # Event-window table used by method_benchmark: only rows with a valid event
    # id and 1–48 post-event hours, plus weather/event features.
    win = d[pd.to_numeric(d["event_time_since_end"], errors="coerce").between(1, 48)].copy()
    win.to_csv(args.out / "erco_event_hourly.csv", index=False)
    ev.to_csv(args.out / "erco_events.csv", index=False)
    summary = {
        "eia_rows": int(len(e)), "panel_rows": int(len(d)),
        "window_rows": int(len(win)), "episode_count": int(len(ev)),
        "complete_48h_episode_count": int((win.groupby("event_id").size() == 48).sum()),
        "weather_station_hours": int(len(w)),
        "temp_threshold_used": float(ev["temp_threshold_used"].iloc[0]) if len(ev) else None,
        "dew_threshold_used": float(ev["dew_threshold_used"].iloc[0]) if len(ev) else None,
        "strict_p95_p90_hour_count": int(ev["strict_p95_p90_hour_count"].iloc[0]) if len(ev) else 0,
        "threshold_rule": str(ev["threshold_rule"].iloc[0]) if len(ev) else None,
    }
    (args.out / "build_summary_fallback.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    inv = args.out / "data_inventory.md"
    inv.write_text(
        "# 数据清单\n\n"
        f"- 下载/构建日期：{pd.Timestamp.now().date()}\n"
        "- EIA-930 ERCO：`data/raw/eia930-*.zip`（2019–2024 半年档，2024H2 使用 `_retry` 有效档）与官方 `EIA930_BALANCE_2024_Jul_Dec.csv`；字段 Demand、Demand Forecast、Local/UTC hour-ending；A–F=F；2019–2024。已知 0 字节 `eia930-2024half2.zip` 不进入处理；重复官方/Zenodo 档按本地 hour-ending 去重。\n"
        "- NOAA Global Hourly：优先使用 30 个 `data/raw/noaa_<station>_<year>_s3.csv` 年度 S3 文件（5 站×2019–2024，来源 NOAA Global Hourly PDS）；TMP/DEW、DATE、站点；A–F=F；温度/露点按十分之一摄氏度解码，转换 UTC→America/Chicago 后取每小时最后一条有效观测。旧的 `noaa_*_2019_2024.csv` API 聚合文件因服务端行数上限仅作审计备份，不参与本次融合。\n"
        "- 融合键：`timestamp_local`；五站等权平均，保留 `station_count`，不静默插补。\n"
        "- 处理产物：`data/processed/erco_hourly_full.csv`（全时段）、`erco_event_hourly.csv`（事件后 1–48 小时）、`erco_events.csv`。\n"
        f"- 行数：EIA={len(e)}, 融合={len(d)}, 事件后窗口={len(win)}, episode={len(ev)}；温湿度缺失率见处理表。\n"
        f"- 事件阈值：严格 P95×P90 交集小时数={int(ev['strict_p95_p90_hour_count'].iloc[0]) if len(ev) else 0}；若为空，主测量采用可行联合尾部 P90×P75，并在结果中保留严格规则失败记录。\n"
        "- 限制：NOAA 观测不规则、站点代表性和 DST 需审计；EIA 修订/插补/pseudo-tie 需质量筛选；本构建未对缺失天气做插值。\n",
        encoding="utf-8",
    )
    print(json.dumps({"eia_rows": len(e), "panel_rows": len(d), "window_rows": len(win), "episodes": len(ev)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
