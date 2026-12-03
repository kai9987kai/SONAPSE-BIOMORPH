"""Recompute deterministic outputs in isolation and compare numerical content."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import math
from .core import ROOT, read_json
from .evaluation import run


def compare(expected, actual, path):
    if isinstance(expected, dict) and isinstance(actual, dict) and expected.keys() == actual.keys():
        for k in expected:
            compare(expected[k], actual[k], f"{path}.{k}")
    elif isinstance(expected, list) and isinstance(actual, list) and len(expected) == len(actual):
        for i, (a, b) in enumerate(zip(expected, actual)):
            compare(a, b, f"{path}[{i}]")
    elif isinstance(expected, (float, int)) and isinstance(actual, (float, int)):
        if not math.isclose(expected, actual, rel_tol=1e-7, abs_tol=1e-7):
            raise ValueError(f"Replay mismatch in {path}: {expected} vs {actual}")
    elif expected != actual:
        raise ValueError(f"Replay mismatch in {path}")


def verify(reference=ROOT / "reports"):
    reference = Path(reference)
    with TemporaryDirectory(prefix="biomorph-replay-") as tmp:
        new = Path(tmp)
        run(new)
        for name in ["benchmark.json", "checkpoint.json"]:
            compare(read_json(reference / name), read_json(new / name), name)
        with (reference / "predictions.csv").open(newline="") as original, (new / "predictions.csv").open(newline="") as replay:
            orig_rows, new_rows = list(csv.reader(original)), list(csv.reader(replay))
        if len(orig_rows) != len(new_rows) or orig_rows[0] != new_rows[0]:
            raise ValueError("Prediction table differs in size or schema")
        for i, (a, b) in enumerate(zip(orig_rows[1:], new_rows[1:]), start=2):
            compare(a[:5], b[:5], f"predictions row {i} identity")
            compare(list(map(float, a[5:])), list(map(float, b[5:])), f"predictions row {i}")
        return {"status": "verified", "prediction_rows": len(new_rows) - 1,
                "numeric_relative_and_absolute_tolerance": 1e-7}
