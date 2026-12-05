# SONAPSE-BIOMORPH

Inspect one mouse neuron, hide its electrical measurements and estimate its input resistance from RNA expression, traced morphology or both. The Milestone C release contains 512 paired neurons from 211 mice, five model choices, six rotatable reconstructions and a measured subthreshold voltage sweep.

**[Open the offline research studio](applications/research_studio/index.html)** in a browser. Keep the project directory together. Select neuron `20180103_sample_2` to inspect its reconstruction and recording. Switch off morphology, compare equal fusion with joint ridge, then reveal the measured resistance. The displayed interval comes from separate calibration mice. Export a specimen receipt to save the selection and result.

## Explore predictions

The explorer’s **Prediction diagnostics** menu includes specimen modality ablation, cohort interval coverage, a two-neuron comparison and a signed error map. For a paired comparison, choose a second neuron to see its estimate and individual prediction interval under the same model and input mask. The error map ranks held-out neurons by the selected model’s absolute error and shows signed errors for all five models on a shared color scale. Click a neuron ID to inspect its measurements. Hiding the selected recording conceals both recorded values in the pair view and removes the selected specimen from the error ranking.

**Live model comparison** sweeps one enabled feature while holding the remaining specimen measurements fixed. **Prompt this model** evaluates an individual request against the same fitted coefficients.

## Run and reproduce

The browser demo requires only JavaScript. The Python release works from this source directory with Python 3.10+ and the dependencies in `pyproject.toml`. On Windows, in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e .
.\.venv\Scripts\python -m biomorph verify
.\.venv\Scripts\python -m biomorph serve --port 8764
```

Open [the local studio](http://127.0.0.1:8764/) while the server runs. On Linux or macOS use `.venv/bin/python` in place of the Windows interpreter path. From the project directory, the following commands use the selected environment:

```sh
python -m biomorph predict --cell 20180103_sample_2 --model weighted --inputs expression morphology
python -m biomorph predict --cell 20180103_sample_2 --inputs
python -m biomorph benchmark --output biomorph-run
python -m biomorph export-studio --reports biomorph-run --output biomorph-run/data.js
python -m unittest discover -s tests -v
```

`verify` refits the models in a temporary directory and compares the checkpoint, all three donor partitions, the metrics and 7,875 individual prediction rows with the release. The tolerance for floating-point replay is 1e-7 absolute or relative. Timing is machine-dependent. The [data guide](datasets/README.md) gives optional source rebuild commands, byte counts, hashes and attribution. Only the raw sweep rebuild requires h5py. To rerun browser checks, install Playwright in the selected environment and run `python applications/research_studio/verify_studio.py --browser PATH_TO_CHROMIUM`.

## What the comparison found

For 108 neurons from 42 held-out mice on the primary split, mean absolute error was 77.51 MΩ for the training mean, 59.06 MΩ for equal fusion, 58.24 MΩ for reliability weighting, 54.92 MΩ for joint ridge and 61.22 MΩ for the small neural network. Weighting increased error under expression noise on all three splits. Equal fusion remains the prespecified studio default. The nominal 90% interval for joint ridge covered 89.8% of the recorded targets and had mean width 196.81 MΩ. Results describe one study and one electrical endpoint. [Research report and ablations](reports/study.md)

## Developer and research records

| Question | Artifact |
| --- | --- |
| How do the components fit together? | [Developer presentation](docs/developer-briefing.pptx) · [Architecture and data flow](docs/architecture/evidence-decisions.md) |
| What informed the design? | [Versioned evidence registry](biomorph/evidence/registry.json) · [31-project and study inventory](biomorph/evidence/projects.json) · [Pre-implementation plan](docs/architecture/milestone-c-plan.md) |
| Which modalities and translations execute? | [Capability matrix](biomorph/capabilities.json) · [Modelling and safety limits](docs/scientific-limitations.md) |
| What was frozen and measured? | [Protocol](configs/milestone_c.json) · [Benchmarks](reports/benchmark.json) · [Per-cell predictions](reports/predictions.csv) · [Resource profile](reports/resources.json) |
| Can I inspect the fitted models? | [JSON coefficients, preprocessing and intervals](reports/checkpoint.json) · [Estimation code](biomorph/models.py) |
| How is electrical activity evaluated? | [Single-sweep comparison](reports/sweep-comparison.json) · [Specimen provenance](datasets/manifests/specimen_examples.json) |

The release uses MIT for original software. Paired measurements and display exemplars retain CC BY 4.0 attribution to Scala, Kobak, Bernabucci and colleagues, the BICCN production laboratories, NeuroMorpho.Org and DANDI. Include the credits and modification notices when distributing derived data or the studio. [Software license](LICENSE) · [Data credits](datasets/README.md)
