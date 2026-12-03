"""Replay the six held-out anatomical reconstructions and one recorded current step."""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from preprocess import HERE, digest, sources


def geometry(path, record):
    nodes = []
    seen = set()
    roots = 0
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            content = line.partition("#")[0].strip()
            if not content:
                continue
            identity, kind, x, y, z, radius, parent = content.split()
            identity, parent = int(identity), int(parent)
            xyzr = [float(coord) for coord in (x, y, z, radius)]
            if identity in seen or (parent != -1 and parent not in seen):
                raise ValueError(f"Invalid SWC tree in {path.name}")
            if not all(math.isfinite(coord) for coord in xyzr) or xyzr[3] < 0:
                raise ValueError(f"Invalid geometry in {path.name}")
            seen.add(identity)
            roots += int(parent == -1)
            nodes.append([identity, int(kind), *xyzr, parent])
    if not nodes or roots != 1:
        raise ValueError(f"Expected a tree with one root in {path.name}")
    return {"nodes": nodes, "unit": "µm", "archive_id": record["archive_id"],
            "source_url": "https://neuromorpho.org/neuron_info.jsp?neuron_name=" + record["cell_id"]}


def measured_sweep(path, record, donor_id):
    import h5py  # Only raw NWB replay needs h5py; the shipped studio uses plain JSON.

    with h5py.File(path, "r") as handle:
        if handle["general/subject/subject_id"][()].decode("utf-8") != donor_id:
            raise ValueError("Source NWB donor mismatch")
        response = handle["acquisition/CurrentClampSeries010"]
        stimulus = handle["stimulus/presentation/CurrentClampStimulusSeries010"]
        rate = float(response["starting_time"].attrs["rate"])
        if rate != 25_000 or rate != stimulus["starting_time"].attrs["rate"]:
            raise ValueError("Unexpected NWB sample rate")
        voltage = response["data"][:]
        current = stimulus["data"][:]
        sample_count = len(voltage)
        if sample_count != 22_500 or current.shape != voltage.shape or not np.isfinite(voltage).all():
            raise ValueError("Unexpected source sweep")
        # This pinned archive stores values already in the authors' mV/pA convention.
        start, stop = np.flatnonzero(np.diff(current) != 0) + 1
        step_pa = float(current[start])
        if step_pa != -40 or start != 2500 or stop != 17500:
            raise ValueError("Expected a 600 ms, minus 40 pA step in sweep 010")
        voltage_mv = voltage.reshape(-1, 25).mean(axis=1)
        time_ms = ((np.arange(len(voltage_mv)) * 25 + 12) * 1000 / rate).round(3)
        return {
            "label":"Recorded current-clamp sweep 010", "unit":"mV", "sample_rate_hz":rate,
            "time_ms":time_ms.tolist(), "voltage_mv":voltage_mv.round(6).tolist(),
            "baseline_mv":round(float(voltage[:start].mean()), 6), "step_pa":step_pa,
            "step_on_ms":start * 1000 / rate, "step_off_ms":stop * 1000 / rate,
            "source_url":"https://identifiers.org/DANDI:000008/0.211014.0809",
            "asset_id":record["archive_id"], "samples_per_plot_bin":25,
            "unit_note":"Numeric arrays interpreted as mV/pA by the study authors. NWB unit tags are inconsistent."
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--download", action="store_true", help="Allow the seven public files (8.64 MB total).")
    parser.add_argument("--output", type=Path, default=HERE / "specimen_examples.json")
    args = parser.parse_args()
    manifest = json.loads((HERE / "manifests/specimen_examples.json").read_text(encoding="utf-8"))
    cells = json.loads((HERE / "paired_cells.json").read_text(encoding="utf-8"))["cells"]
    donors = {row["cell_id"]:row["donor_id"] for row in cells}
    sources(args.cache, manifest, args.download)
    observations = {}
    for record in manifest["inputs"]:
        cell_id = record["cell_id"]
        if cell_id not in donors or not record["name"].startswith(cell_id + "."):
            raise ValueError("Display exemplar has no matching empirical row")
        sample = observations.setdefault(cell_id, {})
        path = args.cache / record["name"]
        if record["format"] == "SWC":
            sample["geometry"] = geometry(path, record)
        else:
            sample["sweep"] = measured_sweep(path, record, donors[cell_id])
    staged = None
    try:
        with NamedTemporaryFile(dir=args.output.parent, delete=False, mode="w", encoding="utf-8", newline="\n") as f:
            staged = Path(f.name)
            json.dump(observations, f, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            f.write("\n")
        os.replace(staged, args.output)
    finally:
        if staged:
            staged.unlink(missing_ok=True)
    print(f"{len(observations)} geometries, 1 recorded sweep, SHA-256 {digest(args.output)}")


if __name__ == "__main__":
    main()
