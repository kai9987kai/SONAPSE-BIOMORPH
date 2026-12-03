# Architecture decisions for the neuronal demonstrator

The release estimates a hidden patch-clamp feature, input resistance in MΩ, from RNA marker expression and reconstructed morphology of the same mouse neuron. This target gives the system a cross-modal task with a measured answer. All source-task effects cited below precede this implementation. The biological benchmark has its own receipts. [Selection registry](../../biomorph/evidence/registry.json) · [Audited projects](../../biomorph/evidence/projects.json) · [Frozen protocol](../../configs/milestone_c.json)

## Decisions and controls

| Decision | Rationale and evidence | Test or consequence |
| --- | --- | --- |
| Pair observations by the authors’ cell identifier and partition by mouse. | Cells from the same animal share biological and experimental conditions. Feature-table identity gives a defensible link among all three modalities. | Train, validation, interval calibration and test use disjoint mice within each split. Multiple split seeds reuse the cohort. |
| Use separate typed blocks and a registry of allowed translations. | RNA abundance, reconstructed dimensions and electrode-derived measurements have distinct units and missingness semantics. | Dispatch reads available input blocks. The full electrophysiology block and cell-type annotation are withheld from prediction. |
| Ship equal fusion of two ridge specialists as the conventional default. Include a joint ridge, a small nonlinear network, unimodal cases and the training mean. | Linear and nonlinear baselines answer whether any multimodal gain needs a custom coordinator. Historical marker-based routing regressed on unseen domains when its markers were removed. | Controls share subjects, features and split definitions. With no observations, the expected output is a training prior. |
| Evaluate a reliability-weighted coordinator as an explicit option. | TETHER retained more accuracy than its IIT control under injected digit-specialist damage across several panels. Its common-mode failure and weak clean effect restrict the inference. Native TETHER reads digit-class posteriors. | Estimate per-specialist inverse squared error on validation mice. Normalize weights over observed blocks, using the same fitted specialists as equal fusion. The weights describe population-level reliability and cannot identify a faulty measurement in a particular cell. |
| Use a separate residual calibration set. | Unreliable experts can agree confidently, as in the common-mode TETHER-II pilot. A precision estimate derived from that agreement would hide uncertainty. | Report empirical interval coverage and width by model and masking scenario. Donor clustering, cohort selection and distribution shift constrain coverage. |
| Defer multimodal grafts, cross-attention and graph propagation. | ARCHIMEDES’s one-checkpoint graft ablation reduced text loss by 0.00257. Its row-level interval excludes zero on the full panel but crosses zero in one domain. That experiment does not establish biological alignment. No measured specimen-to-specimen neural connectivity is supplied for this endpoint. | Joint and unimodal predictors provide a reference for future learned adapters. Any future graph ablation must account for node provenance and compare against a matched shuffled graph. |
| Defer learned dynamics, iterative memory and planning. | RECURSION improved some smooth trajectories and performed poorly on spiking trajectories. ONEIRIS’s short-horizon gain did not establish better long-horizon prediction or planning. SCX demonstrated state serialization fidelity. | Static records support direct prediction. A passive membrane step is an illustrative deterministic computation with explicit parameters. A measured spike train and a fitted dynamic model would be needed for waveform validation. |
| Defer continual learning and embodiment. | Replay benefited continual digit tasks, with a separate one-seed constrained-storage pilot. Graft-brain and fly-inspired controllers have mixed or negative held-out comparisons. The neuronal table has neither sequential tasks nor an environment. | Keep H3 and H4 open. Connectome controllers, training campaigns and checkpoint resumption studies belong to subsequent approved work. |
| Use small local CPU models and an offline export. | Relevant archived checkpoints address different targets. The specialist regression and bounded neural baseline fit within the release’s stated CPU budget. | Inputs, checkpoint coefficients, masks, scalar outputs and benchmark scripts are inspectable. No model-weight download is required for the demonstration. |

The selection history includes both central revisions, native implementation paths and effect units. The central Campaign IV report supersedes Campaign II’s earlier ranking of replay and importance-based protection. Campaign V distinguishes pilot observations from queued replications. The two proposed names SONAPSE-NEXUS and CausalScope returned HTTP 404 at their exact public repository URLs. TETHER-II has a verified study implementation inside the central bank. [Campaign IV](https://github.com/kai9987kai/SUPERMIX-central/blob/a305d3a0e476f590b33a84de5a442cafb09abfdd/research/campaign_iv/reports/BEST_SUPPORTED_MECHANISMS.md) · [Campaign V](https://github.com/kai9987kai/SUPERMIX-central/blob/a305d3a0e476f590b33a84de5a442cafb09abfdd/research/campaign_v/reports/CAMPAIGN_V_SCIENTIFIC_RESULTS.md)

## Information flow

```mermaid
flowchart LR
    R[Same-cell RNA features] --> S[RNA ridge]
    M[Same-cell morphology] --> T[Morphology ridge]
    S --> C[Equal or validation-weighted mean]
    T --> C
    R --> J[Joint ridge or small neural baseline]
    M --> J
    C --> P[Resistance estimate and empirical interval]
    J --> P
    H[Calibration mice] --> Q[Residual quantile]
    Q --> P
    P --> V[Held-out comparison and specimen inspector]
    E[Recorded patch-clamp resistance] --> V
```

## Hypotheses at the scope boundary

| Hypothesis | What this release can establish |
| --- | --- |
| H1 · Reliability during damage or missingness | Paired errors of weighted and equal fusion on this biological cohort, including a frozen artificial noise stress. Real mutant or naturally damaged cells have not been enrolled as an independent condition. |
| H2 · Learned grafts | Historical rationale and an explicit deferred experiment. Current source results concern a language checkpoint. |
| H3 · Persistent coordination | Remains open. Repeatedly loading a checkpoint tests engineering consistency. |
| H4 · Constrained replay | Remains open. Static train/test data do not measure forgetting. |
| H5 · Cross-modal prediction | Contributions of expression and morphology to a withheld electrophysiology measurement can be compared under the same split. |
| H6 · Parameter estimation | Input resistance is a measured parameter in a passive membrane model. The benchmark tests one scalar estimation endpoint. It cannot validate a complete conductance model or an electrical waveform. |
| H7 · Lightweight implementation | Record local runtime, model footprint, predictive error and consumer-machine requirements for the bounded task. External cohorts and hardware are needed to assess wider applicability. |

Independent replay uses the bundled data and protocol. The large central research banks, historical queues and private archive access are outside the runtime dependency chain. [Dataset manifest](../../datasets/manifests/scala_patchseq.json) · [Measured benchmark](../../reports/benchmark.json) · [Resource receipt](../../reports/resources.json)
