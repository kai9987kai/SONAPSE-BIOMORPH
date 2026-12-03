"""Compare fixed passive models to one recorded sweep using frozen test predictions."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from biomorph.core import partitions
from biomorph.simulation import passive_step


def compare():
    files = {
        "predictions":"reports/predictions.csv", "protocol":"configs/milestone_c.json",
        "paired_cells":"datasets/paired_cells.json", "specimens":"datasets/specimen_examples.json"
    }
    def load(key):
        return json.loads((ROOT / files[key]).read_text(encoding="utf-8"))

    config = load("protocol")
    cells = load("paired_cells")["cells"]
    [cell_id] = [key for key, sample in load("specimens").items() if "sweep" in sample]
    sweep = load("specimens")[cell_id]["sweep"]
    seed = 19
    split = partitions(cells, seed, config)
    if cell_id not in {cells[i]["cell_id"] for i in split["test"]}:
        raise ValueError("Example neuron is outside the frozen test set")
    target = config["target"]
    train_r = np.mean([cells[i]["electrophysiology"][target] for i in split["train"]])
    with (ROOT / files["predictions"]).open(encoding="utf-8", newline="") as f:
        models = {
            r["model"]:float(r["predicted"]) for r in csv.DictReader(f)
            if r["seed"] == str(seed) and r["cell_id"] == cell_id and r["scenario"] == "expression+morphology"
        }
    if set(models) != {"prior", "weighted", "equal", "joint", "mlp"} or not np.isclose(models["prior"], train_r):
        raise ValueError("Source predictions or training-mean baseline disagree")
    models["training_mean"] = models.pop("prior")
    t = np.asarray(sweep["time_ms"])
    recorded = np.asarray(sweep["voltage_mv"])
    baseline = sweep["baseline_mv"]
    current = sweep["step_pa"]
    onset, offset = sweep["step_on_ms"], sweep["step_off_ms"]
    tau = 20.0
    windows = {"step":(t >= onset) & (t < offset),
               "last_100_ms_of_step":(t >= offset - 100) & (t < offset),
               "entire_sweep":np.ones(t.shape, dtype=bool)}
    measurements = {}
    for label, resistance in {"no_response":None, **models}.items():
        curve = np.full(t.shape, baseline)
        if resistance is not None:
            # Linear superposition of a step at onset and an equal step subtracted at offset.
            curve += passive_step(np.maximum(t - onset, 0), current, resistance, tau)
            curve -= passive_step(np.maximum(t - offset, 0), current, resistance, tau)
        measurements[label] = {
            "resistance_mohm":resistance,
            "mae_mv":{window:float(np.mean(np.abs(curve[mask] - recorded[mask]))) for window, mask in windows.items()}
        }
    return {
        "cell_id":cell_id, "donor_id":next(c["donor_id"] for c in cells if c["cell_id"] == cell_id),
        "split_seed":seed, "scenario":"expression+morphology",
        "source_asset_id":sweep["asset_id"], "sweep":10, "measured_baseline_mv":baseline, "step_pa":current,
        "step_on_ms":onset, "step_off_ms":offset, "fixed_tau_ms":tau, "bin_width_ms":1,
        "window_samples":{key:int(mask.sum()) for key, mask in windows.items()},
        "measurement":"Mean absolute error against the averages of 25 voltage samples in each 1 ms bin.",
        "conditioning":"Each curve receives the measured pre-step baseline and measured stimulus. Only the resistance prediction hides the electrophysiology block. Tau is fixed; no parameter is fitted to the evaluated sweep.",
        "scope":"One recorded subthreshold trace from one held-out mouse. This descriptive comparison supplies no population-level inference about voltage prediction or spike dynamics.",
        "models":measurements,
        "sha256":{rel:hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() for rel in files.values()}
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "reports/sweep-comparison.json")
    args = parser.parse_args()
    report = compare()
    args.output.write_bytes((json.dumps(report, indent=2, allow_nan=False) + "\n").encode("utf-8"))
    for name, result in report["models"].items():
        print(f"{name:15s} {result['mae_mv']['step']:.4f} mV during the step")
