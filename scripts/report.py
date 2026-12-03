"""Render the C1 study from released receipts. Run after the benchmark and sweep comparison."""
import csv
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from biomorph.core import read_json
from biomorph.evaluation import cluster_interval
from biomorph.models import MODELS


def main():
    folder = ROOT / "reports"
    study = read_json(folder / "benchmark.json")
    cfg = read_json(ROOT / "configs/milestone_c.json")
    sweep = read_json(folder / "sweep-comparison.json")
    resources = read_json(folder / "resources.json")
    with (folder / "predictions.csv").open(newline="", encoding="utf-8") as fp:
        rows = list(csv.DictReader(fp))
    primary = study["runs"][0]
    both = "expression+morphology"
    report = [
        "# Predicting a hidden neuronal input resistance from same-cell RNA and morphology",
        "",
        "## Question and empirical basis", "",
        "Does validation-weighted specialist fusion improve input-resistance prediction under missing or noisy measurements? This engineering study uses published, paired Patch-seq measurements and a bounded, CPU-only benchmark. The historical TETHER digit experiments motivated the prespecified comparison.",
        "",
        "Scala et al. measured RNA, morphology and physiology in individual mouse motor-cortex neurons. Prior studies already demonstrated cross-modal neuronal prediction, including coupled autoencoders. The contribution here is a small replayable comparison and an inspectable specimen-level release. [Scala et al.](https://doi.org/10.1038/s41586-020-2907-3) · [Gala et al.](https://doi.org/10.1038/s43588-021-00030-1) · [Central evidence](../biomorph/evidence/registry.json)",
        "", "## Methods", "",
        f"Four checked source tables yielded 644 eligible cells. A deterministic ID hash selected {study['n_cells']} cells from {study['n_donors']} mice. The inputs were ten log-normalized RNA markers and six summaries from traced neuronal morphology. The recorded target was input resistance in MΩ. Models had no access to any electrophysiological measurement, RNA-type annotation or donor ID as a feature.",
        "",
        "For each seed, split unique mice into independent fitting, weighting-validation, interval-calibration and test partitions. Each ridge specialist uses its training mean to impute missing entries, appends a missingness indicator and applies an L2 penalty of 8. The matched weighted arm uses inverse validation mean squared error. A joint ridge and a 12-hidden-unit tanh MLP trained for 180 full-batch steps provide conventional alternatives. A completely hidden input falls back to the training mean. Both complete and single-block models are fitted with the same training set. [Frozen protocol](../configs/milestone_c.json)",
        "",
        "Calibration uses the higher 90th-percentile absolute residual separately by model and input condition. Artificial expression noise has two training standard deviations per feature, with independent validation-of-coverage and test draws. The primary effect is the cell-weighted difference in absolute error for weighted minus equal fusion on the first clean split. All confidence intervals use 2,000 whole-test-mouse bootstrap resamples. These intervals condition on the fitted models. Secondary contrasts are descriptive and have no multiplicity adjustment.",
        "", "## Held-out results", "",
        "Mean absolute error in MΩ. Each split holds out 42 mice. Split seeds reuse the same cohort.", "",
        "| Split | Test cells | Training mean | Expression ridge | Morphology ridge | Joint ridge | Small MLP, both | Equal fusion | Weighted fusion |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in study["runs"]:
        m, mb = r["metrics"], r["metrics"][both]
        vals = [mb["prior"], m["expression"]["joint"], m["morphology"]["joint"],
                mb["joint"], mb["mlp"], mb["equal"], mb["weighted"]]
        report.append(f"| {r['seed']} | {mb['equal']['n']} | " + " | ".join(f"{v['mae']:.2f}" for v in vals) + " |")
    report += ["", "### Matched coordination ablation", "",
        "Signed differences in MAE are in MΩ. Negative favors weighting. The brackets give 95% donor-bootstrap intervals.", "",
        "| Split | Both inputs | Noisy expression + morphology | Expression alone | Morphology alone | Neither input |",
        "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for r in study["runs"]:
        cells = []
        for scenario in (both, "noisy_expression", "expression", "morphology", "none"):
            a = r["paired_effects"][scenario]["weighted_minus_equal"]
            cells.append(f"{a['estimate']:+.2f} [{a['ci95'][0]:+.2f}, {a['ci95'][1]:+.2f}]")
        report.append(f"| {r['seed']} | " + " | ".join(cells) + " |")
    report += ["", "With a single available expert, normalization assigns it unit weight. With both hidden, all models return the training prior. Clean validation weights favor expression and therefore amplify its contribution even when the expression readings are subsequently disturbed.",
        "", "### Contribution of morphology", "",
        "The following secondary paired contrast adds morphology to an expression-only ridge while keeping the target and donors fixed. This isolates the contribution of the measured features without changing to a specialist coordinator.", "",
        "| Split | Joint minus expression-only MAE, MΩ | 95% interval |", "| --- | ---: | --- |"]
    for r in study["runs"]:
        records = {s: {row["cell_id"]: row for row in rows if row["seed"] == str(r["seed"]) and
                       row["model"] == "joint" and row["scenario"] == s} for s in (both, "expression")}
        ids = sorted(records[both])
        def errors(s):
            return np.array([abs(float(records[s][i]["predicted"]) - float(records[s][i]["measured"])) for i in ids])
        a = cluster_interval(errors(both) - errors("expression"), [records[both][i]["donor_id"] for i in ids], cfg)
        report.append(f"| {r['seed']} | {a['estimate']:+.2f} | [{a['ci95'][0]:+.2f}, {a['ci95'][1]:+.2f}] |")
    report += ["", "### Calibration and uncertainty", "",
        "First split with both inputs. Measured interval width conveys how uncertain a single-cell estimate remains.", "",
        "| Model | RMSE, MΩ | Interval coverage | Mean interval width, MΩ |", "| --- | ---: | ---: | ---: |"]
    for m, label in MODELS.items():
        v = primary["metrics"][both][m]
        report.append(f"| {label} | {v['rmse']:.2f} | {v['coverage']:.1%} | {v['mean_width']:.2f} |")
    sw = sweep["models"]
    report += ["", "## One same-cell electrical comparison", "",
        f"For {sweep['cell_id']}, sweep {sweep['sweep']} has a {sweep['step_pa']:.0f} pA subthreshold current step. A passive RC curve uses the measured baseline and stimulus, a fixed 20 ms time constant and resistance inferred from the other modalities. During 600 one-millisecond bins, voltage MAE was {sw['weighted']['mae_mv']['step']:.2f} mV with weighted fusion, {sw['equal']['mae_mv']['step']:.2f} mV with equal fusion, {sw['training_mean']['mae_mv']['step']:.2f} mV with training-mean resistance and {sw['no_response']['mae_mv']['step']:.2f} mV with a flat baseline. This single illustrative trace gives no evidence for spike prediction across mice. [Sweep receipt and conditioning](sweep-comparison.json)",
        "", "## Interpretation", "",
        "Expression carried more predictive information than the morphology panel on the primary split. Conventional joint ridge had the lowest error among both-input models on two splits. A small clean benefit for weighted fusion over equal fusion coexisted with consistently greater error under the frozen corruption. The observed effects depend on both the comparator and the measurement condition. The control remains the studio default.",
        "",
        "The clean-versus-corrupted reversal addresses H1 only under this stress protocol. H5 and H6 have a single held-out resistance endpoint. H7 has a working local implementation and measured resource use. H2–H4, external-cohort transfer, physiological-temperature performance and population-level waveform accuracy remain open. Extended claims would require new evidence. [Limitations and unsupported capabilities](../docs/scientific-limitations.md)",
        "", "## Reproduction and computational cost", "",
        f"The bundled run used one numerical thread, {resources['elapsed_seconds']:.2f} seconds and {resources['peak_process_mib']:.1f} MiB peak process memory. The checkpoint occupies {resources['checkpoint_bytes']:,} bytes. Timings exclude optional source acquisition and browser rendering. The frozen output has {len(rows):,} sample/model/scenario rows. Run `python -m biomorph verify` to replay them. [Numerical receipts](benchmark.json) · [Individual predictions](predictions.csv) · [Resource profile](resources.json)",
    ]
    (folder / "study.md").write_text("\n".join(report) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
