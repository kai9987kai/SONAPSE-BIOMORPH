# Scientific limits and responsible use

This release estimates input resistance for selected, room-temperature mouse primary motor cortex neurons. Every training label is an experimentally derived cellular feature. A predicted value is a statistical inference. Checkpoint weights, the empirical prediction interval and the passive membrane trace each describe a different quantity.

## Scope of inference

- Four files from one study share the authors’ cell ID. Restricting the cohort to usable RNA, morphometry and physiology excludes neurons with missing reconstructions and can select for recording quality, type and morphology. The chosen ten-gene panel is fixed and only represents part of the transcriptome.
- Donor separation limits within-mouse leakage. All splits still come from one acquisition study. Room temperature, processing pipeline, subject composition and experimental protocol may affect transfer. The three split seeds reuse animals across runs.
- Intervals use held-out calibration-cell errors at a nominal 90% level. Clustering and unequal numbers of cells per mouse matter. Coverage is reported on held-out cells and has no guarantee for a particular neuron, donor or external cohort. Linear predictions and intervals can extend below zero. Retaining those errors makes model failure visible.
- A source-derived RNA-type label is available for reference only. It would leak information into comparisons involving RNA if treated as an independent modality.
- The imposed noise test measures sensitivity to an artificial feature disturbance. Population-average reliability weights do not detect an unreliable reading in a particular cell.
- A reconstructed arbor represents the traced portion of a neuron. A passive one-compartment response with an assumed time constant cannot reproduce active channels, spikes or an organism’s behaviour. One recorded sweep illustrates waveform mismatch and cannot validate firing prediction across the cohort.

## Operational boundary

The offline studio reads local, precomputed predictions. Its specimen Q&A uses measured fields and traceable computations. A bounded Python regression adapter accepts feature records. Expression is normalized to the published panel’s units. Arbitrary native BMRP payload kinds are vocabulary for extensions; only the registered feature translations execute.

The release includes no sequence generation, organism design, wet-lab control, clinical diagnosis, arbitrary tool execution or autonomous experiment scheduling. Scientific operations are local array evaluation, passive simulation, deterministic report export and static reads. The HTTP server binds loopback and allowlists release files. External download requires invoking the designated preprocessing command; its source sizes and hashes are pinned. Source caches and benchmark outputs can be redirected to a dedicated directory. There is no general-purpose simulator host requiring a process sandbox.

## Additional data resources reviewed

The four source tables have checked byte sizes, checksums and format descriptions in the [manifest](../datasets/manifests/scala_patchseq.json). The rows below document why other resources were excluded from C1. Their collection sizes and rights vary by accession. An accession-specific license and byte count remain prerequisites for any later download.

| Resource | Relevance and decision |
| --- | --- |
| Allen Cell Types Database, Allen Patch-seq and Brain Atlas | A separate mouse visual-cortex cohort offers a possible external replication. Its sampling and acquisition differ from M1. [Allen multimodal cell data](https://brain-map.org/our-research/cell-types-taxonomies/multimodal-characterization-of-individual-neurons) |
| MICrONS Explorer | EM anatomy and functional imaging concern different specimens and measurement protocols. [MICrONS](https://www.microns-explorer.org/) |
| CELLxGENE and the Human Protein Atlas | Expression and protein reference resources would need explicit compatible specimen IDs for joint inference. [CELLxGENE](https://cellxgene.cziscience.com/) · [Human Protein Atlas data terms](https://www.proteinatlas.org/about/licence) |
| RCSB PDB, UniProt and Reactome | Protein coordinates, annotations and pathways do not supply the held-out clamp endpoint. [RCSB policies](https://www.rcsb.org/pages/policies) · [UniProt license](https://www.uniprot.org/help/license) · [Reactome license](https://reactome.org/license) |
| Virtual Fly Brain and FlyWire | Fly anatomy and connectomes belong to the deferred embodied milestone. [Virtual Fly Brain](https://www.virtualflybrain.org/) · [FlyWire](https://flywire.ai/) |
| NeuroMorpho.Org | Same-cell Tolias SWCs can be resolved by trace identity. Only selected exemplars are included. [NeuroMorpho.Org](https://neuromorpho.org/) |
| Open Source Brain and ModelDB | Model archives offer possible dynamical comparators. Fitting an active conductance model would require a separate waveform protocol. [Open Source Brain](https://opensourcebrain.org/) · [ModelDB](https://modeldb.science/) |
| Image Data Resource | Microscopy collections require their own cell IDs and segmentation ground truth. [IDR](https://idr.openmicroscopy.org/) |
| BioModels, OpenNeuro, additional developmental and spatial atlases | No eligible matching accession was established. Portal checks for BioModels, OpenNeuro and the spatial atlas were inconclusive. These sources were not ingested. |

## Software integrations

The C1 adapter uses NumPy, structured feature tables and browser Canvas. SWC and sweep exemplars have explicit preprocessing and replay records. The toolkit registry has no generic external command dispatch. NEURON, Brian2, NEST, differentiable simulators, SBML/BioModels engines, PyTorch, NetworkX, AnnData/Scanpy, Biopython, molecular viewers, PyVista, Blender and environment simulators remain unintegrated. None is necessary to reproduce this scalar endpoint. The [capability matrix](../biomorph/capabilities.json) names each unsupported modality and translation.
