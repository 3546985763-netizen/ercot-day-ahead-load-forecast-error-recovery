"""Render Figures S7–S9 from archived model results and rerun statistics."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.colors import TwoSlopeNorm

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/reproduced/figures"
INPUT = ROOT / "results/reproduced/figure_inputs"
plt.rcParams.update({
    "font.family": "Noto Sans CJK SC",
    "axes.unicode_minus": False,
    "pdf.fonttype": 3,
    "ps.fonttype": 42,
    "axes.spines.top": False,
    "axes.spines.right": False,
})
NAVY = "#245C82"
MUTED = "#61717D"
GRID = "#DCE4E8"
ROSE = "#A24F5F"
TEAL = "#238A88"
AMBER = "#C47E2A"


def save(fig, number):
    OUT.mkdir(parents=True, exist_ok=True)
    for suffix in ("pdf", "svg", "png"):
        metadata = {"CreationDate": None} if suffix == "pdf" else {"Date": None} if suffix == "svg" else None
        fig.savefig(OUT / f"figure_{number}.{suffix}", bbox_inches="tight", dpi=300, metadata=metadata)
    plt.close(fig)


def s7_pairwise():
    source = pd.read_csv(INPUT / "s7_pairwise.csv")
    estimates = {
        row.method_b: (row.mae_diff_a_minus_b, row.ci_low, row.ci_high,
                       row.p_two_sided, row.wins_a)
        for row in source.itertuples(index=False)
    }
    labels = {
        "OLS": "普通最小二乘",
        "HistGradientBoosting": "直方图梯度提升",
        "GlobalMean": "全局均值",
        "EventTypeRelativeProfile": "事件类型相对曲线",
        "RandomForest": "随机森林",
    }
    if estimates.keys() != labels.keys():
        raise ValueError("Figure S7 requires the five baselines displayed in Table 1.")

    rows = [estimates[name] for name in labels]
    effect, low, high, p_values, wins = zip(*rows)
    effect = np.asarray(effect)
    y = np.arange(len(rows))
    available = set(font_manager.get_font_names())
    fonts = ["Noto Sans CJK SC"]
    if fonts[0] not in available:
        raise RuntimeError("Install Noto Sans CJK SC for the supplementary figures")
    font = fonts[0]

    with plt.rc_context({"font.family": font, "svg.fonttype": "path"}):
        fig, ax = plt.subplots(figsize=(7.3, 4.6), layout="constrained")
        ax.errorbar(effect, y, xerr=[effect - low, high - effect],
                    fmt="o", color=NAVY, ecolor=NAVY, capsize=3, markersize=5, lw=1.2)
        for yi, p_value, count in zip(y, p_values, wins):
            p_text = "p<0.001" if p_value < .001 else f"p={p_value:.3f}"
            ax.text(315, yi, f"{count}个事件；{p_text}", va="center", ha="left", color=MUTED, fontsize=9)
        ax.axvline(0, color="#71808A", lw=.75)
        ax.grid(axis="x", color=GRID, lw=.55)
        ax.set_axisbelow(True)
        ax.set_yticks(y, list(labels.values()))
        ax.set_xlabel("ECRRE 的 MAE 优势（MW）")
        ax.set_title("事件配对自助法：经典方法 MAE 减 ECRRE MAE", loc="left", fontsize=11)
        ax.set_xlim(0, 380)
        save(fig, "S7")


def s8_leave_one_out():
    df = pd.read_csv(INPUT / "s8_leave_one_out.csv")
    df = df[df["window"].eq("1_6") & df["metric"].eq("gain_sq")].copy()
    df = df.sort_values("mean").reset_index(drop=True)
    y = np.arange(len(df))
    fig, ax = plt.subplots(figsize=(7.1, 5.0), layout="constrained")
    ax.errorbar(df["mean"], y,
                xerr=[df["mean"]-df["ci_low"], df["ci_high"]-df["mean"]],
                fmt="o", color=TEAL, ecolor=TEAL, capsize=2.8, markersize=4.5, lw=1.1)
    ax.axvline(0, color="#71808A", lw=.75)
    ax.grid(axis="x", color=GRID, lw=.55)
    ax.set_axisbelow(True)
    ax.set_yticks(y, [f"事件{len(df)-i}" for i in y])
    ax.set_xlabel("逐事件剔除的平方误差收益（MW$^2$）")
    ax.set_ylabel("剔除的事件（按估计排序）")
    ax.set_title("ECRRE 校准的逐事件剔除稳健性", loc="left", fontsize=11)
    save(fig, "S8")


def s9_threshold_grid():
    df = pd.read_csv(INPUT / "s9_threshold_grid.csv")
    pivot = df.pivot(index="dew_q", columns="temp_q", values="compound_mean_1_24")
    count = df.pivot(index="dew_q", columns="temp_q", values="episodes")
    temp_quantiles = pivot.columns.to_numpy()
    dew_quantiles = pivot.index.to_numpy()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.0, 4.2), layout="constrained")
    norm = TwoSlopeNorm(vmin=np.nanmin(pivot.values), vcenter=0, vmax=np.nanmax(pivot.values))
    im1 = ax1.imshow(pivot.values, origin="lower", aspect="auto", cmap="RdBu_r", norm=norm)
    im2 = ax2.imshow(count.values, origin="lower", aspect="auto", cmap="YlGnBu")
    for ax in (ax1, ax2):
        ax.set_xlabel("温度分位数")
        ax.set_ylabel("露点分位数")
        ax.set_xticks(range(len(temp_quantiles)), [f"{value:.2f}" for value in temp_quantiles])
        ax.set_yticks(range(len(dew_quantiles)), [f"{value:.2f}" for value in dew_quantiles])
    ax1.set_title("事件后 1–24 小时平均有符号残差（MW）", fontsize=10)
    ax2.set_title("候选事件数", fontsize=10)
    # Mark the main P90 x P75 specification.
    main_temp = np.flatnonzero(np.isclose(temp_quantiles, 0.90)).item()
    main_dew = np.flatnonzero(np.isclose(dew_quantiles, 0.75)).item()
    for ax in (ax1, ax2):
        ax.scatter([main_temp], [main_dew], s=42, facecolors="none", edgecolors="white", linewidths=1.4)
    cb1 = fig.colorbar(im1, ax=ax1, fraction=.046, pad=.04)
    cb1.set_label("MW")
    cb2 = fig.colorbar(im2, ax=ax2, fraction=.046, pad=.04)
    cb2.set_label("事件数")
    fig.suptitle("温度与露点分位阈值敏感性", x=.02, ha="left", fontsize=11)
    save(fig, "S9")


if __name__ == "__main__":
    figures = {"s7": s7_pairwise, "s8": s8_leave_one_out, "s9": s9_threshold_grid}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("figure", choices=figures, nargs="?")
    selected = parser.parse_args().figure
    for draw in [figures[selected]] if selected else figures.values():
        draw()
