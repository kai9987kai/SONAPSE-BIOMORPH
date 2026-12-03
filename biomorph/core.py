"""Identity-checked specialist input routing and a bounded translation registry."""
from __future__ import annotations

import hashlib
import json
import sysconfig
from pathlib import Path
import numpy as np

from .representations import measured_block

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / "configs" / "milestone_c.json").is_file():
    ROOT = Path(sysconfig.get_path("data")) / "share" / "sonapse-biomorph"
DEFAULT_DATA = ROOT / "datasets" / "paired_cells.json"
PROTOCOL = ROOT / "configs" / "milestone_c.json"


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(content, ensure_ascii=False, allow_nan=False,
                              indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_dataset(path=DEFAULT_DATA):
    data = read_json(path)
    seen = set()
    for cell in data["cells"]:
        cell_id = cell["cell_id"]
        if not cell_id or cell_id in seen or not cell["donor_id"]:
            raise ValueError("Each paired cell requires a unique identity and donor")
        seen.add(cell_id)
    return data


def route_cell(cell, data, blocks):
    return {block: measured_block(cell, block, data).feature_vector(data["groups"][block])
            for block in blocks}


def matrices(cells, dataset, blocks):
    rows = [route_cell(cell, dataset, blocks) for cell in cells]
    return {block: np.array([row[block] for row in rows], dtype=float) for block in blocks}


def partitions(cells, seed, config):
    groups = np.array(sorted({cell["donor_id"] for cell in cells}))
    if len(groups) < 6:
        raise ValueError("The four-way protocol requires at least six distinct donors")
    shuffled = np.random.default_rng(seed).permutation(groups).tolist()
    memberships = {}
    for name, fraction in config["split_fractions"].items():
        count = max(1, round(len(groups) * fraction))
        memberships[name], shuffled = shuffled[:count], shuffled[count:]
    memberships["train"] = shuffled
    return {name: np.array([i for i, c in enumerate(cells) if c["donor_id"] in group], dtype=int)
            for name, group in memberships.items()}


def translation_registry():
    return {"patchseq.input_resistance": {
        "accepts": ["expression", "morphology"],
        "target_block": "electrophysiology", "target": "input_resistance_mohm",
        "unit": "MΩ", "output": "conditional point prediction and empirical interval",
        "status": "statistical predictor",
    }}
