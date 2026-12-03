"""Export every clean input-mask response for the primary split to an offline bundle."""
from __future__ import annotations

import json
from pathlib import Path
from .core import DEFAULT_DATA, PROTOCOL, ROOT, digest, load_dataset, matrices, partitions, read_json
from .models import MODELS, masks, mask_key, predict

LIMITATIONS = [
    "Room-temperature mouse primary motor cortex recordings from one study. Transfer to other tissues, temperatures or species is untested.",
    "The interval uses absolute errors on separate calibration mice. A particular neuron's true resistance can lie outside it.",
    "Reconstruction and quality-control availability select which cells enter this cohort.",
    "The annotation is a reference transcriptomic assignment. Both that label and the entire electrophysiology block are excluded from model inputs.",
]


def export_studio(report_dir, target_path, data_path=DEFAULT_DATA):
    data = load_dataset(data_path)
    cfg = read_json(PROTOCOL)
    checkpoint = read_json(Path(report_dir) / "checkpoint.json")
    report = read_json(Path(report_dir) / "benchmark.json")
    if any(a["dataset_sha256"] != digest(data_path) or a["protocol_sha256"] != digest(PROTOCOL)
           for a in (checkpoint, report)):
        raise ValueError("Benchmark, checkpoint and data must use the same version")
    seed = checkpoint["seed"]
    blocks = cfg["input_blocks"]
    idx = partitions(data["cells"], seed, cfg)["test"]
    source_cells = [data["cells"][i] for i in idx]
    exemplars = read_json(ROOT / "datasets" / "specimen_examples.json")
    if not set(exemplars).issubset(c["cell_id"] for c in source_cells):
        raise ValueError("Each displayed geometry or sweep must match a held-out specimen")
    x = matrices(source_cells, data, blocks)
    cells = []
    for c in source_cells:
        features = {b: [{"label": k.replace("_", " "), "value": c[b].get(k), "unit": data["units"][k]}
                        for k in data["groups"][b]] for b in blocks}
        cells.append({"id": c["cell_id"], "group": c["donor_id"], "annotation": c["cell_type"],
                      "features": features, "measured": c["electrophysiology"][cfg["target"]], "predictions": {},
                      **exemplars.get(c["cell_id"], {})})
    for active in masks(blocks):
        key = mask_key(active)
        predictions, weights = predict(checkpoint["model"], x, active)
        for i, c in enumerate(cells):
            routed = c["predictions"][key] = {}
            for m, values in predictions.items():
                radius = checkpoint["model"]["intervals"][key][m]
                value = float(values[i])
                routed[m] = {"value": value, "low": value - radius, "high": value + radius}
                if m in ("weighted", "equal"):
                    routed[m]["weights"] = {b: (float(weights[b][i]) if m == "weighted" else 1 / len(active))
                                            for b in active}
    scores = report["runs"][0]["metrics"]
    bench = [{"model": m, "mask": key, **row} for key, by_model in scores.items()
             for m, row in by_model.items()]
    package = {
        "checkpoint": checkpoint["model"], "feature_order": checkpoint["feature_order"],
        "title": "Neural Digital Twin", "dataset": {"name": "Scala et al. · Mouse motor cortex Patch-seq",
            "url": "https://github.com/berenslab/mini-atlas/tree/3bf98a524b8e48aa8647e1b9ae8f2351d9c712c9",
            "organism": "Mus musculus", "tissue": "Primary motor cortex",
            "source_note": "Same-cell Patch-seq feature tables from Scala et al. (2020), BICCN. Derived subset, CC BY 4.0.",
            "sha256": checkpoint["dataset_sha256"]},
        "target": {"label": cfg["target_label"], "unit": data["units"][cfg["target"]]},
        "modalities": [{"id": "expression", "label": "Gene expression"}, {"id": "morphology", "label": "Dendrite morphology"}],
        "models": [{"id": k, "label": v} for k, v in MODELS.items()], "default_model": "equal",
        "interval_note": "Nominal 90% empirical prediction interval, calibrated on separate mice for the selected model and mask.",
        "seed": seed, "cells": cells, "benchmark": bench, "limitations": LIMITATIONS,
    }
    output = Path(target_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(package, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    output.write_text("window.BIOMORPH_STUDIO = " + content + ";\n", encoding="utf-8")
    return len(cells)
