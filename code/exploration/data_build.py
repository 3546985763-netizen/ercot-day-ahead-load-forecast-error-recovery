#!/usr/bin/env python3
"""Build the ERCO event-time panel used by the post-heatwave residual study.

The script deliberately uses the raw, publicly archived EIA-930 balance files and
NOAA Global Hourly annual CSVs kept under ``data/raw``.  It does not fill missing
observations.  NOAA values are decoded from the documented ``value,quality``
representation, converted from UTC to America/Chicago, and collapsed to the
EIA hour-ending key using the last valid observation in each local hour.
"""

from __future__ import annotations

import csv
import json
import re
import zipfile
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "results/reproduced/exploration/strict_build"
PROCESSED.mkdir(parents=True, exist_ok=True)

STATIONS = {
    "72243012960": "Houston",
    "72254013904": "Austin",
    "72259003927": "Dallas_Fort_Worth",
    "72253012921": "San_Antonio",
    "72265023023": "Midland",
}


def _parse_weather_value(value: object) -> float:
    """Decode NOAA value fields such as ``+0278,1`` or ``99999,9``.

    TMP and DEW are in tenths of degrees C in the ISD CSV.  Missing values and
    sentinel values are returned as NaN.  The API occasionally emits a bare
    numeric value, which is handled as already scaled only when it is clearly
    within a plausible encoded range.
    """

    if value is None or (isinstance(value, float) and np.isnan(value)):
        return np.nan
    text = str(value).strip().strip('"')
    if not text or text.lower() in {"nan", "null", "none"}:
        return np.nan
    token = text.split(",", 1)[0].strip()
    try:
        raw = float(token)
    except ValueError:
        return np.nan
    if abs(raw) >= 90000:
        return np.nan
    # ISD's documented TMP/DEW encoding is tenths of degrees Celsius.
    return raw / 10.0


def _find_balance_member(zf: zipfile.ZipFile) -> str:
    members = [n for n in zf.namelist() if n.lower().endswith("balance.csv")]
    if not members:
        raise FileNotFoundError(f"No balance CSV in {zf.filename}")
    return members[0]


def read_eia_erco() -> pd.DataFrame:
    """Read ERCO balance rows from all valid 2019--2024 archive zips."""

    frames: list[pd.DataFrame] = []
    paths = sorted(RAW.glob("eia930-*.zip"))
    # 2024 half 2 has a retry file because the first parallel download was empty.
    paths += sorted(RAW.glob("eia930-2024half2_retry.zip"))
    seen_periods: set[str] = set()
    for path in paths:
        try:
            with zipfile.ZipFile(path) as zf:
                member = _find_balance_member(zf)
                with zf.open(member) as fh:
                    for chunk in pd.read_csv(fh, chunksize=250_000, low_memory=False):
                        ba_col = "Balancing Authority"
                        if ba_col not in chunk.columns:
                            continue
                        sub = chunk.loc[chunk[ba_col].astype(str).eq("ERCO")].copy()
                        if sub.empty:
                            continue
                        sub["source_file"] = path.name
                        frames.append(sub)
                # A non-empty archive is identified by its period in the member name.
                seen_periods.add(path.name)
        except (zipfile.BadZipFile, FileNotFoundError, EOFError):
            # Invalid/zero-byte downloads are recorded in data_inventory.md and skipped.
            continue

    if not frames:
        raise RuntimeError("No ERCO rows were found in data/raw EIA archives")
    eia = pd.concat(frames, ignore_index=True)
    eia = eia.rename(
        columns={
            "Balancing Authority": "ba",
            "Data Date": "data_date",
            "Local Time at End of Hour": "local_time_raw",
            "UTC Time at End of Hour": "utc_time_raw",
            "Demand Forecast (MW)": "forecast",
            "Demand (MW)": "demand",
            "Demand (MW) (Imputed)": "demand_imputed",
            "Demand (MW) (Adjusted)": "demand_adjusted",
        }
    )
    # EIA's local timestamps carry AM/PM and no timezone.  Localize with the
    # America/Chicago DST rules, retaining a UTC copy for auditing.
    eia["timestamp_local_naive"] = pd.to_datetime(eia["local_time_raw"], errors="coerce")
    eia["timestamp_local"] = eia["timestamp_local_naive"].dt.tz_localize(
        "America/Chicago", ambiguous="NaT", nonexistent="NaT"
    )
    eia["timestamp_utc"] = pd.to_datetime(eia["utc_time_raw"], errors="coerce", utc=True)
    # Prefer the UTC-derived local key when the local string is ambiguous at DST.
    utc_local = eia["timestamp_utc"].dt.tz_convert("America/Chicago")
    eia["timestamp_local"] = eia["timestamp_local"].fillna(utc_local)
    for col in ["demand", "forecast", "demand_imputed", "demand_adjusted"]:
        eia[col] = pd.to_numeric(eia[col], errors="coerce")
    eia = eia.loc[
        (eia["ba"] == "ERCO")
        & eia["timestamp_local"].notna()
        & eia["timestamp_utc"].notna()
        & eia["demand"].notna()
        & eia["forecast"].notna()
    ].copy()
    eia["date"] = eia["timestamp_local"].dt.date
    eia = eia.loc[
        (eia["timestamp_local"].dt.year.between(2019, 2024))
    ].copy()
    # Keep one row per hour.  If archives overlap, retain the latest source row
    # after sorting by source name; the raw files remain untouched for audit.
    eia = eia.sort_values(["timestamp_utc", "source_file"])
    eia = eia.drop_duplicates(subset=["timestamp_utc"], keep="last")
    eia["residual"] = eia["demand"] - eia["forecast"]
    eia["residual_pct"] = 100.0 * eia["residual"] / eia["demand"].replace(0, np.nan)
    keep = [
        "ba",
        "timestamp_local",
        "timestamp_utc",
        "demand",
        "forecast",
        "demand_imputed",
        "demand_adjusted",
        "residual",
        "residual_pct",
        "source_file",
    ]
    return eia[keep].sort_values("timestamp_local").reset_index(drop=True)


def _weather_files() -> list[Path]:
    # Use complete annual S3 files only.  The API aggregate files are retained
    # as provenance but are capped by the service and therefore not used here.
    return sorted(RAW.glob("noaa_*_*_s3.csv"))


def read_weather() -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for path in _weather_files():
        m = re.match(r"noaa_(\d+)_((?:2019|2020|2021|2022|2023|2024))_s3\.csv$", path.name)
        if not m:
            continue
        station = m.group(1)
        usecols = ["STATION", "DATE", "TMP", "DEW", "LATITUDE", "LONGITUDE"]
        try:
            raw = pd.read_csv(path, usecols=lambda c: c in usecols, low_memory=False)
        except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError):
            continue
        if raw.empty or not {"DATE", "TMP", "DEW"}.issubset(raw.columns):
            continue
        raw["timestamp_utc"] = pd.to_datetime(raw["DATE"], errors="coerce", utc=True)
        raw["timestamp_local"] = raw["timestamp_utc"].dt.tz_convert("America/Chicago")
        raw["temp_c_obs"] = raw["TMP"].map(_parse_weather_value)
        raw["dewpoint_c_obs"] = raw["DEW"].map(_parse_weather_value)
        raw = raw.loc[
            raw["timestamp_local"].notna()
            & raw["temp_c_obs"].notna()
            & raw["dewpoint_c_obs"].notna()
        ].copy()
        # Last valid observation in each local hour, matching the pre-registered
        # hour-ending rule in research_idea.md.
        # Floor in UTC to avoid ambiguous local 01:00 during the DST fall-back,
        # then convert the hour-end key back to America/Chicago.
        raw["timestamp_local"] = (
            raw["timestamp_utc"].dt.floor("h").dt.tz_convert("America/Chicago")
            + pd.Timedelta(hours=1)
        )
        raw["station"] = station
        raw = raw.sort_values("timestamp_utc").drop_duplicates(
            subset=["station", "timestamp_local"], keep="last"
        )
        frames.append(raw[["station", "timestamp_utc", "timestamp_local", "temp_c_obs", "dewpoint_c_obs"]])
    if not frames:
        raise RuntimeError("No complete NOAA annual CSVs found")
    weather = pd.concat(frames, ignore_index=True)
    weather = weather.sort_values(["timestamp_local", "station"])
    agg = (
        weather.groupby("timestamp_local", as_index=False)
        .agg(
            temp_c=("temp_c_obs", "mean"),
            dewpoint_c=("dewpoint_c_obs", "mean"),
            station_count=("station", "nunique"),
        )
    )
    return agg


def _episode_ids(flag: pd.Series, timestamps: pd.Series, prefix: str) -> tuple[pd.Series, pd.DataFrame]:
    """Assign IDs to contiguous hourly runs; retain only runs >= 2 hours."""

    flag = flag.fillna(False).astype(bool).to_numpy()
    ts = pd.to_datetime(timestamps)
    ids = np.full(len(flag), None, dtype=object)
    runs: list[dict] = []
    i = 0
    counter = 0
    while i < len(flag):
        if not flag[i]:
            i += 1
            continue
        start = i
        while i + 1 < len(flag) and flag[i + 1] and (ts.iloc[i + 1] - ts.iloc[i]) == pd.Timedelta(hours=1):
            i += 1
        end = i
        duration = end - start + 1
        if duration >= 2:
            counter += 1
            eid = f"{prefix}{counter:04d}"
            ids[start : end + 1] = eid
            runs.append(
                {
                    "event_id": eid,
                    "event_start": ts.iloc[start],
                    "event_end": ts.iloc[end],
                    "duration_hours": duration,
                }
            )
        i += 1
    return pd.Series(ids, index=timestamps.index, dtype="object"), pd.DataFrame(runs)


def make_events(panel: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    panel = panel.sort_values("timestamp_local").reset_index(drop=True)
    warm = panel["timestamp_local"].dt.month.between(5, 10)
    # Thresholds are estimated only on 2019--2022 warm-season observations,
    # leaving 2023--2024 available for a clean time-out validation.
    train = warm & panel["timestamp_local"].dt.year.between(2019, 2022)
    valid_weather = panel["station_count"].ge(2) & panel["temp_c"].notna() & panel["dewpoint_c"].notna()
    p95 = float(panel.loc[train & valid_weather, "temp_c"].quantile(0.95))
    p90 = float(panel.loc[train & valid_weather, "dewpoint_c"].quantile(0.90))
    panel["temp_p95"] = p95
    panel["dew_p90"] = p90
    joint_hour = warm & valid_weather & (panel["temp_c"] >= p95) & (panel["dewpoint_c"] >= p90)
    hot_only_hour = warm & valid_weather & (panel["temp_c"] >= p95) & (panel["dewpoint_c"] < p90)
    joint_ids, episodes = _episode_ids(joint_hour, panel["timestamp_local"], "HH")
    hot_ids, hot_episodes = _episode_ids(hot_only_hour, panel["timestamp_local"], "HO")
    panel["event_id"] = joint_ids
    panel["hot_only_event_id"] = hot_ids
    panel["hot_humid_event"] = panel["event_id"].notna()
    panel["hot_only_event"] = panel["hot_only_event_id"].notna()
    panel["event_end"] = pd.NaT
    panel["event_time_since_end"] = np.nan
    panel["post_event_window"] = False
    panel["window_censored"] = False

    event_rows: list[dict] = []
    timestamps = panel["timestamp_local"]
    for _, ep in episodes.iterrows():
        end = ep["event_end"]
        eid = ep["event_id"]
        event_mask = panel["event_id"].eq(eid)
        # A second event within 48 hours censors the tail at its onset.
        future = panel.loc[(timestamps > end) & (timestamps <= end + pd.Timedelta(hours=48))]
        next_event = future.loc[future["event_id"].notna(), "timestamp_local"]
        censor_end = next_event.min() if not next_event.empty else end + pd.Timedelta(hours=48)
        tail_mask = (timestamps > end) & (timestamps <= censor_end)
        panel.loc[tail_mask, "event_end"] = end
        panel.loc[tail_mask, "event_time_since_end"] = (
            (timestamps.loc[tail_mask] - end).dt.total_seconds() / 3600.0
        )
        panel.loc[tail_mask, "post_event_window"] = True
        if not next_event.empty:
            panel.loc[tail_mask, "window_censored"] = True
        pre = panel.loc[
            (timestamps < ep["event_start"])
            & (timestamps >= ep["event_start"] - pd.Timedelta(hours=24)),
            "residual",
        ].mean()
        tail = panel.loc[tail_mask & ~panel["window_censored"], ["event_time_since_end", "residual"]]
        r1 = tail.loc[tail["event_time_since_end"].between(1, 24), "residual"]
        r2 = tail.loc[tail["event_time_since_end"].between(25, 48), "residual"]
        event_rows.append(
            {
                **ep.to_dict(),
                "temp_p95": p95,
                "dew_p90": p90,
                "pre_event_residual_24h": pre,
                "post_residual_1_24_sum": r1.sum(min_count=1),
                "post_residual_1_24_mean": r1.mean(),
                "post_residual_25_48_sum": r2.sum(min_count=1),
                "post_residual_25_48_mean": r2.mean(),
                "post_hours_available": int(len(tail)),
                "censored": bool(not next_event.empty),
            }
        )
    panel["split"] = np.where(panel["timestamp_local"].dt.year <= 2022, "train", "time_holdout")
    events = pd.DataFrame(event_rows)
    return panel, events


def main() -> None:
    eia = read_eia_erco()
    weather = read_weather()
    panel = eia.merge(weather, on="timestamp_local", how="left", suffixes=("", "_weather"))
    panel, events = make_events(panel)
    # Make timestamps serialization-friendly while retaining local offset.
    for col in ["timestamp_local", "timestamp_utc", "event_end"]:
        if col in panel.columns:
            panel[col] = panel[col].apply(lambda x: x.isoformat() if pd.notna(x) else "")
    panel.to_csv(PROCESSED / "erco_event_hourly.csv", index=False)
    if not events.empty:
        for col in ["event_start", "event_end"]:
            events[col] = events[col].apply(lambda x: x.isoformat() if pd.notna(x) else "")
    events.to_csv(PROCESSED / "erco_events.csv", index=False)
    summary = {
        "eia_rows": int(len(eia)),
        "panel_rows": int(len(panel)),
        "event_count": int(len(events)),
        "censored_event_count": int(events.get("censored", pd.Series(dtype=bool)).sum()) if not events.empty else 0,
        "weather_station_hours": int(len(weather)),
        "weather_coverage_start": str(weather["timestamp_local"].min()) if len(weather) else None,
        "weather_coverage_end": str(weather["timestamp_local"].max()) if len(weather) else None,
        "temp_p95_train_2019_2022": float(panel["temp_p95"].dropna().iloc[0]) if panel["temp_p95"].notna().any() else None,
        "dew_p90_train_2019_2022": float(panel["dew_p90"].dropna().iloc[0]) if panel["dew_p90"].notna().any() else None,
        "post_window_rows": int(panel["post_event_window"].sum()),
    }
    (PROCESSED / "build_summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
