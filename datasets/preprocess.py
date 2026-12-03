"""Rebuild the bounded Scala et al. subset from four immutable source tables."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen

import numpy as np

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "manifests" / "scala_patchseq.json"


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(256 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def verify(path: Path, record: dict) -> None:
    if path.stat().st_size != record["bytes"] or digest(path) != record["sha256"]:
        raise ValueError(f"Size or checksum mismatch for {path.name}")


def sources(cache: Path, manifest: dict, download: bool) -> None:
    cache.mkdir(parents=True, exist_ok=True)
    for record in manifest["inputs"]:
        path = cache / record["name"]
        if path.exists():
            verify(path, record)
            continue
        if not download:
            raise FileNotFoundError(f"{path} missing. Supply the verified cache or opt in with --download.")
        url = record.get("url") or manifest["download_base"] + path.name
        request = Request(url, headers={"User-Agent": "SONAPSE-BIOMORPH/0.1 research dataset replay"})
        staged = None
        try:
            with urlopen(request, timeout=30) as response, NamedTemporaryFile(dir=cache, delete=False) as target:
                staged = Path(target.name)
                remaining = record["bytes"]
                while remaining > 0:
                    chunk = response.read(min(remaining, 256 * 1024))
                    if not chunk:
                        break
                    target.write(chunk)
                    remaining -= len(chunk)
                if response.read(1):
                    raise ValueError(f"{path.name} exceeds the pinned size")
            verify(staged, record)
            os.replace(staged, path)
        finally:
            if staged:
                staged.unlink(missing_ok=True)


def table(path: Path, key: str, delimiter: str = ",") -> dict:
    with path.open(encoding="utf-8", newline="") as handle:
        records = {}
        for row in csv.DictReader(handle, delimiter=delimiter):
            identity = row[key]
            if not identity or identity in records:
                raise ValueError(f"Missing or duplicate cell identifier in {path.name}")
            records[identity] = row
    return records


def features(row: dict, fields: dict) -> dict:
    result = {}
    for name, (column, _) in fields.items():
        raw = row[column].strip()
        number = float(raw) if raw else float("nan")
        result[name] = number if math.isfinite(number) else None
    return result


def expression(path: Path, candidates: set[str], markers: list[str]) -> dict:
    # Stream one gene at a time, retaining one library total per cell and the marker panel.
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        ids = next(csv.reader([next(handle)]))[1:]
        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate source expression cell IDs")
        totals = np.zeros(len(ids), dtype=np.int64)
        found = {}
        for line in handle:
            gene, raw = line.rstrip().split(",", 1)
            counts = np.fromstring(raw, dtype=np.int64, sep=",")
            if len(counts) != len(ids) or np.any(counts < 0):
                raise ValueError(f"Invalid expression row for {gene}")
            totals += counts
            if gene in markers:
                if gene in found:
                    raise ValueError(f"Duplicate marker {gene}")
                found[gene] = counts
    if set(found) != set(markers):
        raise ValueError(f"Missing marker genes: {set(markers) - set(found)}")
    return {
        cell_id: {gene: round(math.log1p(int(found[gene][i]) * 1_000_000 / int(totals[i])), 8) for gene in markers}
        for i, cell_id in enumerate(ids) if cell_id in candidates and totals[i] > 0
    }


def build(cache: Path, manifest: dict) -> dict:
    metadata = table(cache / "m1_patchseq_meta_data.csv", "Cell", "\t")
    morph = table(cache / "m1_patchseq_morph_features.csv", "cell id")
    ephys = table(cache / "m1_patchseq_ephys_features.csv", "cell id")
    fields = manifest["field_map"]
    cells = {}
    for cell_id in metadata.keys() & morph.keys() & ephys.keys():
        meta = metadata[cell_id]
        if meta["Exclusion reasons"].strip() or not meta["Mouse"].strip() or cell_id == "20171207_sample_1":
            continue
        shape = features(morph[cell_id], fields["morphology"])
        physiology = features(ephys[cell_id], fields["electrophysiology"])
        if physiology["input_resistance_mohm"] is None or all(v is None for v in shape.values()):
            continue
        cells[cell_id] = {
            "cell_id":cell_id, "donor_id":meta["Mouse"], "cell_type":meta["RNA type"] or None,
            "cell_family":meta["RNA family"] or None, "morphology":shape, "electrophysiology":physiology
        }
    measured = expression(cache / "m1_patchseq_exon_counts.csv.gz", set(cells), fields["expression"])
    selected = sorted(measured, key=lambda key: hashlib.sha256(key.encode("utf-8")).digest())[:512]
    for cell_id in selected:
        cells[cell_id]["expression"] = measured[cell_id]
    units = {gene: "ln(1 + CPM)" for gene in fields["expression"]}
    for group in ("morphology", "electrophysiology"):
        units.update({name: spec[1] for name, spec in fields[group].items()})
    return {
        "dataset_id":manifest["dataset_id"], "organism":manifest["organism"], "tissue":manifest["tissue"],
        "groups":{group:list(values) for group, values in fields.items()}, "units":units,
        "eligible_cells_before_cap":len(measured),
        "cells":[cells[cell_id] for cell_id in sorted(selected)]
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True, help="Directory for the four source files, total 18.1 MB.")
    parser.add_argument("--download", action="store_true", help="Allow HTTPS retrieval for missing cached sources.")
    parser.add_argument("--output", type=Path, default=HERE / "paired_cells.json")
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    sources(args.cache, manifest, args.download)
    data = build(args.cache, manifest)
    encoded = (json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8")
    staged = None
    try:
        with NamedTemporaryFile(dir=args.output.parent, delete=False) as handle:
            staged = Path(handle.name)
            handle.write(encoded)
        os.replace(staged, args.output)
    finally:
        if staged:
            staged.unlink(missing_ok=True)
    print(f"{len(data['cells'])} cells, {len({r['donor_id'] for r in data['cells']})} mice, SHA-256 {digest(args.output)}")


if __name__ == "__main__":
    main()
