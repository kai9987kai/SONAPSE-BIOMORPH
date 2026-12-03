"""Small portable regression models. All preprocessing is fitted on training donors."""
from __future__ import annotations

from itertools import combinations
import numpy as np


def masks(blocks):
    return [tuple(group) for size in range(len(blocks) + 1)
            for group in combinations(sorted(blocks), size)]


def mask_key(active):
    return "+".join(sorted(active)) or "none"


def fit_scaler(x):
    observed = np.isfinite(x)
    counts = np.maximum(observed.sum(axis=0), 1)
    center = np.where(observed, x, 0.0).sum(axis=0) / counts
    variance = np.where(observed, (x - center) ** 2, 0.0).sum(axis=0) / counts
    scale = np.sqrt(variance)
    return {"center": center.tolist(), "scale": np.where(scale > 1e-9, scale, 1.0).tolist()}


def design(x, scaler):
    missing = ~np.isfinite(x)
    z = (x - scaler["center"]) / scaler["scale"]
    return np.column_stack((np.where(missing, 0, z), missing.astype(float)))


def fit_ridge(x, y, penalty):
    center_x, center_y = x.mean(axis=0), y.mean()
    centered = x - center_x
    beta = np.linalg.solve(centered.T @ centered + penalty * np.eye(x.shape[1]),
                           centered.T @ (y - center_y))
    return {"coef": beta.tolist(), "intercept": float(center_y - center_x @ beta)}


def ridge(x, model):
    return x @ model["coef"] + model["intercept"]


def fit_mlp(x, y, cfg, seed):
    """Full-batch two-layer tanh regressor, trained with a fixed Adam budget."""
    rng = np.random.default_rng(seed)
    width = cfg["mlp_hidden"]
    center, scale = float(y.mean()), max(float(y.std()), 1e-8)
    target = (y - center) / scale
    params = [rng.normal(0, 1 / np.sqrt(x.shape[1]), (x.shape[1], width)),
              np.zeros(width), rng.normal(0, 1 / np.sqrt(width), width), np.zeros(1)]
    first = [np.zeros_like(p) for p in params]
    second = [np.zeros_like(p) for p in params]
    for step in range(1, cfg["mlp_epochs"] + 1):
        w, b, v, c = params
        h = np.tanh(x @ w + b)
        error = 2 * (h @ v + c - target) / len(y)
        delta = error[:, None] * v * (1 - h * h)
        grads = [x.T @ delta, delta.sum(axis=0), h.T @ error, np.array([error.sum()])]
        for i, grad in enumerate(grads):
            first[i] = 0.9 * first[i] + 0.1 * grad
            second[i] = 0.999 * second[i] + 0.001 * grad ** 2
            corrected = first[i] / (1 - 0.9 ** step)
            rms = np.sqrt(second[i] / (1 - 0.999 ** step))
            params[i] -= cfg["mlp_learning_rate"] * corrected / (rms + 1e-8)
    return {"parameters": [p.tolist() for p in params], "center": center, "scale": scale}


def mlp(x, model):
    w, b, v, c = model["parameters"]
    return (np.tanh(x @ w + b) @ v + c) * model["scale"] + model["center"]


def fit(x, y, parts, config, seed):
    train, val = parts["train"], parts["validation"]
    result = {"prior": float(y[train].mean()), "scalers": {}, "specialists": {},
              "reliability": {}, "joint": {}, "mlp": {}}
    inputs = {}
    for block, raw in x.items():
        scaler = fit_scaler(raw[train])
        result["scalers"][block] = scaler
        inputs[block] = design(raw, scaler)
        specialist = fit_ridge(inputs[block][train], y[train], config["ridge_penalty"])
        result["specialists"][block] = specialist
        err = ridge(inputs[block][val], specialist) - y[val]
        result["reliability"][block] = 1 / max(float(np.mean(err ** 2)), 1e-12)
    for active in masks(x):
        if not active:
            continue
        key = mask_key(active)
        stacked = np.column_stack([inputs[b][train] for b in active])
        result["joint"][key] = (result["specialists"][active[0]] if len(active) == 1
                                else fit_ridge(stacked, y[train], config["ridge_penalty"]))
        result["mlp"][key] = fit_mlp(stacked, y[train], config, seed)
    return result


MODELS = {"equal": "Equal specialist fusion", "weighted": "Reliability-weighted fusion",
          "joint": "Joint ridge regression", "mlp": "Small neural network",
          "prior": "Training mean"}


def predict(model, x, active):
    """Predict for a batch. Route naturally missing blocks like explicitly hidden blocks."""
    unknown = set(active) - model["specialists"].keys()
    if unknown:
        raise ValueError(f"Unknown modalities: {unknown}")
    active = tuple(sorted(set(active)))
    count = len(next(iter(x.values())))
    predictions = {name: np.full(count, model["prior"]) for name in MODELS}
    weights = {b: np.zeros(count) for b in model["specialists"]}
    available = {b: np.isfinite(x[b]).any(axis=1) for b in active}
    for subset in masks(active):
        if not subset:
            continue
        rows = np.ones(count, dtype=bool)
        for b in active:
            rows &= available[b] if b in subset else ~available[b]
        if not rows.any():
            continue
        designs = {b: design(x[b][rows], model["scalers"][b]) for b in subset}
        scores = np.column_stack([ridge(designs[b], model["specialists"][b]) for b in subset])
        local_weights = np.array([model["reliability"][b] for b in subset])
        local_weights /= local_weights.sum()
        for b, weight in zip(subset, local_weights):
            weights[b][rows] = weight
        predictions["equal"][rows] = scores.mean(axis=1)
        predictions["weighted"][rows] = scores @ local_weights
        stacked = np.column_stack(list(designs.values()))
        key = mask_key(subset)
        predictions["joint"][rows] = ridge(stacked, model["joint"][key])
        predictions["mlp"][rows] = mlp(stacked, model["mlp"][key])
    return predictions, weights
