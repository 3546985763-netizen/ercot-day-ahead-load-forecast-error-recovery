#!/usr/bin/env python3
"""Benchmark event-time residual forecasts and the ECRRE method.

The script is deliberately self contained so that the method comparison can be
re-run after the raw-data construction.  It uses event-grouped out-of-fold
predictions (no rows from one event are split across train and test) and writes
all predictions, metrics, bootstrap intervals, and ablations to ``results/``.

ECRRE = Event-Conditioned Robust Recovery Ensemble.  It combines a robust
event-type x event-time profile (median with empirical-Bayes shrinkage) with a
weather-aware random-forest residual learner and a small absolute-loss
gradient correction.  A phase gate is calibrated by inner episode-grouped
cross-validation, never using the outer test episode.
"""

from __future__ import annotations

import argparse
import json
import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import HuberRegressor, LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "processed" / "erco_event_hourly.csv"
RESULTS = ROOT / "results/reproduced/method_optional"


def _truthy(s: pd.Series) -> pd.Series:
    if pd.api.types.is_bool_dtype(s):
        return s.fillna(False)
    return s.astype(str).str.lower().isin({"1", "true", "yes", "y", "t"})


def load_data(path: Path, include_censored: bool = False) -> pd.DataFrame:
    """Load a post-event table from either data builder.

    The strict builder keeps a full hourly panel and leaves ``event_id`` empty
    on many post-event rows; the feasible fallback writes only the 1--48 hour
    windows.  We therefore reconstruct a stable episode key from
    ``event_end`` before filtering rows and retain a provenance flag for
    censored windows.
    """
    df = pd.read_csv(path)
    # Accept the names produced by data_build.py and a few transparent aliases.
    aliases = {
        "residual": "residual",
        "e_t": "residual",
        "error": "residual",
        "actual_minus_forecast": "residual",
        "event_time_since_end": "rel_hour",
        "relative_hour": "rel_hour",
        "hours_since_end": "rel_hour",
        "temperature_c": "temp_c",
        "tmp_c": "temp_c",
        "dew_c": "dewpoint_c",
        "dew_point_c": "dewpoint_c",
    }
    for old, new in list(aliases.items()):
        if old in df.columns and new not in df.columns:
            df[new] = df[old]
    required = {"residual", "rel_hour"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Input {path} is missing required columns: {sorted(missing)}")
    df = df.copy()
    # Keep a type map from the unfiltered panel.  Some builders mark event type
    # only on the hot-hour rows, while post rows carry the event end timestamp.
    type_by_end: Dict[str, str] = {}
    if "event_end" in df.columns:
        end_raw = pd.to_datetime(df["event_end"], errors="coerce", utc=True)
        for key, g in df.assign(_end_key=end_raw).groupby("_end_key", dropna=True):
            typ = None
            if "event_type" in g.columns:
                vals = g["event_type"].dropna().astype(str)
                vals = vals.loc[~vals.str.lower().isin({"", "nan", "none", "na"})]
                if len(vals):
                    typ = vals.iloc[0]
            # A post-event table may intentionally clear the hot-hour boolean
            # flags, but a populated event_id still denotes the compound event
            # whose end timestamp defines this recovery window.
            if typ is None and "event_id" in g.columns:
                ids = g["event_id"].astype(str)
                if (~ids.str.lower().isin({"", "nan", "none", "na"})).any():
                    typ = "hot_humid"
            if typ is None and "hot_humid_event" in g.columns and _truthy(g["hot_humid_event"]).any():
                typ = "hot_humid"
            elif typ is None and "hot_only_event" in g.columns and _truthy(g["hot_only_event"]).any():
                typ = "hot_only"
            if typ is not None:
                type_by_end[str(key)] = typ
    df["residual"] = pd.to_numeric(df["residual"], errors="coerce")
    df["rel_hour"] = pd.to_numeric(df["rel_hour"], errors="coerce")
    df = df.loc[df["residual"].notna() & df["rel_hour"].notna()].copy()
    # The target window is the pre-registered post-event 1--48-hour path.
    df = df.loc[df["rel_hour"].between(1, 48)].copy()
    if "post_event_window" in df.columns:
        df = df.loc[_truthy(df["post_event_window"])].copy()
    if "window_censored" not in df.columns:
        df["window_censored"] = False
    else:
        df["window_censored"] = _truthy(df["window_censored"])
    if not include_censored:
        df = df.loc[~df["window_censored"]].copy()
    if "event_id" not in df.columns:
        df["event_id"] = ""
    existing = df["event_id"].astype(str).replace({"nan": "", "None": "", "NA": ""})
    if "event_end" in df.columns:
        end_key = pd.to_datetime(df["event_end"], errors="coerce", utc=True)
        # Event-end keys are unique across episodes and are present on both
        # strict-builder and fallback post rows.  Prefixing avoids collisions
        # with integer IDs from the fallback table.
        derived = end_key.map(lambda x: f"END_{x.isoformat()}" if pd.notna(x) else "")
    else:
        derived = pd.Series("", index=df.index)
    df["event_id"] = np.where(derived.astype(str).ne(""), derived, "ID_" + existing)
    df = df.loc[~df["event_id"].isin({"", "ID_", "nan", "None", "NA"})].copy()
    if "event_type" not in df.columns:
        df["event_type"] = ""
    # Fill event type from the unfiltered event-end map before falling back to
    # row-level boolean flags.
    if "event_end" in df.columns:
        end_key = pd.to_datetime(df["event_end"], errors="coerce", utc=True).astype(str)
        mapped = end_key.map(type_by_end)
        df["event_type"] = df["event_type"].where(
            ~df["event_type"].astype(str).str.lower().isin({"", "nan", "none", "na"}), mapped
        )
    if df["event_type"].astype(str).str.lower().isin({"", "nan", "none", "na"}).all():
        if "hot_humid_event" in df.columns and "hot_only_event" in df.columns:
            hh = _truthy(df["hot_humid_event"])
            ho = _truthy(df["hot_only_event"])
            df["event_type"] = np.select([hh, ho], ["hot_humid", "hot_only"], default="other")
        elif "hot_humid_event" in df.columns:
            df["event_type"] = np.where(_truthy(df["hot_humid_event"]), "hot_humid", "other")
        elif "hot_only_event" in df.columns:
            df["event_type"] = np.where(_truthy(df["hot_only_event"]), "hot_only", "other")
        else:
            df["event_type"] = "event"
    df["event_type"] = df["event_type"].fillna("event").astype(str)
    # Normalize common weather/time fields.  Missing weather is allowed and is
    # imputed inside each fold rather than silently dropping an event.
    for c in ["temp_c", "dewpoint_c", "station_count", "event_duration", "pre_residual_mean"]:
        if c not in df.columns:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce")
    if "timestamp_local" in df.columns:
        # Mixed CST/CDT offsets otherwise produce an object dtype and break
        # ``.dt`` access.  UTC round-tripping gives one unambiguous chronology.
        ts = pd.to_datetime(df["timestamp_local"], errors="coerce", utc=True).dt.tz_convert("America/Chicago").dt.tz_localize(None)
    elif "timestamp" in df.columns:
        ts = pd.to_datetime(df["timestamp"], errors="coerce", utc=True).dt.tz_convert("America/Chicago").dt.tz_localize(None)
    else:
        ts = pd.Series(pd.NaT, index=df.index)
    df["hour"] = ts.dt.hour.fillna(0).astype(int)
    df["month"] = ts.dt.month.fillna(7).astype(int)
    df["dow"] = ts.dt.dayofweek.fillna(0).astype(int)
    df["event_type"] = df["event_type"].replace({"True": "hot_humid", "False": "hot_only"})
    # Numeric event-time features make the classical models comparable.
    df["rel_hour_sq"] = df["rel_hour"] ** 2
    df["near_end"] = np.exp(-df["rel_hour"].clip(lower=0) / 24.0)
    # If event-end weather/baseline are not supplied, derive group constants
    # from the post-event rows without using the target residual.
    for c in ["temp_c", "dewpoint_c"]:
        endcol = f"{c}_end"
        if endcol not in df.columns:
            # Most data builders include end values; the fallback is the first
            # available weather value per event, never a target-derived value.
            df[endcol] = df.groupby("event_id")[c].transform("first")
        else:
            df[endcol] = pd.to_numeric(df[endcol], errors="coerce")
        df[f"{c}_relax"] = df[c] - df[endcol]
    if "event_duration" not in df.columns or df["event_duration"].isna().all():
        # Duration is optional; a missing duration is represented by zero and
        # an indicator lets the model distinguish it from a measured zero.
        df["event_duration"] = 0.0
    df["event_duration_missing"] = df["event_duration"].isna().astype(float)
    df["event_duration"] = df["event_duration"].fillna(0.0)
    if "pre_residual_mean" not in df.columns or df["pre_residual_mean"].isna().all():
        # Do not use the target to manufacture a feature.  A data builder may
        # provide this from pre-event hours; otherwise the neutral value is 0.
        df["pre_residual_mean"] = 0.0
    df["pre_residual_mean"] = df["pre_residual_mean"].fillna(0.0)
    # A chronology is useful for the time-out evaluation; if event_end is not
    # present, the first timestamp in each event is used.
    if "event_end_timestamp" in df.columns:
        event_ts = pd.to_datetime(df["event_end_timestamp"], errors="coerce", utc=True)
    elif "event_end" in df.columns:
        event_ts = pd.to_datetime(df["event_end"], errors="coerce", utc=True)
    else:
        event_ts = ts
    df["event_order_time"] = event_ts
    event_order = (
        df.groupby("event_id", as_index=False)["event_order_time"]
        .min()
        .sort_values(["event_order_time", "event_id"], na_position="last")
    )
    order_map = {e: i for i, e in enumerate(event_order["event_id"])}
    df["event_order"] = df["event_id"].map(order_map).fillna(0).astype(int)
    return df.reset_index(drop=True)


NUMERIC_FEATURES = [
    "rel_hour",
    "rel_hour_sq",
    "near_end",
    "temp_c",
    "dewpoint_c",
    "temp_c_relax",
    "dewpoint_c_relax",
    "event_duration",
    "event_duration_missing",
    "pre_residual_mean",
    "hour",
    "month",
    "dow",
    "station_count",
]
CATEGORICAL_FEATURES = ["event_type"]


def feature_frame(df: pd.DataFrame, include_weather: bool = True) -> pd.DataFrame:
    cols = list(NUMERIC_FEATURES)
    if not include_weather:
        cols = [c for c in cols if c not in {"temp_c", "dewpoint_c", "temp_c_relax", "dewpoint_c_relax", "station_count"}]
    work = df.copy()
    # Permit direct use by callers that construct a minimal event table rather
    # than passing through load_data().  Missing engineered fields are neutral.
    rel = pd.to_numeric(work["rel_hour"], errors="coerce") if "rel_hour" in work else pd.Series(0.0, index=work.index)
    if "rel_hour_sq" not in work:
        work["rel_hour_sq"] = rel ** 2
    if "near_end" not in work:
        work["near_end"] = np.exp(-rel.clip(lower=0) / 24.0)
    for c in cols:
        if c not in work:
            work[c] = 0.0
    for c in CATEGORICAL_FEATURES:
        if c not in work:
            work[c] = "event"
    out = work[cols + CATEGORICAL_FEATURES].copy()
    for c in cols:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    out[CATEGORICAL_FEATURES] = out[CATEGORICAL_FEATURES].fillna("missing").astype(str)
    return out


def _one_hot_pipeline(model, include_weather=True):
    # sparse_output is only available in newer sklearn versions.
    try:
        enc = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    except TypeError:
        enc = OneHotEncoder(handle_unknown="ignore", sparse=False)
    from sklearn.compose import ColumnTransformer

    num_cols = list(NUMERIC_FEATURES)
    if not include_weather:
        num_cols = [c for c in num_cols if c not in {"temp_c", "dewpoint_c", "temp_c_relax", "dewpoint_c_relax", "station_count"}]
    pre = ColumnTransformer(
        [("num", SimpleImputer(strategy="median"), num_cols),
         ("cat", make_pipeline(SimpleImputer(strategy="most_frequent"), enc), CATEGORICAL_FEATURES)],
        remainder="drop",
    )
    return make_pipeline(pre, model)


class GlobalMean:
    name = "GlobalMean"

    def fit(self, x, y, raw=None):
        self.mu_ = float(np.nanmean(y)) if len(y) else 0.0
        return self

    def predict(self, x, raw=None):
        n = len(raw) if raw is not None else len(x)
        return np.full(n, self.mu_, dtype=float)


class RelativeHourProfile:
    name = "RelativeHourProfile"

    def fit(self, x, y, raw=None):
        tmp = pd.DataFrame({"rel": raw["rel_hour"].to_numpy(), "y": np.asarray(y, float)})
        self.mu_ = float(np.nanmean(tmp["y"])) if len(tmp) else 0.0
        self.profile_ = tmp.groupby("rel")["y"].mean().to_dict()
        return self

    def predict(self, x, raw=None):
        return np.array([self.profile_.get(v, self.mu_) for v in raw["rel_hour"]], dtype=float)


class EventTypeProfile:
    name = "EventTypeRelativeProfile"

    def fit(self, x, y, raw=None):
        tmp = pd.DataFrame({"typ": raw["event_type"].astype(str).to_numpy(), "rel": raw["rel_hour"].to_numpy(), "y": np.asarray(y, float)})
        self.mu_ = float(np.nanmean(tmp["y"])) if len(tmp) else 0.0
        self.profile_ = tmp.groupby(["typ", "rel"])["y"].agg(["mean", "count"]).to_dict("index")
        self.type_profile_ = tmp.groupby("typ")["y"].mean().to_dict()
        return self

    def predict(self, x, raw=None):
        out = []
        for typ, rel in zip(raw["event_type"].astype(str), raw["rel_hour"]):
            cell = self.profile_.get((typ, rel))
            if cell is not None:
                out.append(float(cell["mean"]))
            else:
                out.append(float(self.type_profile_.get(typ, self.mu_)))
        return np.asarray(out)


class SkModel:
    def __init__(self, name, model, include_weather=True):
        self.name = name
        self.model = model
        self.include_weather = include_weather

    def fit(self, x, y, raw=None):
        self.model.fit(feature_frame(raw, include_weather=self.include_weather), y)
        return self

    def predict(self, x, raw=None):
        return np.asarray(self.model.predict(feature_frame(raw, include_weather=self.include_weather)), dtype=float)


class ECRRE:
    """Event-Conditioned Robust Recovery Ensemble (ECRRE).

    The method combines a median recovery profile (empirical-Bayes shrunk in
    each event-type x relative-hour cell) with a weather-aware random-forest
    residual learner.  The profile is deliberately robust to telemetry spikes,
    while the forest can use event duration, pre-event residual level and
    weather relaxation.  A phase-specific gate is learned with *inner grouped
    cross-validation* on the training episodes, so the outer OOF score never
    uses a test episode to choose the blend.  This is the key distinction from
    simply averaging a profile and a tree model.
    """

    name = "ECRRE"

    def __init__(self, use_profile=True, use_weather=True, dynamic_gate=True, profile_stat="median"):
        self.use_profile = use_profile
        self.use_weather = use_weather
        self.dynamic_gate = dynamic_gate
        self.profile_stat = profile_stat

    @staticmethod
    def _phase(rel):
        rel = float(rel)
        if rel <= 3:
            return "01_03"
        if rel <= 6:
            return "04_06"
        if rel <= 12:
            return "07_12"
        if rel <= 24:
            return "13_24"
        return "25_48"

    @staticmethod
    def _profile_fit(raw, y, profile_stat="median", kappa=12.0):
        y = np.asarray(y, float)
        glob = float(np.nanmedian(y)) if len(y) else 0.0
        key = list(zip(raw["event_type"].astype(str), raw["rel_hour"].astype(float)))
        tmp = pd.DataFrame({"key": key, "y": y})
        agg = tmp.groupby("key")["y"].agg([profile_stat, "count"])
        prof, counts = {}, {}
        for k, row in agg.iterrows():
            n = float(row["count"])
            prof[k] = (n * float(row[profile_stat]) + kappa * glob) / (n + kappa)
            counts[k] = n
        return glob, prof, counts

    @staticmethod
    def _profile_predict(raw, glob, prof):
        return np.asarray([
            prof.get((str(t), float(r)), glob)
            for t, r in zip(raw["event_type"].astype(str), raw["rel_hour"].astype(float))
        ], dtype=float)

    def _make_rf(self):
        # A smaller forest than the six-method baseline keeps the nested gate
        # affordable while preserving nonlinear weather interactions.
        return _one_hot_pipeline(RandomForestRegressor(
            n_estimators=120, max_depth=10, min_samples_leaf=8,
            max_features=0.8, random_state=17, n_jobs=-1,
        ), include_weather=self.use_weather)

    def _calibrate_phase_gate(self, raw, y):
        """Estimate RF weights from episode-grouped inner predictions."""
        phases = ["01_03", "04_06", "07_12", "13_24", "25_48"]
        # Equal weighting is the conservative fallback for very small panels.
        weights = {p: 0.5 for p in phases}
        events = raw["event_id"].astype(str).to_numpy()
        unique_events = pd.unique(events)
        if len(unique_events) < 4:
            return weights
        n_inner = min(3, len(unique_events))
        splitter = GroupKFold(n_splits=n_inner)
        records = []
        for tri, vai in splitter.split(raw, y, groups=events):
            train_raw, valid_raw = raw.iloc[tri], raw.iloc[vai]
            glob, prof, _ = self._profile_fit(train_raw, y[tri], self.profile_stat)
            pp = self._profile_predict(valid_raw, glob, prof)
            rf = self._make_rf()
            rf.fit(feature_frame(train_raw, include_weather=self.use_weather), y[tri])
            rp = np.asarray(rf.predict(feature_frame(valid_raw, include_weather=self.use_weather)), dtype=float)
            for phase in phases:
                m = valid_raw["rel_hour"].map(self._phase).eq(phase).to_numpy()
                if m.any():
                    records.append({
                        "phase": phase,
                        "profile_mae": float(np.mean(np.abs(y[vai][m] - pp[m]))),
                        "rf_mae": float(np.mean(np.abs(y[vai][m] - rp[m]))),
                        "n": int(m.sum()),
                    })
        if not records:
            return weights
        cv = pd.DataFrame(records)
        for phase, g in cv.groupby("phase"):
            # Positive difference means RF is better.  A smooth tanh keeps the
            # gate away from brittle 0/1 selections in sparse phases.
            diff = float(g["profile_mae"].mean() - g["rf_mae"].mean())
            raw_w = 0.5 + 0.42 * np.tanh(diff / 300.0)
            support = float(g["n"].sum())
            shrink = min(1.0, support / 120.0)
            weights[phase] = float(0.5 + shrink * (raw_w - 0.5))
        return weights

    def fit(self, x, y, raw=None):
        raw = raw.copy()
        y = np.asarray(y, float)
        self.global_, self.profile_, self.counts_ = self._profile_fit(raw, y, self.profile_stat)
        self.phase_weights_ = self._calibrate_phase_gate(raw, y)
        self.rf_ = self._make_rf()
        self.rf_.fit(feature_frame(raw, include_weather=self.use_weather), y)
        # Optional robust absolute-loss component is retained as a small
        # correction for extreme spikes; it is never used to select the gate.
        hgb = HistGradientBoostingRegressor(
            loss="absolute_error", learning_rate=0.045, max_iter=160,
            max_leaf_nodes=15, min_samples_leaf=10, l2_regularization=2.0,
            random_state=17,
        )
        xh = feature_frame(raw, include_weather=self.use_weather).copy()
        cats = sorted(xh["event_type"].astype(str).unique())
        self.cat_map_ = {v: i for i, v in enumerate(cats)}
        xh["event_type_code"] = xh["event_type"].astype(str).map(self.cat_map_).fillna(-1).astype(float)
        xh = xh.drop(columns=["event_type"])
        self.hgb_columns_ = xh.columns.tolist()
        self.hgb_imputer_ = SimpleImputer(strategy="median")
        self.hgb_ = hgb.fit(self.hgb_imputer_.fit_transform(xh), y)
        self.y_lo_, self.y_hi_ = np.nanquantile(y, [0.005, 0.995]) if len(y) else (-np.inf, np.inf)
        return self

    def _hgb_predict(self, raw):
        xh = feature_frame(raw, include_weather=self.use_weather).copy()
        xh["event_type_code"] = xh["event_type"].astype(str).map(self.cat_map_).fillna(-1).astype(float)
        xh = xh.drop(columns=["event_type"])
        for c in self.hgb_columns_:
            if c not in xh:
                xh[c] = np.nan
        return np.asarray(self.hgb_.predict(self.hgb_imputer_.transform(xh[self.hgb_columns_])), dtype=float)

    def predict(self, x, raw=None):
        raw = raw.copy()
        rf_pred = np.asarray(self.rf_.predict(feature_frame(raw, include_weather=self.use_weather)), dtype=float)
        if not self.use_profile:
            # Profile ablation keeps the weather learner and robust correction;
            # only the event-conditioned profile is removed.
            hgb_pred = self._hgb_predict(raw)
            out = 0.84 * rf_pred + 0.16 * hgb_pred
            return np.clip(out, self.y_lo_, self.y_hi_)
        prof = self._profile_predict(raw, self.global_, self.profile_)
        if self.dynamic_gate:
            w = np.asarray([self.phase_weights_.get(self._phase(r), 0.5) for r in raw["rel_hour"]], dtype=float)
        else:
            w = np.full(len(raw), 0.5, dtype=float)
        # A small absolute-loss correction protects against RF extrapolation
        # when weather is far outside the training support; its weight is fixed
        # before looking at the held-out rows.
        hgb_pred = self._hgb_predict(raw)
        out = 0.84 * (w * rf_pred + (1.0 - w) * prof) + 0.16 * hgb_pred
        return np.clip(out, self.y_lo_, self.y_hi_)


def make_methods() -> Dict[str, object]:
    return {
        "GlobalMean": GlobalMean(),
        "RelativeHourProfile": RelativeHourProfile(),
        "EventTypeRelativeProfile": EventTypeProfile(),
        "OLS": SkModel("OLS", _one_hot_pipeline(LinearRegression())),
        "RandomForest": SkModel("RandomForest", _one_hot_pipeline(RandomForestRegressor(
            n_estimators=220, max_depth=12, min_samples_leaf=5, max_features=0.75,
            random_state=17, n_jobs=-1,
        ))),
        "HistGradientBoosting": SkModel("HistGradientBoosting", _one_hot_pipeline(HistGradientBoostingRegressor(
            loss="squared_error", learning_rate=0.055, max_iter=220,
            max_leaf_nodes=15, min_samples_leaf=10, l2_regularization=1.0,
            random_state=17,
        ))),
        "ECRRE": ECRRE(),
    }


def metrics(y, pred) -> Dict[str, float]:
    y = np.asarray(y, float)
    pred = np.asarray(pred, float)
    sign_acc = float(np.mean(np.sign(y) == np.sign(pred))) if len(y) else float("nan")
    return {
        "MAE": float(mean_absolute_error(y, pred)),
        "RMSE": float(np.sqrt(mean_squared_error(y, pred))),
        "R2": float(r2_score(y, pred)) if np.nanstd(y) > 0 else float("nan"),
        "SignAccuracy": sign_acc,
        "MeanError": float(np.mean(pred - y)),
        "MeanObservedResidual": float(np.mean(y)),
    }


def event_bootstrap(predictions: pd.DataFrame, method: str, B: int = 800, seed: int = 17) -> Dict[str, float]:
    p = predictions.loc[predictions["method"] == method].copy()
    event_mae = p.groupby("event_id").apply(lambda g: float(np.mean(np.abs(g["y"] - g["pred"]))))
    if len(event_mae) < 2:
        return {"method": method, "event_n": int(len(event_mae)), "mae_ci_low": np.nan, "mae_ci_high": np.nan, "mae_boot_sd": np.nan}
    rng = np.random.default_rng(seed)
    vals = event_mae.to_numpy(float)
    boots = np.array([np.mean(vals[rng.integers(0, len(vals), len(vals))]) for _ in range(B)])
    return {"method": method, "event_n": int(len(vals)), "mae_ci_low": float(np.quantile(boots, .025)), "mae_ci_high": float(np.quantile(boots, .975)), "mae_boot_sd": float(np.std(boots, ddof=1))}


def paired_event_bootstrap(
    predictions: pd.DataFrame,
    method_a: str,
    method_b: str,
    B: int = 800,
    seed: int = 17,
) -> Dict[str, float]:
    """Bootstrap paired event-level MAE differences (positive favors A)."""
    p = predictions.loc[predictions["method"].isin([method_a, method_b])].copy()
    p["abs_err"] = (p["y"] - p["pred"]).abs()
    tab = p.groupby(["event_id", "method"], as_index=False)["abs_err"].mean().pivot(
        index="event_id", columns="method", values="abs_err"
    )
    if method_a not in tab or method_b not in tab:
        return {
            "method_a": method_a,
            "method_b": method_b,
            "event_n": 0,
            "mae_diff_a_minus_b": np.nan,
            "ci_low": np.nan,
            "ci_high": np.nan,
            "p_two_sided": np.nan,
            "prob_a_better": np.nan,
            "wins_a": np.nan,
            "sign_test_p": np.nan,
        }
    tab = tab[[method_a, method_b]].dropna()
    vals = (tab[method_b] - tab[method_a]).to_numpy(float)
    if len(vals) < 2:
        return {
            "method_a": method_a,
            "method_b": method_b,
            "event_n": int(len(vals)),
            "mae_diff_a_minus_b": float(np.mean(vals)) if len(vals) else np.nan,
            "ci_low": np.nan,
            "ci_high": np.nan,
            "p_two_sided": np.nan,
            "prob_a_better": np.nan,
            "wins_a": np.nan,
            "sign_test_p": np.nan,
        }
    rng = np.random.default_rng(seed)
    boots = np.array([np.mean(vals[rng.integers(0, len(vals), len(vals))]) for _ in range(B)])
    observed = float(np.mean(vals))
    # A conservative randomization-style two-sided tail probability around 0.
    p_two = float(2 * min(np.mean(boots <= 0), np.mean(boots >= 0)))
    wins = int(np.sum(vals > 0))
    # Exact two-sided sign test (ties are omitted from the denominator).
    n_sign = int(np.sum(vals != 0))
    if n_sign:
        k = min(wins, n_sign - wins)
        sign_p = min(1.0, 2.0 * sum(math.comb(n_sign, i) for i in range(k + 1)) / (2.0 ** n_sign))
    else:
        sign_p = np.nan
    return {
        "method_a": method_a,
        "method_b": method_b,
        "event_n": int(len(vals)),
        "mae_diff_a_minus_b": observed,
        "ci_low": float(np.quantile(boots, 0.025)),
        "ci_high": float(np.quantile(boots, 0.975)),
        "p_two_sided": min(1.0, p_two),
        "prob_a_better": float(np.mean(boots > 0)),
        "wins_a": wins,
        "sign_test_p": float(sign_p) if np.isfinite(sign_p) else np.nan,
    }


def run_oof(df: pd.DataFrame, n_splits: int = 5, chronological: bool = False) -> Tuple[pd.DataFrame, pd.DataFrame]:
    event_ids = df["event_id"].drop_duplicates().tolist()
    if len(event_ids) < 2:
        raise ValueError("At least two event episodes are required for a grouped holdout")
    # Event-grouped folds.  GroupKFold is deterministic and prevents the same
    # episode's 48-hour path appearing in both training and test.
    groups = df["event_id"].to_numpy()
    n_splits = max(2, min(int(n_splits), len(event_ids)))
    if chronological:
        ordered = df.groupby("event_id")["event_order"].min().sort_values().index.tolist()
        # A single time-out split is useful as an independent validation; the
        # caller handles it separately.
        cut = max(1, int(np.floor(len(ordered) * .8)))
        train_events, test_events = set(ordered[:cut]), set(ordered[cut:])
        folds = [(np.flatnonzero(np.isin(groups, list(train_events))), np.flatnonzero(np.isin(groups, list(test_events))))]
    else:
        splitter = GroupKFold(n_splits=n_splits)
        folds = list(splitter.split(df, df["residual"], groups=groups))
    rows = []
    for fold, (tr_idx, te_idx) in enumerate(folds):
        tr = df.iloc[tr_idx].copy()
        te = df.iloc[te_idx].copy()
        ytr = tr["residual"].to_numpy(float)
        yte = te["residual"].to_numpy(float)
        methods = make_methods()
        for name, model in methods.items():
            model.fit(None, ytr, raw=tr)
            pred = model.predict(None, raw=te)
            event_end_vals = te["event_end"].astype(str) if "event_end" in te.columns else pd.Series("", index=te.index)
            censored_vals = te["window_censored"].astype(bool) if "window_censored" in te.columns else pd.Series(False, index=te.index)
            for ix, y, pr, eid, rel, typ, eend, cens in zip(
                te.index, yte, pred, te["event_id"], te["rel_hour"], te["event_type"], event_end_vals, censored_vals
            ):
                rows.append({
                    "fold": fold,
                    "row_index": int(ix),
                    "event_id": str(eid),
                    "event_end": str(eend),
                    "window_censored": bool(cens),
                    "rel_hour": float(rel),
                    "event_type": str(typ),
                    "method": name,
                    "y": float(y),
                    "pred": float(pr),
                })
    pred_df = pd.DataFrame(rows)
    metric_rows = []
    for method, g in pred_df.groupby("method"):
        m = metrics(g["y"], g["pred"])
        m.update({"method": method, "n": len(g), "folds": pred_df["fold"].nunique()})
        metric_rows.append(m)
    metric_df = pd.DataFrame(metric_rows).sort_values("MAE")
    return pred_df, metric_df


def run_ablations(df: pd.DataFrame, n_splits: int = 5) -> pd.DataFrame:
    # Same grouped folds and same base robust model, changing one innovation at
    # a time.  This makes the incremental contribution auditable.
    groups = df["event_id"].to_numpy()
    event_ids = df["event_id"].drop_duplicates().tolist()
    splitter = GroupKFold(n_splits=max(2, min(n_splits, len(event_ids))))
    configs = {
        "ECRRE_full": dict(use_profile=True, use_weather=True, dynamic_gate=True),
        "ablate_profile": dict(use_profile=False, use_weather=True, dynamic_gate=True),
        "ablate_weather": dict(use_profile=True, use_weather=False, dynamic_gate=True),
        "ablate_dynamic_gate": dict(use_profile=True, use_weather=True, dynamic_gate=False),
    }
    out = []
    for fold, (tr_idx, te_idx) in enumerate(splitter.split(df, df["residual"], groups=groups)):
        tr, te = df.iloc[tr_idx], df.iloc[te_idx]
        for name, cfg in configs.items():
            model = ECRRE(**cfg).fit(None, tr["residual"].to_numpy(float), raw=tr)
            pred = model.predict(None, raw=te)
            m = metrics(te["residual"], pred)
            m.update({"ablation": name, "fold": fold, "n": len(te)})
            out.append(m)
    return pd.DataFrame(out)


def summarize_ecrre_events(pred: pd.DataFrame) -> pd.DataFrame:
    """Create the event-level output consumed by the main Idea analysis.

    The observed cumulative residual remains the empirical outcome; the ECRRE
    cumulative prediction is a leakage-safe, out-of-fold estimate of the
    recovery path. Keeping both columns distinguishes a descriptive event
    effect from a model-calibration artifact.
    """
    p = pred.loc[pred["method"] == "ECRRE"].copy()
    if p.empty:
        return pd.DataFrame()
    p["window_1_24"] = p["rel_hour"].between(1, 24)
    p["window_25_48"] = p["rel_hour"].between(25, 48)
    rows = []
    group_cols = ["event_id", "event_type"]
    for (eid, typ), g in p.groupby(group_cols, dropna=False):
        row = {
            "event_id": str(eid),
            "event_type": str(typ),
            "event_end": str(g["event_end"].iloc[0]) if "event_end" in g.columns else "",
            "window_censored": bool(g["window_censored"].any()) if "window_censored" in g.columns else False,
            "n_rows": int(len(g)),
            "observed_cum_1_24": float(g.loc[g["window_1_24"], "y"].sum()),
            "ecrre_pred_cum_1_24": float(g.loc[g["window_1_24"], "pred"].sum()),
            "observed_cum_25_48": float(g.loc[g["window_25_48"], "y"].sum()),
            "ecrre_pred_cum_25_48": float(g.loc[g["window_25_48"], "pred"].sum()),
            "observed_mean_1_24": float(g.loc[g["window_1_24"], "y"].mean()),
            "ecrre_pred_mean_1_24": float(g.loc[g["window_1_24"], "pred"].mean()),
            "event_mae": float(np.mean(np.abs(g["y"] - g["pred"]))),
        }
        rows.append(row)
    return pd.DataFrame(rows)


def main() -> None:
    global RESULTS
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    ap.add_argument("--n-splits", type=int, default=5)
    ap.add_argument("--results-dir", type=Path, default=RESULTS)
    ap.add_argument(
        "--include-censored",
        action="store_true",
        help="include post-event windows truncated by a subsequent event (default: exclude)",
    )
    args = ap.parse_args()
    RESULTS = args.results_dir
    RESULTS.mkdir(parents=True, exist_ok=True)
    df = load_data(args.input, include_censored=args.include_censored)
    pred, metric = run_oof(df, n_splits=args.n_splits, chronological=False)
    pred.to_csv(RESULTS / "method_predictions_oof.csv", index=False)
    metric.to_csv(RESULTS / "method_benchmark.csv", index=False)
    event_summary = summarize_ecrre_events(pred)
    event_summary.to_csv(RESULTS / "ecrre_event_predictions.csv", index=False)
    boot = pd.DataFrame([event_bootstrap(pred, m) for m in metric["method"]])
    boot.to_csv(RESULTS / "method_bootstrap_ci.csv", index=False)
    classic_methods = [m for m in metric["method"].tolist() if m != "ECRRE"]
    pair_rows = [paired_event_bootstrap(pred, "ECRRE", m) for m in classic_methods]
    pd.DataFrame(pair_rows).to_csv(RESULTS / "method_pairwise_bootstrap.csv", index=False)
    ab = run_ablations(df, n_splits=args.n_splits)
    ab.to_csv(RESULTS / "ablation_results.csv", index=False)
    # Fold-level rows are retained for auditability; also write an aggregate
    # table so the ablation comparison in the report uses one common, weighted
    # sample summary rather than an unlabelled list of folds.
    if not ab.empty:
        ab_summary = (ab.groupby("ablation", as_index=False)
                        .agg(folds=("fold", "nunique"), n=("n", "sum"),
                             MAE=("MAE", "mean"), RMSE=("RMSE", "mean"),
                             R2=("R2", "mean"), SignAccuracy=("SignAccuracy", "mean"),
                             MeanError=("MeanError", "mean")))
        ab_summary.to_csv(RESULTS / "ablation_summary.csv", index=False)
    # Independent time-out evaluation: the last 20% of event episodes are never
    # used in fitting.  This is not part of the six-method OOF score but is
    # useful to the main analysis and the parent agent's validation section.
    time_pred, time_metric = run_oof(df, n_splits=args.n_splits, chronological=True)
    time_metric.to_csv(RESULTS / "method_time_holdout.csv", index=False)
    summary = {
        "input": str(args.input.resolve().relative_to(ROOT)),
        "rows": int(len(df)),
        "events": int(df["event_id"].nunique()),
        "censored_included": bool(args.include_censored),
        "censored_rows": int(df["window_censored"].sum()) if "window_censored" in df else 0,
        "event_types": sorted(df["event_type"].astype(str).unique().tolist()),
        "relative_hour_range": [float(df["rel_hour"].min()), float(df["rel_hour"].max())],
        "oof_metrics": metric.to_dict(orient="records"),
        "time_holdout_metrics": time_metric.to_dict(orient="records"),
        "best_classic": str(metric.loc[metric["method"] != "ECRRE"].sort_values("MAE").iloc[0]["method"]),
    }
    if pair_rows:
        best_pair = min(pair_rows, key=lambda z: float(z.get("mae_diff_a_minus_b", np.inf)))
        # Pair rows are keyed as (MAE_classic - MAE_ECRRE), so larger positive
        # values indicate a gain for the new method.
        best_classic_name = str(metric.loc[metric["method"] != "ECRRE"].sort_values("MAE").iloc[0]["method"])
        best_pair = next((z for z in pair_rows if z["method_b"] == best_classic_name), pair_rows[0])
        summary["ecrre_vs_best_classic"] = best_pair
    # Preserve the strict-rule audit in every benchmark summary when the
    # companion event table is available.  The feasible data builder records
    # the fallback quantiles and the number of strict P95xP90 hours there.
    event_table = args.input.parent / "erco_events.csv"
    if event_table.exists():
        try:
            ev = pd.read_csv(event_table)
            for c in ["threshold_rule", "strict_p95_p90_hour_count", "temp_threshold_p95", "dew_threshold_p90"]:
                if c in ev.columns and len(ev):
                    vals = ev[c].dropna().unique().tolist()
                    summary[f"event_table_{c}"] = vals[0] if len(vals) == 1 else vals
        except Exception:
            pass
    (RESULTS / "method_benchmark_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
