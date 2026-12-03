# Predicting a hidden neuronal input resistance from same-cell RNA and morphology

## Question and empirical basis

Does validation-weighted specialist fusion improve input-resistance prediction under missing or noisy measurements? This engineering study uses published, paired Patch-seq measurements and a bounded, CPU-only benchmark. The historical TETHER digit experiments motivated the prespecified comparison.

Scala et al. measured RNA, morphology and physiology in individual mouse motor-cortex neurons. Prior studies already demonstrated cross-modal neuronal prediction, including coupled autoencoders. The contribution here is a small replayable comparison and an inspectable specimen-level release. [Scala et al.](https://doi.org/10.1038/s41586-020-2907-3) · [Gala et al.](https://doi.org/10.1038/s43588-021-00030-1) · [Central evidence](../biomorph/evidence/registry.json)

## Methods

Four checked source tables yielded 644 eligible cells. A deterministic ID hash selected 512 cells from 211 mice. The inputs were ten log-normalized RNA markers and six summaries from traced neuronal morphology. The recorded target was input resistance in MΩ. Models had no access to any electrophysiological measurement, RNA-type annotation or donor ID as a feature.

For each seed, split unique mice into independent fitting, weighting-validation, interval-calibration and test partitions. Each ridge specialist uses its training mean to impute missing entries, appends a missingness indicator and applies an L2 penalty of 8. The matched weighted arm uses inverse validation mean squared error. A joint ridge and a 12-hidden-unit tanh MLP trained for 180 full-batch steps provide conventional alternatives. A completely hidden input falls back to the training mean. Both complete and single-block models are fitted with the same training set. [Frozen protocol](../configs/milestone_c.json)

Calibration uses the higher 90th-percentile absolute residual separately by model and input condition. Artificial expression noise has two training standard deviations per feature, with independent validation-of-coverage and test draws. The primary effect is the cell-weighted difference in absolute error for weighted minus equal fusion on the first clean split. All confidence intervals use 2,000 whole-test-mouse bootstrap resamples. These intervals condition on the fitted models. Secondary contrasts are descriptive and have no multiplicity adjustment.

## Held-out results

Mean absolute error in MΩ. Each split holds out 42 mice. Split seeds reuse the same cohort.

| Split | Test cells | Training mean | Expression ridge | Morphology ridge | Joint ridge | Small MLP, both | Equal fusion | Weighted fusion |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 19 | 108 | 77.51 | 56.54 | 75.76 | 54.92 | 61.22 | 59.06 | 58.24 |
| 43 | 109 | 103.36 | 66.71 | 90.65 | 64.88 | 74.69 | 74.79 | 70.91 |
| 73 | 98 | 74.15 | 59.17 | 74.34 | 58.12 | 74.43 | 59.55 | 57.54 |

### Matched coordination ablation

Signed differences in MAE are in MΩ. Negative favors weighting. The brackets give 95% donor-bootstrap intervals.

| Split | Both inputs | Noisy expression + morphology | Expression alone | Morphology alone | Neither input |
| --- | ---: | ---: | ---: | ---: | ---: |
| 19 | -0.83 [-1.55, -0.16] | +1.99 [+0.99, +2.99] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| 43 | -3.87 [-6.60, -1.18] | +5.22 [+1.53, +8.75] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |
| 73 | -2.01 [-5.81, +1.61] | +17.17 [+11.27, +22.21] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |

With a single available expert, normalization assigns it unit weight. With both hidden, all models return the training prior. Clean validation weights favor expression and therefore amplify its contribution even when the expression readings are subsequently disturbed.

### Contribution of morphology

The following secondary paired contrast adds morphology to an expression-only ridge while keeping the target and donors fixed. This isolates the contribution of the measured features without changing to a specialist coordinator.

| Split | Joint minus expression-only MAE, MΩ | 95% interval |
| --- | ---: | --- |
| 19 | -1.62 | [-6.38, +3.02] |
| 43 | -1.83 | [-8.24, +3.34] |
| 73 | -1.04 | [-5.19, +3.08] |

### Calibration and uncertainty

First split with both inputs. Measured interval width conveys how uncertain a single-cell estimate remains.

| Model | RMSE, MΩ | Interval coverage | Mean interval width, MΩ |
| --- | ---: | ---: | ---: |
| Equal specialist fusion | 88.06 | 92.6% | 231.28 |
| Reliability-weighted fusion | 87.00 | 92.6% | 225.24 |
| Joint ridge regression | 80.10 | 89.8% | 196.81 |
| Small neural network | 82.99 | 84.3% | 196.28 |
| Training mean | 112.88 | 90.7% | 304.51 |

## One same-cell electrical comparison

For 20180103_sample_2, sweep 10 has a -40 pA subthreshold current step. A passive RC curve uses the measured baseline and stimulus, a fixed 20 ms time constant and resistance inferred from the other modalities. During 600 one-millisecond bins, voltage MAE was 0.54 mV with weighted fusion, 0.55 mV with equal fusion, 3.86 mV with training-mean resistance and 4.43 mV with a flat baseline. This single illustrative trace gives no evidence for spike prediction across mice. [Sweep receipt and conditioning](sweep-comparison.json)

## Interpretation

Expression carried more predictive information than the morphology panel on the primary split. Conventional joint ridge had the lowest error among both-input models on two splits. A small clean benefit for weighted fusion over equal fusion coexisted with consistently greater error under the frozen corruption. The observed effects depend on both the comparator and the measurement condition. The control remains the studio default.

The clean-versus-corrupted reversal addresses H1 only under this stress protocol. H5 and H6 have a single held-out resistance endpoint. H7 has a working local implementation and measured resource use. H2–H4, external-cohort transfer, physiological-temperature performance and population-level waveform accuracy remain open. Extended claims would require new evidence. [Limitations and unsupported capabilities](../docs/scientific-limitations.md)

## Reproduction and computational cost

The bundled run used one numerical thread, 0.70 seconds and 58.7 MiB peak process memory. The checkpoint occupies 39,092 bytes. Timings exclude optional source acquisition and browser rendering. The frozen output has 7,875 sample/model/scenario rows. Run `python -m biomorph verify` to replay them. [Numerical receipts](benchmark.json) · [Individual predictions](predictions.csv) · [Resource profile](resources.json)
