"""Project-local, source-bound recipes for the ERCOT event-recovery figures."""
from pathlib import Path
import numpy as np

COLORS = {
    "ink": "#172936",
    "muted": "#61717D",
    "grid": "#DCE4E8",
    "zero": "#71808A",
    "compound": "#1B6B73",
    "control": "#A7B0B5",
    "hot": "#D18A3A",
    "navy": "#245C82",
    "teal": "#238A88",
    "amber": "#C47E2A",
    "rose": "#A24F5F",
}


def _role(artist, role="body", color=None):
    artist._research_role = role
    if color is not None:
        artist._research_color = color
    return artist


def _bind_text(ax, bind, x, y, value, gid, role="note", **kwargs):
    t = ax.text(x, y, value, **kwargs)
    _role(t, role, kwargs.get("color"))
    bind(t, gid)
    return t


def _clean_axes(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(axis="both", direction="out", colors=COLORS["ink"])
    ax.grid(axis="y", color=COLORS["grid"], linewidth=0.55, zorder=0)
    ax.set_axisbelow(True)


def _label_axes(ax, xlabel, ylabel):
    _role(ax.xaxis.label, "axis")
    _role(ax.yaxis.label, "axis")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)


def _set_tick_roles(ax):
    for tick in ax.xaxis.get_major_ticks() + ax.yaxis.get_major_ticks():
        _role(tick.label1, "tick")


def _read_rows(spec, root, load_data):
    ds = next(d for d in spec.get("_project", {}).get("datasets", []) if d["id"] == spec["dataset_id"])
    return load_data(ds, root)


def _fmt_p(p):
    if p is None:
        return ""
    p = float(p)
    return "p<0.001" if p < 0.001 else f"p={p:.3f}"


def _recovery(spec, project, root, fig, ax, bind, load_data):
    ds = next(d for d in project["datasets"] if d["id"] == spec["dataset_id"])
    rows = load_data(ds, root)
    by = {}
    for r in rows:
        by.setdefault(r["kind"], []).append(r)
    labels = {"compound": "Compound hot–humid", "control": "Matched non-event", "hot_only": "High-temperature only"}
    colors = {"compound": COLORS["compound"], "control": COLORS["control"], "hot_only": COLORS["hot"]}
    for kind in ("compound", "control", "hot_only"):
        rr = sorted(by[kind], key=lambda r: r["h"])
        x = np.asarray([r["h"] for r in rr])
        y = np.asarray([r["mean_delta"] for r in rr])
        sd = np.asarray([r["sd"] for r in rr])
        c = colors[kind]
        band = ax.fill_between(x, y - sd, y + sd, color=c, alpha=0.14, linewidth=0, zorder=1)
        bind(band, spec["id"] + ":uncertainty:" + kind)
        line, = ax.plot(x, y, color=c, linewidth=1.8 if kind == "compound" else 1.35,
                        label=labels[kind], zorder=3)
        bind(line, spec["id"] + ":mean:" + kind)
    zero = ax.axhline(0, color=COLORS["zero"], linewidth=0.75, zorder=2)
    bind(zero, spec["id"] + ":zero")
    _clean_axes(ax)
    ax.grid(axis="y", color=COLORS["grid"], linewidth=0.55)
    ax.set_xlim(1, 48)
    ax.set_xticks([1, 6, 12, 24, 36, 48])
    ax.set_ylim(-5500, 2000)
    _label_axes(ax, "Hours after event end", "Signed residual change (MW)")
    leg = ax.legend(frameon=False, loc="lower right", handlelength=2.1, labelspacing=0.35)
    for t in leg.get_texts():
        _role(t, "legend")
    _set_tick_roles(ax)


def _forest(ax, bind, spec, rows, value, low, high, labels, xlabel, ylabel, colors=None, pfield=None, xlim=None):
    y = np.arange(len(rows))[::-1]
    colors = colors or [COLORS["navy"]] * len(rows)
    for i, (r, yi, label, c) in enumerate(zip(rows, y, labels, colors)):
        lo, hi, v = float(r[low]), float(r[high]), float(r[value])
        eb = ax.errorbar(v, yi, xerr=[[v - lo], [hi - v]], fmt="o", color=c,
                         ecolor=c, capsize=3.2, markersize=5.4, elinewidth=1.25,
                         markeredgewidth=0.7, zorder=4)
        bind(eb.lines[0], f"{spec['id']}:estimate:{r['row_id']}")
        if pfield and r.get(pfield, "") != "":
            txt = _fmt_p(r[pfield])
            # Keep labels outside the interval when possible, in a fixed note column.
            xnote = (xlim[1] if xlim else max(hi, v) * 1.05)
            _bind_text(ax, bind, xnote, yi, txt, f"{spec['id']}:p:{r['row_id']}",
                       ha="left", va="center", color=COLORS["muted"])
    zero = ax.axvline(0, color=COLORS["zero"], linewidth=0.75, zorder=1)
    bind(zero, spec["id"] + ":zero")
    _clean_axes(ax)
    ax.grid(axis="x", color=COLORS["grid"], linewidth=0.55)
    ax.set_yticks(y, labels)
    ax.set_ylim(-0.65, len(rows) - 0.35)
    _label_axes(ax, xlabel, ylabel)
    _set_tick_roles(ax)


def _rq2_robustness(spec, project, root, fig, ax, bind, load_data):
    ds = next(d for d in project["datasets"] if d["id"] == spec["dataset_id"])
    rows = load_data(ds, root)
    labels = ["P80 / P65", "P85 / P70", "P90 / P70", "1%/99%缩尾", "站点数不少于中位数"]
    colors = [COLORS["muted"] if float(r["ci_low"]) <= 0 <= float(r["ci_high"]) else COLORS["navy"] for r in rows]
    _forest(ax, bind, spec, rows, "estimate", "ci_low", "ci_high", labels,
            "事件后早期绝对误差相对匹配非事件的变化（MW）", "测量设定",
            colors=colors, pfield="p_boot", xlim=(-900, 2650))
    ax.set_xlim(-900, 2650)


def _rq2_validation(spec, project, root, fig, ax, bind, load_data):
    ds = next(d for d in project["datasets"] if d["id"] == spec["dataset_id"])
    rows = load_data(ds, root)
    labels = ["2019–2021", "2023–2024", "偶数事件", "奇数事件"]
    y = np.arange(len(rows))[::-1]
    for r, yi, label in zip(rows, y, labels):
        p = ax.plot(float(r["mean"]), yi, marker="o", markersize=6, color=COLORS["navy"],
                    linestyle="none", zorder=4)[0]
        bind(p, f"{spec['id']}:estimate:{r['row_id']}")
        _bind_text(ax, bind, 2250, yi, f"n={int(float(r['n']))}; {_fmt_p(r['p_t'])}",
                   f"{spec['id']}:note:{r['row_id']}", ha="left", va="center", color=COLORS["muted"])
    zero = ax.axvline(0, color=COLORS["zero"], linewidth=0.75, zorder=1)
    bind(zero, spec["id"] + ":zero")
    _clean_axes(ax); ax.grid(axis="x", color=COLORS["grid"], linewidth=0.55)
    ax.set_yticks(y, labels); ax.set_ylim(-0.65, len(rows)-0.35); ax.set_xlim(-250, 2600)
    # Published axis wording. The underlying slice tests are one-sample against baseline.
    _label_axes(ax, "事件后早期绝对误差相对匹配非事件的变化（MW）", "独立切片")
    _set_tick_roles(ax)


def _rq3_persistence(spec, project, root, fig, ax, bind, load_data):
    ds = next(d for d in project["datasets"] if d["id"] == spec["dataset_id"])
    rows = load_data(ds, root)
    rows = sorted(rows, key=lambda r: ["1_6", "1_12", "1_24", "25_48"].index(r["window"]))
    x = np.arange(len(rows))
    y = np.asarray([r["beta_baseline_residual"] for r in rows])
    lo = np.asarray([r["ci_low"] for r in rows]); hi = np.asarray([r["ci_high"] for r in rows])
    line, = ax.plot(x, y, color=COLORS["navy"], linewidth=1.6, zorder=3)
    bind(line, spec["id"] + ":trajectory")
    for i, r in enumerate(rows):
        eb = ax.errorbar(x[i], y[i], yerr=[[y[i]-lo[i]], [hi[i]-y[i]]], fmt="o", color=COLORS["navy"],
                         ecolor=COLORS["navy"], capsize=3.4, markersize=5.5, elinewidth=1.2, zorder=4)
        bind(eb.lines[0], f"{spec['id']}:estimate:{r['row_id']}")
        _bind_text(ax, bind, x[i], hi[i] + 0.15, _fmt_p(r["p_cluster"]),
                   f"{spec['id']}:p:{r['row_id']}", ha="center", va="bottom", color=COLORS["muted"])
    zero = ax.axhline(0, color=COLORS["zero"], linewidth=0.75, zorder=1)
    bind(zero, spec["id"] + ":zero")
    _clean_axes(ax); ax.grid(axis="y", color=COLORS["grid"], linewidth=0.55)
    ax.set_xticks(x, ["1–6", "1–12", "1–24", "25–48"])
    ax.set_ylim(-0.2, 3.05); ax.set_xlim(-0.4, 3.4)
    _label_axes(ax, "Post-event window (hours)", "Pre-event residual carryover coefficient")
    _set_tick_roles(ax)


def _rq3_validation(spec, project, root, fig, ax, bind, load_data):
    ds = next(d for d in project["datasets"] if d["id"] == spec["dataset_id"])
    rows = load_data(ds, root)
    labels = ["2019–2021", "2023–2024"]
    colors = [COLORS["muted"], COLORS["navy"]]
    _forest(ax, bind, spec, rows, "beta", "ci_low", "ci_high", labels,
            "事件前残差传导系数", "时间切片", colors=colors, pfield="p_cluster", xlim=(-0.45, 2.35))
    ax.set_xlim(-0.45, 2.35)


def _rq3_thermal(spec, project, root, fig, ax, bind, load_data):
    ds = next(d for d in project["datasets"] if d["id"] == spec["dataset_id"])
    rows = load_data(ds, root)
    windows = ["1_6", "1_12", "1_24", "25_48"]
    exposures = [("duration_h", "事件持续时间", COLORS["navy"]),
                 ("moisture_load_degree_h", "累计露点超额", COLORS["teal"]),
                 ("joint_heat_moisture_load", "联合热湿负荷（探索性）", COLORS["amber"])]
    for exposure, label, c in exposures:
        rr = sorted([r for r in rows if r["exposure"] == exposure], key=lambda r: windows.index(r["window"]))
        if not rr: continue
        x = np.arange(len(rr)); y = [float(r["spearman_rho"]) for r in rr]
        line, = ax.plot(x, y, marker="o", markersize=5.5, linewidth=1.45, color=c, label=label, zorder=3)
        bind(line, spec["id"] + ":rho:" + exposure)
    zero = ax.axhline(0, color=COLORS["zero"], linewidth=0.75, zorder=1); bind(zero, spec["id"] + ":zero")
    _clean_axes(ax); ax.grid(axis="y", color=COLORS["grid"], linewidth=0.55)
    ax.set_xticks(np.arange(4), ["1–6", "1–12", "1–24", "25–48"]); ax.set_xlim(-0.35, 3.35); ax.set_ylim(-0.85, 0.25)
    _label_axes(ax, "事件后窗口（小时）", "事件级过预测斯皮尔曼 ρ")
    leg = ax.legend(frameon=False, loc="lower right", handlelength=2.0, labelspacing=0.35)
    for t in leg.get_texts(): _role(t, "legend")
    _set_tick_roles(ax)


def _rq4_calibration(spec, project, root, fig, ax, bind, load_data):
    ds = next(d for d in project["datasets"] if d["id"] == spec["dataset_id"])
    rows = load_data(ds, root)
    order = ["1_3", "1_6", "1_12", "1_24", "25_48", "1_48"]
    rows = sorted(rows, key=lambda r: order.index(r["window"]))
    labels = ["1–3", "1–6", "1–12", "1–24", "25–48", "1–48"]
    _forest(ax, bind, spec, rows, "mean", "ci_low", "ci_high", labels,
            "Absolute-error gain after ECRRE calibration (MW)", "Recovery window (hours)",
            colors=[COLORS["navy"]]*len(rows), pfield="p_boot", xlim=(-210, 560))
    ax.set_xlim(-210, 560)


def _rq4_validation(spec, project, root, fig, ax, bind, load_data):
    ds = next(d for d in project["datasets"] if d["id"] == spec["dataset_id"])
    rows = load_data(ds, root)
    labels = ["历史事件分组样本外", "时间留出"]
    colors = [COLORS["navy"], COLORS["rose"]]
    _forest(ax, bind, spec, rows, "mean", "ci_low", "ci_high", labels,
            "校准后的绝对误差收益（MW）", "评估切片", colors=colors, pfield="p_boot", xlim=(-420, 520))
    ax.set_xlim(-420, 520)


def _rq4_cooling(spec, project, root, fig, ax, bind, load_data):
    ds = next(d for d in project["datasets"] if d["id"] == spec["dataset_id"])
    rows = load_data(ds, root)
    labels = ["温度下降", "温度与露点联合下降", "温度下降与控制项", "露点变化与控制项"]
    _forest(ax, bind, spec, rows, "coefficient", "ci_low", "ci_high", labels,
            "绝对残差系数（正值表示误差更大）", "冷却测量",
            colors=[COLORS["rose"]] * len(rows), pfield="p_cluster", xlim=(-215, 260))
    ax.set_xlim(-215, 260)
    _bind_text(ax, bind, 0.02, 0.02, "正系数与保护性冷却预测方向相反",
               spec["id"] + ":interpretation", transform=ax.transAxes, ha="left", va="bottom", color=COLORS["muted"])


def render_figure(spec, project, root, fig, ax, bind, load_data):
    funcs = {
        "rq2_recovery_main": _recovery,
        "rq2_robustness_abs": _rq2_robustness,
        "rq2_validation_abs": _rq2_validation,
        "rq3_persistence_main": _rq3_persistence,
        "rq3_persistence_validation": _rq3_validation,
        "rq3_thermal_refutation": _rq3_thermal,
        "rq4_calibration_main": _rq4_calibration,
        "rq4_calibration_validation": _rq4_validation,
        "rq4_cooling_refutation": _rq4_cooling,
    }
    funcs[spec["id"]](spec, project, root, fig, ax, bind, load_data)
