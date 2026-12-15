#!/usr/bin/env python3
"""Create compact audit figures from the completed event-study tables."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".runtime/matplotlib"))
os.environ.setdefault("XDG_CACHE_HOME", str(ROOT / ".runtime/cache"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def main() -> None:
    out = ROOT / "results/reproduced/exploration/figures"
    out.mkdir(parents=True, exist_ok=True)
    p = ROOT / "results/archived/recovery/main_fixed/event_profiles.csv"
    prof = pd.read_csv(p)
    if prof.empty:
        return
    fig, ax = plt.subplots(figsize=(8.2, 4.8), dpi=160)
    colors = {"compound": "#b2182b", "hot_only": "#2166ac", "control": "#666666"}
    labels = {"compound": "compound hot–humid", "hot_only": "hot-only", "control": "matched pseudo-end"}
    for kind, g in prof.groupby("kind"):
        g = g.sort_values("h")
        if g.empty:
            continue
        ax.plot(g.h, g.mean_delta, lw=2, color=colors.get(kind, "#333333"), label=labels.get(kind, kind))
        if "sd" in g and "n" in g:
            se = pd.to_numeric(g.sd, errors="coerce") / pd.to_numeric(g.n, errors="coerce").clip(lower=1).pow(0.5)
            lo, hi = g.mean_delta - 1.96 * se, g.mean_delta + 1.96 * se
            ax.fill_between(g.h, lo, hi, color=colors.get(kind, "#333333"), alpha=.12, linewidth=0)
    ax.axhline(0, color="black", lw=.7)
    ax.axvline(24.5, color="black", lw=.7, ls="--", alpha=.6)
    ax.set(xlabel="Hours since event end", ylabel="Residual minus pre-event baseline (MW)",
           title="ERCO residual recovery profile (P90×P75 feasible panel)")
    ax.legend(frameon=False, loc="best")
    ax.grid(axis="y", alpha=.2)
    fig.tight_layout()
    fig.savefig(out / "event_recovery_profile.png", bbox_inches="tight")
    plt.close(fig)

    # A small robustness forest plot from the corrected grid.
    r = ROOT / "results/exploration/results_feasible_grid/robustness.csv"
    if r.exists():
        tab = pd.read_csv(r)
        tab = tab[tab["metric"].eq("mean_25_48") & tab["mean"].notna()].copy()
        if not tab.empty:
            fig, ax = plt.subplots(figsize=(7.2, 3.8), dpi=160)
            tab = tab.sort_values("mean")
            y = range(len(tab))
            ax.errorbar(tab["mean"], list(y), xerr=[tab["mean"] - tab.get("ci_low", tab["mean"]), tab.get("ci_high", tab["mean"]) - tab["mean"]], fmt="o", color="#b2182b", capsize=3)
            ax.axvline(0, color="black", lw=.7)
            ax.set_yticks(list(y), tab["variant"])
            ax.set_xlabel("25–48 h residual change (MW)")
            ax.set_title("Predeclared tail robustness")
            ax.grid(axis="x", alpha=.2)
            fig.tight_layout()
            fig.savefig(out / "tail_robustness.png", bbox_inches="tight")
            plt.close(fig)


if __name__ == "__main__":
    main()

