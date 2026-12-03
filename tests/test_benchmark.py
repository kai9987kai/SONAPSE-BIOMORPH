"""Replay the release and independently score its held-out predictions."""
import csv
import json
import subprocess
import sys
import unittest
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from threadpoolctl import threadpool_limits

from biomorph.core import PROTOCOL, ROOT, load_dataset, matrices, partitions, read_json
from biomorph.inference import infer
from biomorph.models import MODELS, fit, masks, predict


def cli(*args):
    return subprocess.run([sys.executable, "-m", "biomorph", *map(str, args)], cwd=ROOT,
                          capture_output=True, text=True, encoding="utf-8", timeout=120)


class BenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = read_json(PROTOCOL)
        cls.data = load_dataset()
        cls.cells = cls.data["cells"]
        cls.by_id = {c["cell_id"]: c for c in cls.cells}
        cls.report = read_json(ROOT / "reports" / "benchmark.json")
        cls.ck = read_json(ROOT / "reports" / "checkpoint.json")
        cls.blocks = cls.cfg["input_blocks"]
        cls.x = matrices(cls.cells, cls.data, cls.blocks)
        cls.y = np.array([c["electrophysiology"][cls.cfg["target"]] for c in cls.cells])
        cls.split = partitions(cls.cells, cls.ck["seed"], cls.cfg)
        with (ROOT / "reports" / "predictions.csv").open(newline="", encoding="utf-8") as stream:
            cls.rows = list(csv.DictReader(stream))

    def test_fit_does_not_learn_from_test_or_calibration_values(self):
        heldout = np.concatenate([self.split["test"], self.split["calibration"]])
        altered_x = {name: arr.copy() for name, arr in self.x.items()}
        altered_y = self.y.copy()
        for values in altered_x.values():
            values[heldout] = 1e4
        altered_y[heldout] = -8e4
        # Fit, including scale, missing indicators, MLP and validation-derived reliability.
        with threadpool_limits(limits=1):
            original = fit(self.x, self.y, self.split, self.cfg, self.ck["seed"])
            altered = fit(altered_x, altered_y, self.split, self.cfg, self.ck["seed"])
        self.assertEqual(original, altered)

    def test_validation_weights_and_calibration_intervals_recompute(self):
        model = self.ck["model"]
        val = self.split["validation"]
        cal = self.split["calibration"]
        val_x = {name: arr[val] for name, arr in self.x.items()}
        for block in self.blocks:
            values, _ = predict(model, val_x, [block])
            mse = np.mean((values["equal"] - self.y[val]) ** 2)
            self.assertAlmostEqual(model["reliability"][block], 1 / mse, places=10)
        cal_x = {name: arr[cal] for name, arr in self.x.items()}
        for active in masks(self.blocks):
            key = "+".join(active) or "none"
            values, _ = predict(model, cal_x, active)
            for name in MODELS:
                errors = sorted(abs(values[name] - self.y[cal]))
                rank = int(np.ceil(self.cfg["calibration_quantile"] * (len(errors) - 1)))
                self.assertAlmostEqual(model["intervals"][key][name], errors[rank], places=7)

    def test_every_row_pairs_with_an_actual_heldout_measurement(self):
        grouped = defaultdict(list)
        unique_keys = set()
        for row in self.rows:
            seed = int(row["seed"])
            cell_id = row["cell_id"]
            cell = self.by_id[cell_id]
            self.assertEqual(row["donor_id"], cell["donor_id"])
            self.assertEqual(float(row["measured"]), cell["electrophysiology"][self.cfg["target"]])
            key = (seed, row["scenario"], row["model"])
            self.assertNotIn((key, cell_id), unique_keys)
            unique_keys.add((key, cell_id))
            grouped[key].append(row)
        self.assertEqual(len(grouped), len(self.cfg["split_seeds"]) * 5 * len(MODELS))
        for run in self.report["runs"]:
            test_donors = set(run["split"]["test"]["donors"])
            expected_cells = {c["cell_id"] for c in self.cells if c["donor_id"] in test_donors}
            for scenario, metrics in run["metrics"].items():
                for model_id, recorded in metrics.items():
                    rows = grouped[run["seed"], scenario, model_id]
                    self.assertEqual({r["cell_id"] for r in rows}, expected_cells)
                    y = np.array([float(r["measured"]) for r in rows])
                    pred = np.array([float(r["predicted"]) for r in rows])
                    low = np.array([float(r["low"]) for r in rows])
                    high = np.array([float(r["high"]) for r in rows])
                    actual = [np.mean(abs(y - pred)), np.sqrt(np.mean((y - pred) ** 2)),
                              np.mean((low <= y) & (y <= high)), np.mean(high - low)]
                    np.testing.assert_allclose(actual, [recorded[k] for k in
                                               ("mae", "rmse", "coverage", "mean_width")], rtol=1e-8)

    def test_pairwise_cluster_bootstrap_and_primary_contrast(self):
        run = self.report["runs"][0]
        self.assertEqual(run["seed"], 19)
        scenario = "expression+morphology"
        by_model = defaultdict(dict)
        for row in self.rows:
            if int(row["seed"]) == run["seed"] and row["scenario"] == scenario:
                by_model[row["model"]][row["cell_id"]] = abs(float(row["predicted"]) - float(row["measured"]))
        by_mouse = defaultdict(list)
        for cell_id, weighted in by_model["weighted"].items():
            by_mouse[self.by_id[cell_id]["donor_id"]].append(weighted - by_model["equal"][cell_id])
        donors = sorted(by_mouse)
        rng = np.random.default_rng(self.cfg["bootstrap_seed"])
        draws = rng.integers(len(donors), size=(self.cfg["bootstrap_replicates"], len(donors)))
        effects = [np.mean([error for index in sample for error in by_mouse[donors[index]]]) for sample in draws]
        observed = run["paired_effects"][scenario]["weighted_minus_equal"]
        self.assertEqual(observed["donors"], 42)
        self.assertAlmostEqual(observed["estimate"], -0.8257230491731749, places=6)
        np.testing.assert_allclose(np.quantile(effects, [0.025, 0.975]), observed["ci95"], atol=1e-7)
        self.assertLess(run["metrics"][scenario]["joint"]["mae"], run["metrics"][scenario]["weighted"]["mae"])

    def test_file_and_specimen_cli_apply_the_portable_checkpoint(self):
        index = self.split["test"][0]
        cell = self.cells[index]
        expected = infer(cell, self.data, self.ck, ["morphology"], "weighted")
        sample_args = ["--inputs", "morphology", "--model", "weighted"]
        bundled = cli("predict", "--cell", cell["cell_id"], *sample_args)
        self.assertEqual(bundled.returncode, 0, bundled.stderr)
        bundled_output = json.loads(bundled.stdout)
        self.assertEqual(bundled_output["partition"], "test")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "specimen.json"
            path.write_text(json.dumps({"cell_id": cell["cell_id"], "morphology": cell["morphology"]}))
            external = cli("predict", "--record", path, *sample_args)
            self.assertEqual(external.returncode, 0, external.stderr)
            external_output = json.loads(external.stdout)
            for key, value in expected.items():
                self.assertEqual(bundled_output[key], value)
                self.assertEqual(external_output[key], value)
            self.assertIn("external", external_output["partition"])
        bad = cli("predict", "--cell", "unknown-specimen")
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("Unknown cell ID", bad.stderr)

    def test_release_replays_through_normal_cli(self):
        reply = cli("verify")
        self.assertEqual(reply.returncode, 0, reply.stderr)
        result = json.loads(reply.stdout)
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["prediction_rows"], len(self.rows))
