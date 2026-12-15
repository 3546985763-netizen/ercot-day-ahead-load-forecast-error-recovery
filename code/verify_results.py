"""Check rerun CSVs, figure data, and printed numeric table cells."""
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "results/archived"
RUN = ROOT / "results/reproduced"
PAPER = ROOT / "results/manuscript"
DATA = ROOT / "data"

FIGURES = {
    "1": "rq2_recovery_main", "2": "rq3_persistence_main", "3": "rq4_calibration_main",
    "S1": "rq2_robustness_abs", "S2": "rq2_validation_abs", "S3": "rq3_persistence_validation",
    "S4": "rq3_thermal_refutation", "S5": "rq4_calibration_validation", "S6": "rq4_cooling_refutation",
    "S7": "figure_S7", "S8": "figure_S8", "S9": "figure_S9",
}
MODEL = ["MAE", "RMSE", "R2", "SignAccuracy"]
CI = ("ci_low", "ci_high")
TABLES = {
    "method_benchmark": [("1", ["_", *MODEL])],
    "ablation": [("2", ["_", *MODEL, "MAE_delta"])],
    "s1": [("S1_pairwise", ["_", "mae_diff_a_minus_b", CI, "p_two_sided", "wins_a", "sign_test_p"]),
           ("S1_holdout", ["_", *MODEL])],
    "s2": [("S2", ["_", *MODEL, "MeanError"])],
    "s3": [("S3", ["_", "n", "controls", "estimate", CI, "p"])],
    "s4": [("S4", ["_", "n", "estimate", CI, "p"])],
    "s5": [("S5", ["_", "n_events", "estimate", CI, "p_cluster", "_"])],
    "s6": [("S6", ["_", "_", "n_events", "spearman_rho", "permutation_p_two_sided", "holm_p_family"])],
    "s8": [("S8_gains", ["_", "n_events", "mean", CI, "p_boot", "_"]),
           ("S8_phase", ["_", "mae_classic_minus_ecrre", CI, "p_boot"])],
    "s9": [("S9_regression", ["_", "coefficient", CI, "p_cluster", "n_events", "_"]),
           ("S9_phase", ["_", "spearman_rho", "_", "p_permutation", "n_events", "_"])],
}


def read(path):
    return pd.read_csv(path)


def compare_csv(current, reference):
    left, right = read(current), read(reference)
    pd.testing.assert_frame_equal(left, right, check_dtype=False, rtol=1e-10, atol=1e-10)
    numeric = right.select_dtypes(include="number").columns
    delta = np.abs(left[numeric].to_numpy(float) - right[numeric].to_numpy(float))
    values = delta[np.isfinite(delta)]
    return {"rows": len(right), "max_absolute_numeric_difference": float(values.max(initial=0))}


def table_sections(text, label):
    for candidate in re.findall(r"\\begin\{table\}.*?\\end\{table\}", text, re.S):
        if r"\label{tab:" + label + "}" in candidate:
            return candidate
    raise ValueError(f"Could not find LaTeX table {label}")


def numeric_cell(actual, cell, context):
    if cell == "--":
        assert pd.isna(actual), (context, actual, cell)
        return
    if cell.startswith("<"):
        assert actual < float(cell[1:]), (context, actual, cell)
        return
    target = Decimal(cell)
    rounded = Decimal(str(actual)).quantize(Decimal(1).scaleb(target.as_tuple().exponent),
                                             rounding=ROUND_HALF_UP)
    assert target == rounded, (context, target, rounded, actual)


def table_values(main, supplement):
    outputs = {}
    for label, sections in TABLES.items():
        block = table_sections(supplement if label.startswith("s") else main, label)
        latex_rows = [line.strip()[:-2].strip().split(" & ")
                      for line in block.splitlines() if line.strip().endswith(r"\\")
                      and " & " in line and not line.startswith(("模型 &", "模型设定 & ", "比较模型 &", "时间留出模型 &",
                                                                "指标与比较 &", "分析设定 &", "窗口或检查 &", "暴露 &",
                                                                "窗口与指标 &", "第 1--6 小时的比较模型 &", "冷却测量与结果 &"))]
        offset = 0
        for name, columns in sections:
            rows = read(RUN / "tables" / f"table_{name}.csv")
            cells = latex_rows[offset:offset + len(rows)]
            assert len(cells) == len(rows), (name, len(cells), len(rows))
            for index, (row, tex_cells) in enumerate(zip(rows.to_dict("records"), cells), 1):
                assert len(tex_cells) == len(columns), (name, index, tex_cells, columns)
                for cell, col in zip(tex_cells, columns):
                    context = f"{name}:{index}:{col}"
                    if col == "_":
                        continue
                    if isinstance(col, tuple):
                        if cell == "--":
                            parts = ("--", "--")
                        else:
                            parts = cell.strip("[]").split(", ")
                            assert len(parts) == 2, (context, cell)
                        for key, part in zip(col, parts):
                            numeric_cell(row[key], part, context)
                    else:
                        clean = re.sub(r"\\textbf\{([^{}]+)\}", r"\1", cell)
                        clean = clean.replace(r"\(\rho=", "").replace(r"\)", "").replace(r"置换 \(p=", "")
                        numeric_cell(row[col], clean, context)
            outputs[name] = len(rows)
            offset += len(rows)
        assert offset == len(latex_rows), (label, offset, len(latex_rows))

    coverage = read(RUN / "tables/table_S7.csv").iloc[0]
    for field, expected in {"complete_events": 19, "post_event_hours": 912, "min_stations": 5,
                            "max_stations": 5, "five_station_window_fraction": 1}.items():
        assert coverage[field] == expected
    assert r"完整事件数 & 19" in supplement and r"每个完整事件窗口的有效站点数 & 5" in supplement
    assert r"覆盖率为 100\%" in supplement
    s8 = read(RUN / "tables/table_S8_tests.csv").iloc[0]
    numeric_cell(s8.p_t, "0.0597", "S8 paired t")
    numeric_cell(s8.p_sign, "0.1671", "S8 sign")
    loo = read(RUN / "tables/table_S9_loo.csv").iloc[0]
    numeric_cell(loo.positive, "19", "S9 positive exclusions")
    numeric_cell(loo.low, "67.06", "S9 lower exclusion estimate")
    numeric_cell(loo.high, "108.05", "S9 upper exclusion estimate")
    return outputs


def paper_sample():
    panel = read(RUN / "data/erco_hourly_full.csv")
    events = read(RUN / "data/erco_events.csv")
    window = read(RUN / "data/erco_event_hourly.csv")
    alternative_events = read(RUN / "recovery/positive_spec/compound_events.csv")
    alternative = json.loads((RUN / "recovery/positive_spec/manifest.json").read_text())
    assert len(panel) == 52601
    assert panel[["temp_c", "dewpoint_c"]].notna().all(axis=1).sum() == 52590
    assert len(events) == 35 and len(window) == 912 and window.event_id.nunique() == 19
    assert window.groupby("event_id").rel_hour.nunique().eq(48).all()
    assert events.strict_p95_p90_hour_count.eq(5).all()
    numeric_cell(events.temp_threshold_used.iloc[0], "33.88", "P90 temperature")
    numeric_cell(events.dew_threshold_used.iloc[0], "20.90", "P75 dew point")
    numeric_cell(alternative["temp_threshold"], "31.56", "P80 temperature")
    numeric_cell(alternative["dew_threshold"], "20.56", "P70 dew point")
    assert len(alternative_events) == 61 and alternative_events.n_post.eq(48).sum() == 14
    return {"load_hours": len(panel), "weather_matched_hours": 52590, "primary_candidates": len(events),
            "complete_events": window.event_id.nunique(), "post_event_hours": len(window),
            "alternative_candidates": len(alternative_events), "alternative_complete_events": 14}


def main():
    comparisons = {}
    for name in ("erco_hourly_full", "erco_event_hourly", "erco_events"):
        rerun, archived = (path / f"{name}.csv" for path in (RUN / "data", DATA / "processed"))
        comparisons[name] = compare_csv(rerun, archived)
        with rerun.open("rb") as a, archived.open("rb") as b:
            comparisons[name]["byte_identical"] = (
                hashlib.file_digest(a, "sha256").digest() == hashlib.file_digest(b, "sha256").digest()
            )

    for path in sorted((DATA / "figure_inputs").glob("*.csv")):
        comparisons[path.stem] = compare_csv(RUN / "figure_inputs" / path.name, path)
    for new, old in [
        ("s8_leave_one_out", "mitigation_ecrre_leave_one_out"),
        ("s9_threshold_grid", "threshold_grid"),
    ]:
        comparisons[new] = compare_csv(RUN / "figure_inputs" / f"{new}.csv",
                                       ARCHIVE / "figure_sources" / f"{old}.csv")

    for folder, archive, names in [
        ("recovery/positive_spec", ARCHIVE / "recovery/positive_spec",
         ("effects", "robustness", "independent_validation")),
        ("recovery/positive_spec_train", ARCHIVE / "recovery/positive_spec_train",
         ("effects", "robustness", "independent_validation")),
        ("recovery/grid_train", ROOT / "results/exploration/results_feasible_grid_train",
         ("threshold_grid", "effects", "robustness", "validation")),
        ("mechanisms", ARCHIVE / "mechanisms",
         ("formation_mechanism_event", "formation_persistence_main", "formation_persistence_robustness",
          "formation_persistence_time_validation", "thermal_memory_refutation_main", "thermal_memory_refutation_robustness",
          "formation_phase_profile", "mitigation_ecrre", "mitigation_ecrre_leave_one_out", "cooling_refutation",
          "cooling_event_phase_contrast")),
    ]:
        for name in names:
            comparisons[f"{folder}/{name}"] = compare_csv(RUN / folder / f"{name}.csv", archive / f"{name}.csv")

    for figure in FIGURES.values():
        for ext in ("pdf", "svg", "png"):
            assert (RUN / "figures" / f"{figure}.{ext}").stat().st_size > 0
    main_tex = (PAPER / "main.tex").read_text()
    supplement_tex = (PAPER / "supplementary_material.tex").read_text()
    report = {"sample": paper_sample(), "csv_comparisons": comparisons,
              "numeric_table_sections": table_values(main_tex, supplement_tex), "figure_exports": FIGURES,
              "archived_method_rows": ["Table 1", "Table 2", "Table S1", "Table S2", "Figure S7",
                                       "Table S8 phase and chronological results", "Figure S5 chronological point"],
              "scope": "CSV numerical and layout-file checks; see reproduction_report.md for specification discrepancies."}
    (RUN / "numerical_checks.json").write_text(json.dumps(report, indent=2) + "\n")
    print("CSV comparisons, numeric printed table cells and figure export presence checked")


if __name__ == "__main__":
    main()
