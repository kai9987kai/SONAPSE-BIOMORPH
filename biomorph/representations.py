"""BMRP envelopes preserve biological identity and native payloads across adapters."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any
import math


class Kind(str, Enum):
    SEQUENCE = "sequence"
    VECTOR = "vector"
    TENSOR = "tensor"
    MOLECULE = "molecular_graph"
    CONNECTOME = "connectome_graph"
    EXPRESSION = "sparse_expression"
    POINTS = "point_cloud"
    VOLUME = "volume"
    MESH = "surface_mesh"
    SIGNAL = "time_series"
    DYNAMICS = "dynamical_state"
    TRAJECTORY = "trajectory"
    ENVIRONMENT = "environment"
    PATHWAY = "pathway_graph"
    ANNOTATION = "annotation"


@dataclass(frozen=True)
class Representation:
    entity: str
    organism: str
    tissue: str
    provenance: str
    modality: str
    kind: Kind
    units: dict[str, str]
    coordinates: str | None
    spatial_resolution: str | None
    temporal_resolution: str | None
    missing_mask: dict[str, bool]
    uncertainty: str
    dataset_version: str
    model_version: str | None
    history: tuple[str, ...]
    restrictions: tuple[str, ...]
    payload: Any

    def as_record(self) -> dict:
        return {"protocol": "BMRP/1", **asdict(self)}

    def feature_vector(self, fields: list[str]) -> list[float]:
        if self.kind not in (Kind.EXPRESSION, Kind.VECTOR):
            raise ValueError(f"{self.kind.value} has no tabular adapter")
        values = []
        for name in fields:
            value = self.payload[name]
            if self.missing_mask[name]:
                values.append(math.nan)
            elif isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"Invalid observed value at {self.entity}/{name}")
            else:
                values.append(float(value))
        return values


def measured_block(cell: dict, modality: str, dataset: dict) -> Representation:
    fields = dataset["groups"][modality]
    values = {name: cell.get(modality, {}).get(name) for name in fields}
    return Representation(
        entity=cell["cell_id"], organism="Mus musculus", tissue="primary motor cortex",
        provenance=f"{dataset['dataset_id']}#{cell['cell_id']}", modality=modality,
        kind=Kind.EXPRESSION if modality == "expression" else Kind.VECTOR,
        units={key: dataset["units"][key] for key in fields}, coordinates=None,
        spatial_resolution=None, temporal_resolution=None,
        missing_mask={name: value is None for name, value in values.items()},
        uncertainty="Per-cell measurement error unavailable in feature tables.",
        dataset_version=dataset["dataset_id"], model_version=None,
        history=("publisher feature extraction", "versioned subset preprocessing"),
        restrictions=("research and education",), payload=values,
    )
