"""Contracts for the released same-cell data, routing and portable predictions."""
import copy
import json
import math
import unittest
from dataclasses import replace
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from biomorph.core import DEFAULT_DATA, PROTOCOL, ROOT, digest, load_dataset, partitions, read_json
from biomorph.inference import infer
from biomorph.models import MODELS
from biomorph.representations import Kind, measured_block
from biomorph.simulation import passive_step


class CoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_dataset()
        cls.cells = cls.data["cells"]
        cls.cfg = read_json(PROTOCOL)
        cls.ck = read_json(ROOT / "reports" / "checkpoint.json")
        cls.index = {c["cell_id"]: c for c in cls.cells}

    def test_released_same_cell_matches_source_measurements(self):
        # Independently read the four SHA-pinned tables at the manifest commit.
        # For the example cell the Gad1 exonic count is 1,348 and the library total is 11,252,383.
        cell = self.index["20171204_sample_2"]
        self.assertEqual(cell["donor_id"], "mouse_GTOKH")
        self.assertAlmostEqual(cell["expression"]["Gad1"], math.log1p(1348e6 / 11252383), places=7)
        self.assertAlmostEqual(cell["morphology"]["dendrite_length_um"], 8523.002323025197)
        self.assertAlmostEqual(cell["electrophysiology"]["input_resistance_mohm"], 72.72588842255729)
        self.assertEqual(self.data["units"]["input_resistance_mohm"], "MΩ")
        self.assertEqual(self.data["units"]["dendrite_length_um"], "µm")
        self.assertEqual(self.data["eligible_cells_before_cap"], 644)
        self.assertEqual(len(self.index), 512)
        self.assertEqual(len({c["donor_id"] for c in self.cells}), 211)
        self.assertNotIn("20171207_sample_1", self.index)
        self.assertEqual(self.ck["dataset_sha256"], digest(DEFAULT_DATA))

    def test_donor_splits_are_exhaustive_disjoint_and_stable(self):
        for seed in self.cfg["split_seeds"]:
            parts = partitions(self.cells, seed, self.cfg)
            self.assertEqual(set(parts), {"train", "validation", "calibration", "test"})
            flattened = np.concatenate(list(parts.values()))
            np.testing.assert_array_equal(np.sort(flattened), np.arange(len(self.cells)))
            donors = {role: {self.cells[i]["donor_id"] for i in indices} for role, indices in parts.items()}
            for left, right in combinations(donors, 2):
                self.assertTrue(donors[left].isdisjoint(donors[right]))
            reversed_cells = list(reversed(self.cells))
            for role, indices in partitions(reversed_cells, seed, self.cfg).items():
                self.assertEqual(donors[role], {reversed_cells[i]["donor_id"] for i in indices})

    def test_loader_rejects_ambiguous_pairing(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cells.json"
            for records in [[self.cells[0], self.cells[0]], [{**self.cells[0], "donor_id": ""}]]:
                path.write_text(json.dumps({"cells": records}), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_dataset(path)

    def test_bmrp_preserves_units_identity_observed_zero_and_missingness(self):
        block = measured_block(self.index["20171204_sample_2"], "expression", self.data)
        self.assertEqual(block.kind, Kind.EXPRESSION)
        self.assertEqual(block.feature_vector(["Pvalb"]), [0.0])
        self.assertFalse(block.missing_mask["Pvalb"])
        envelope = json.loads(json.dumps(block.as_record()))
        self.assertEqual(envelope["protocol"], "BMRP/1")
        self.assertEqual(envelope["entity"], "20171204_sample_2")
        self.assertIn(envelope["entity"], envelope["provenance"])
        self.assertEqual(envelope["dataset_version"], self.data["dataset_id"])
        self.assertEqual(envelope["units"]["Pvalb"], "ln(1 + CPM)")
        self.assertTrue(envelope["history"] and envelope["uncertainty"] and envelope["restrictions"])
        sparse = measured_block(self.index["20180921_sample_3"], "morphology", self.data)
        for name, missing in sparse.missing_mask.items():
            self.assertEqual(math.isnan(sparse.feature_vector([name])[0]), missing)
        with self.assertRaises(ValueError):
            replace(block, kind=Kind.MESH).feature_vector(["Gad1"])
        for invalid in (True, float("inf"), "3.4"):
            with self.assertRaises(ValueError):
                replace(block, payload={**block.payload, "Gad1": invalid}).feature_vector(["Gad1"])

    def test_hidden_target_annotation_and_modality_never_enter_inference(self):
        cell = self.cells[0]
        expression_only = {"cell_id": cell["cell_id"], "expression": cell["expression"]}
        poison = {**expression_only, "electrophysiology": object(), "cell_type": object(),
                  "cell_family": object(), "donor_id": object(), "morphology": object()}
        all_visible = {key: cell[key] for key in ("cell_id", "expression", "morphology")}
        for model in MODELS:
            with self.subTest(model=model):
                expected = infer(expression_only, self.data, self.ck, ["expression"], model)
                self.assertEqual(infer(poison, self.data, self.ck, ["expression"], model), expected)
                self.assertEqual(infer(cell, self.data, self.ck, ["expression", "morphology"], model),
                                 infer(all_visible, self.data, self.ck, ["expression", "morphology"], model))

    def test_missing_modality_routes_and_prior_use_the_matching_interval(self):
        cell = self.cells[0]
        for model in MODELS:
            partial = infer({**cell, "expression": {}}, self.data, self.ck, ["expression", "morphology"], model)
            self.assertEqual(partial, infer(cell, self.data, self.ck, ["morphology"], model))
            empty = infer({"cell_id": cell["cell_id"]}, self.data, self.ck, ["expression", "morphology"], model)
            self.assertEqual(empty["inputs"], [])
            self.assertTrue(empty["training_prior_only"])
            self.assertAlmostEqual(empty["value"], self.ck["model"]["prior"])
            self.assertAlmostEqual(empty["high"] - empty["value"], self.ck["model"]["intervals"]["none"][model])
        single = infer(cell, self.data, self.ck, ["morphology"], "weighted")
        self.assertEqual(single["weights"], {"morphology": 1.0})

    def test_checkpoint_is_portable_and_checks_feature_order_and_version(self):
        serialized = json.loads(json.dumps(self.ck, allow_nan=False))
        active = ["expression", "morphology"]
        expected = infer(self.cells[0], self.data, self.ck, active, "weighted")
        self.assertEqual(expected, infer(self.cells[0], self.data, serialized, active, "weighted"))
        self.assertAlmostEqual(sum(expected["weights"].values()), 1.0)
        for overwrite in ({"dataset_id": "different cohort"}, {"target": "tau_ms"}):
            with self.assertRaises(ValueError):
                infer(self.cells[0], self.data, {**serialized, **overwrite}, active)
        swapped = copy.deepcopy(serialized)
        swapped["feature_order"]["morphology"].reverse()
        with self.assertRaises(ValueError):
            infer(self.cells[0], self.data, swapped, active)
        with self.assertRaises(ValueError):
            infer(self.cells[0], self.data, self.ck, ["electrophysiology"])

    def test_passive_response_matches_units_limits_and_time_constant(self):
        volts_mv = passive_step([0, 20, 1000], current_pa=-50, resistance_mohm=100, tau_ms=20)
        np.testing.assert_allclose(volts_mv, [0, -5 * (1 - math.exp(-1)), -5], atol=1e-9)
        for t, current, resistance, tau in [([-1], -20, 100, 20), ([1], 1, 100, 20),
                                            ([1], -51, 100, 20), ([1], -20, 0, 20),
                                            ([1], -20, 100, 0), ([math.nan], -20, 100, 20)]:
            with self.assertRaises(ValueError):
                passive_step(t, current, resistance, tau)
