"""Frozen donor-held-out evaluation and paired cluster bootstrap."""
from __future__ import annotations

import csv
import platform
import sys
import time
from pathlib import Path
import numpy as np
import psutil
from threadpoolctl import threadpool_limits

from .core import DEFAULT_DATA, PROTOCOL, ROOT, digest, load_dataset, matrices, partitions, read_json, write_json
from .models import MODELS, fit, mask_key, masks, predict


def cluster_interval(differences, donors, cfg):
    """Percentile interval for cell-weighted MAE difference, resampling whole donors."""
    donors = np.asarray(donors)
    groups = np.unique(donors)
    sums = np.array([differences[donors == d].sum() for d in groups])
    sizes = np.array([(donors == d).sum() for d in groups])
    rng = np.random.default_rng(cfg["bootstrap_seed"])
    draws = rng.integers(len(groups), size=(cfg["bootstrap_replicates"], len(groups)))
    effects = sums[draws].sum(axis=1) / sizes[draws].sum(axis=1)
    return {"estimate": float(differences.mean()),
            "ci95": np.quantile(effects, [0.025, 0.975]).tolist(), "donors": len(groups)}


def scenario_inputs(x, indices, model, noisy, seed):
    inputs = {b: raw[indices] for b, raw in x.items()}
    if noisy:
        raw = inputs["expression"]
        noise = np.random.default_rng(seed).normal(size=raw.shape)
        inputs["expression"] = raw + 2 * noise * model["scalers"]["expression"]["scale"]
    return inputs


def metrics(predictions, target, radius):
    residual = predictions - target
    return {"n": len(target), "mae": float(abs(residual).mean()),
            "rmse": float(np.sqrt(np.mean(residual ** 2))),
            "coverage": float((abs(residual) <= radius).mean()),
            "mean_width": 2 * radius}


def evaluate_seed(x, y, cells, cfg, seed, writer):
    parts = partitions(cells, seed, cfg)
    model = fit(x, y, parts, cfg, seed)
    test, cal = parts["test"], parts["calibration"]
    donors = [cells[i]["donor_id"] for i in test]
    split_record = {part: {"cells": len(idx), "donors": sorted({cells[i]["donor_id"] for i in idx})}
                    for part, idx in parts.items()}
    record = {"seed": seed, "split": split_record, "metrics": {}, "paired_effects": {}}
    model["intervals"] = {}
    all_blocks = tuple(sorted(x))
    scenarios = [(mask_key(active), active, False) for active in masks(x)]
    scenarios.append(("noisy_expression", all_blocks, True))
    for scenario, active, noisy in scenarios:
        cal_x = scenario_inputs(x, cal, model, noisy, 3000 + seed)
        test_x = scenario_inputs(x, test, model, noisy, 4000 + seed)
        cal_p, _ = predict(model, cal_x, active)
        test_p, _ = predict(model, test_x, active)
        radii = {m: float(np.quantile(abs(values - y[cal]), cfg["calibration_quantile"],
                                     method="higher")) for m, values in cal_p.items()}
        model["intervals"][scenario] = radii
        record["metrics"][scenario] = {m: metrics(values, y[test], radii[m]) for m, values in test_p.items()}
        # Paired predictions on the same cells. All effects subtract the named reference.
        record["paired_effects"][scenario] = {}
        for candidate, reference in (("weighted", "equal"), ("joint", "equal"), ("equal", "prior")):
            deltas = abs(test_p[candidate] - y[test]) - abs(test_p[reference] - y[test])
            record["paired_effects"][scenario][f"{candidate}_minus_{reference}"] = cluster_interval(deltas, donors, cfg)
        for j, i in enumerate(test):
            for m in MODELS:
                point = test_p[m][j]
                writer.writerow([seed, scenario, cells[i]["cell_id"], donors[j], m,
                                 y[i], point, point - radii[m], point + radii[m]])
    return record, model, test


def peak_memory_mb():
    if sys.platform.startswith("win"):
        return psutil.Process().memory_info().peak_wset / 1024 ** 2
    import resource
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value / (1024 ** 2 if sys.platform == "darwin" else 1024)


def run(output, dataset_path=DEFAULT_DATA, config_path=PROTOCOL):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    cfg, data = read_json(config_path), load_dataset(dataset_path)
    cells = data["cells"]
    y = np.array([c["electrophysiology"][cfg["target"]] for c in cells], dtype=float)
    if not np.isfinite(y).all():
        raise ValueError("Eligible cells require a recorded finite target")
    x = matrices(cells, data, cfg["input_blocks"])
    provenance = {"dataset_sha256": digest(dataset_path), "protocol_sha256": digest(config_path),
                  "dataset_id": data["dataset_id"], "protocol_version": cfg["protocol_version"]}
    report = {**provenance, "target": cfg["target"], "n_cells": len(cells),
              "n_donors": len({c["donor_id"] for c in cells}), "runs": []}
    with threadpool_limits(limits=1), (output / "predictions.csv").open("w", newline="", encoding="utf-8") as fp:
        writer = csv.writer(fp)
        writer.writerow(["seed", "scenario", "cell_id", "donor_id", "model", "measured", "predicted", "low", "high"])
        for seed in cfg["split_seeds"]:
            result, model, test = evaluate_seed(x, y, cells, cfg, seed, writer)
            report["runs"].append(result)
            if seed == cfg["split_seeds"][0]:
                checkpoint = {**provenance, "seed": seed, "feature_order": {b: data["groups"][b] for b in x},
                              "target": cfg["target"], "model": model}
                write_json(output / "checkpoint.json", checkpoint)
                profile_x = {b: a[test] for b, a in x.items()}
                latency = {}
                for size in (1, len(test)):
                    batch = {b: a[:size] for b, a in profile_x.items()}
                    timings = []
                    for _ in range(50):
                        before = time.perf_counter_ns()
                        predict(model, batch, tuple(x))
                        timings.append((time.perf_counter_ns() - before) / 1e6)
                    latency[str(size)] = {"median_ms": float(np.median(timings)), "repeats": 50}
    write_json(output / "benchmark.json", report)
    write_json(output / "resources.json", {
        "elapsed_seconds": time.perf_counter() - start, "peak_process_mib": peak_memory_mb(),
        "scope": "Load, fit, calibration, testing, profiling and writing benchmark files; excludes source acquisition and browser.",
        "latency_all_five_predictions": latency, "blas_threads": 1,
        "python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform(),
        "machine": platform.machine(), "processor": platform.processor(),
        "data_bytes": Path(dataset_path).stat().st_size,
        "checkpoint_bytes": (output / "checkpoint.json").stat().st_size,
    })
    return report
