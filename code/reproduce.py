"""Run the archived-data reproduction workflow without invoking model fitting."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = "results/reproduced"
STAGES = {
    "verify-data": [["raw_inputs.py"]],
    "build-data": [["data_build_fallback.py"]],
    "recovery-main": [["main_analysis.py", "--input", "data/processed/erco_hourly_full.csv"]],
    "grid": [["feasible_grid_analysis.py", "--threshold-scope", "all"],
             ["feasible_grid_analysis.py", "--threshold-scope", "train",
              "--out", f"{OUT}/recovery/grid_train"]],
    "alternative": [["positive_spec_analysis.py", "--threshold-scope", "all"],
                    ["positive_spec_analysis.py", "--threshold-scope", "train",
                     "--out", f"{OUT}/recovery/positive_spec_train"]],
    "recovery-summary": [["finalize_results.py"]],
    "formation": [["deepening/formation_analysis.py"], ["deepening/formation_time_validation.py"],
                  ["deepening/formation_phase_profile.py"]],
    "mitigation": [["deepening/mitigation_analysis.py"]],
    "tables": [["paper_tables.py"]],
    "figures": [["figures/render_paper.py"]],
    "check": [["verify_results.py"]],
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["all", *STAGES])
    args = parser.parse_args()

    env = os.environ.copy()
    for key, directory in (("TMPDIR", "tmp"), ("XDG_CACHE_HOME", "cache"),
                           ("MPLCONFIGDIR", "matplotlib")):
        path = ROOT / ".runtime" / directory
        path.mkdir(parents=True, exist_ok=True)
        env[key] = str(path)
    env.update(PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
               OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    stages = STAGES if args.stage == "all" else [args.stage]
    for stage in stages:
        for script, *options in STAGES[stage]:
            command = [f"code/{script}", *options]
            print(f"[{stage}] {' '.join(command)}", flush=True)
            subprocess.run([sys.executable, "-B", *command], cwd=ROOT, env=env, check=True)


if __name__ == "__main__":
    main()
