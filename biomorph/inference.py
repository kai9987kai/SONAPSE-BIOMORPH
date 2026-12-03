"""Apply a versioned C1 checkpoint without fitting or reading electrophysiology."""
from __future__ import annotations

import numpy as np
from .core import matrices, translation_registry
from .models import MODELS, mask_key, predict


def infer(cell, dataset, checkpoint, active, model_id="equal", task="patchseq.input_resistance"):
    registration = translation_registry()[task]
    active = tuple(sorted(set(active)))
    if model_id not in MODELS or not set(active) <= set(registration["accepts"]):
        raise ValueError("Unknown model or unsupported input modality")
    if checkpoint["target"] != registration["target"] or checkpoint["dataset_id"] != dataset["dataset_id"]:
        raise ValueError("Checkpoint and dataset/task identities must match")
    for b in registration["accepts"]:
        if dataset["groups"][b] != checkpoint["feature_order"][b]:
            raise ValueError(f"Feature order differs from the checkpoint for {b}")
    # Look only at requested inputs. Holding out an entire block must also prevent preprocessing it.
    widths = checkpoint["feature_order"]
    x = {b: np.full((1, len(names)), np.nan) for b, names in widths.items()}
    x.update(matrices([cell], dataset, active))
    used = tuple(b for b in active if np.isfinite(x[b]).any())
    p, weights = predict(checkpoint["model"], x, used)
    radius = checkpoint["model"]["intervals"][mask_key(used)][model_id]
    value = float(p[model_id][0])
    return {"cell_id": cell["cell_id"], "task": task, "model": model_id, "inputs": list(used),
            "value": value, "low": value - radius, "high": value + radius, "unit": registration["unit"],
            "weights": ({b: float(weights[b][0]) for b in used} if model_id == "weighted" else
                        {b: 1 / len(used) for b in used} if model_id == "equal" else {}),
            "training_prior_only": not used or model_id == "prior", "dataset_sha256": checkpoint["dataset_sha256"]}
