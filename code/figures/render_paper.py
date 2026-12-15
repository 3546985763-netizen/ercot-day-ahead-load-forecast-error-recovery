"""Bind rerun statistical rows to figure recipes and export all 12 figures."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/reproduced"
INPUT = OUT / "figure_inputs"
ARCHIVE = ROOT / "results/archived"
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".runtime/matplotlib"))
os.environ.setdefault("XDG_CACHE_HOME", str(ROOT / ".runtime/cache"))

import pandas as pd

import localize_supplementary_figures as supplement
import research


def figure_rows():
    recovery = OUT / "recovery"
    mechanisms = OUT / "mechanisms"
    profile = pd.read_csv(recovery / "main_fixed/event_profiles.csv")
    profile["row_id"] = profile.kind + "_" + profile.h.astype(str)

    robustness = pd.read_csv(recovery / "positive_spec/robustness.csv")
    robustness = robustness.loc[robustness.metric.eq("abs_delta_1_6")].copy()
    robustness["row_id"] = [f"robust_{i}" for i in range(1, len(robustness) + 1)]

    validation = pd.read_csv(recovery / "positive_spec/independent_validation.csv")
    validation = validation.loc[validation.metric.eq("abs_delta_1_6")].copy()
    validation["source"] = "P80xP70_measurement_sensitivity"
    validation["row_id"] = [f"validation_{i}" for i in range(1, len(validation) + 1)]

    persistence = pd.read_csv(mechanisms / "formation_persistence_main.csv")
    persistence["row_id"] = persistence.window
    time = pd.read_csv(mechanisms / "formation_persistence_time_validation.csv")
    time["row_id"] = time["slice"]

    thermal = pd.read_csv(mechanisms / "thermal_memory_refutation_main.csv")
    thermal = thermal.loc[thermal.exposure.isin(["duration_h", "moisture_load_degree_h", "joint_heat_moisture_load"])].copy()
    prefix = thermal.exposure.map({
        "duration_h": "thermal_duration_h",
        "moisture_load_degree_h": "thermal_moisture_load_degree_h",
        "joint_heat_moisture_load": "thermal_joint_heat_moisture_load",
    })
    thermal["row_id"] = prefix + "_" + thermal.window

    gains = pd.read_csv(mechanisms / "mitigation_ecrre.csv").query("metric == 'gain_abs'").copy()
    gains["row_id"] = "gain_" + gains.window
    holdout = pd.read_csv(ARCHIVE / "mechanisms/mitigation_ecrre_chronological.csv").query("metric == 'gain_abs'")
    gain_validation = pd.concat([
        gains.query("window == '1_6'").assign(row_id="historical_oof_1_6", analysis="event_group_oof"),
        holdout.assign(row_id="chronological_holdout_1_6"),
    ])

    cooling = pd.read_csv(mechanisms / "cooling_refutation.csv").query("outcome == 'abs_residual'").dropna(subset=["coefficient"])
    cooling = cooling.loc[cooling.omitted_event.isna()].copy()
    cooling["row_id"] = [f"cooling_{i}" for i in range(1, len(cooling) + 1)]

    return {
        "rq2_recovery_profile": profile, "rq2_robustness_abs": robustness,
        "rq2_validation_abs": validation, "rq3_persistence_main": persistence,
        "rq3_persistence_validation": time, "rq3_thermal_refutation": thermal,
        "rq4_calibration_abs": gains, "rq4_calibration_validation": gain_validation,
        "rq4_cooling_abs": cooling,
    }


def main():
    INPUT.mkdir(parents=True, exist_ok=True)
    project = research.read_json(Path(__file__).with_name("research.json"))
    rows = figure_rows()
    for dataset in project["datasets"]:
        previous = ROOT / dataset["path"]
        path = INPUT / previous.name
        original = pd.read_csv(previous)
        new = rows[path.stem][original.columns].set_index("row_id")
        if set(new.index) != set(original.row_id) or not new.index.is_unique:
            raise ValueError(f"Figure row identity differs for {path.name}")
        new.loc[original.row_id].to_csv(path)
        dataset["path"] = str(path.relative_to(ROOT))

    pairwise = pd.read_csv(ARCHIVE / "method/method_pairwise_bootstrap.csv")
    pairwise.query("method_b != 'RelativeHourProfile'").to_csv(INPUT / "s7_pairwise.csv", index=False)
    s8 = pd.read_csv(OUT / "mechanisms/mitigation_ecrre_leave_one_out.csv")
    s8.to_csv(INPUT / "s8_leave_one_out.csv", index=False)
    s9 = pd.read_csv(OUT / "recovery/grid/threshold_grid.csv")
    s9.to_csv(INPUT / "s9_threshold_grid.csv", index=False)
    output = OUT / "figures"
    checked = research.render(project, ROOT, output)
    if not checked["checks_passed"]:
        raise RuntimeError(f"Figure source or export check failed: {checked['counts']}")
    supplement.s7_pairwise()
    supplement.s8_leave_one_out()
    supplement.s9_threshold_grid()
    print("Exported 12 figures in PDF, SVG and PNG formats")


if __name__ == "__main__":
    main()
