# Empirical Patch-seq cohort

Each row in `paired_cells.json` describes one neuron measured by Scala, Kobak and colleagues in an ex vivo slice of mouse primary motor cortex. The authors patch-clamped the neuron, obtained its RNA and reconstructed stained processes for a subset of cells. BIOMORPH joins on the authors' cell ID and uses the original mouse ID for evaluation splits. The three inputs are biological observations with different acquisition methods. The transcriptomic type displayed in the studio is the authors' inferred annotation. [Study](https://doi.org/10.1038/s41586-020-2907-3) · [Pinned data release and erratum](https://github.com/berenslab/mini-atlas/tree/3bf98a524b8e48aa8647e1b9ae8f2351d9c712c9) · [GEO GSE163764](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE163764)

## Cohort construction

The main room-temperature files contain metadata and expression columns for 1,329 cells, electrophysiological features for 1,328, and morphometry for 646. The exact-ID join and eligibility rules leave 644 cells. The authors' listed exclusions are honored. The subsequently reported incorrect reconstruction of `20171207_sample_1` is excluded. Sorting by the hash of cell ID and retaining the first 512 produces 211 mice. The derived release contains 512 complete three-block records, including one cell with five missing dendrite measurements. That cell has an observed soma radius. The physiological-temperature cohort is outside the release.

| Block | Data in the release | Interpretation |
| --- | --- | --- |
| Expression | Ten preselected neuronal markers, log(1 + counts per million) | Normalize each cell by the sum of its exonic counts across all 42,466 source gene rows. A measured zero is retained. |
| Morphology | Dendritic length, width, height, branch points, stems and soma radius | Quantities extracted by the authors from reconstructions in cell-local coordinates. Lengths are in µm. Published scalar values are used directly. |
| Electrophysiology | Input resistance, rheobase, resting potential, membrane time constant, AP threshold and width, maximum AP count | Recorded-feature summaries. Input resistance in MΩ is the only learned target in C1. |

The source tables supply no feature-level error bars. JSON null preserves missing values; the reconstruction process can truncate processes and RNA dropout can affect expression. The restriction to reconstructed cells and predefined markers limits generalization to other protocols, tissues and cell populations. Exact fields and units are in [the dataset manifest](manifests/scala_patchseq.json).

## Reproduce from source

Use the Python environment for the project. From the release root, the following commands explicitly opt into source retrieval. The four feature tables total 18,096,416 bytes. The six geometry files plus one NWB recording add 8,638,731 bytes. All downloaded inputs have pinned byte counts and SHA-256 hashes and are checked before use. A valid cache can be replayed offline by omitting `--download`. Choose an empty cache or a cache containing the pinned files.

```powershell
python datasets/preprocess.py --cache .cache/scala --download
python -m pip install h5py
python datasets/build_examples.py --cache .cache/scala --download
python scripts/compare_sweep.py
```

Only the NWB rebuild requires h5py. Both preprocessing commands accept `--output PATH` for reproduction in a separate file. The shipped study, benchmark and browser demo work from the two derived JSON files without contacting the archives. The input count matrix is gzip compressed. Preprocessing reads one gene row at a time and retains library totals and the small marker panel.

| Derived file | Size, bytes | SHA-256 |
| --- | ---: | --- |
| `paired_cells.json` | 363865 | `cad265d13d0202f5fe1b435e54fd6d555c3e9e9bb75762fc23a402f41656bfb6` |
| `specimen_examples.json` | 1033943 | `65399486225c210af382c5c11280eea4c3eafa8aded0e61f330dd56070749664` |

## Anatomy and voltage examples

Six evenly spaced entries in the first evaluation split's sorted test-cell list have same-ID SWC reconstructions from the Tolias archive. Each contains between 1,774 and 8,085 nodes. All coordinates, radii, integer structure labels and parent links are retained. Each file’s metadata matched both the cell ID and study DOI before selection. The archive uses standardized SWCs. Slice truncation, unknown diameter accuracy and absence of atlas registration limit interpretation. [NeuroMorpho.Org](https://neuromorpho.org/) · [Specimen manifest](manifests/specimen_examples.json)

The first such cell, `20180103_sample_2` from `mouse_BXLFB`, also has a 25 kHz matched current-clamp sweep. The asset path identifies the recorded neuron and the NWB subject field confirms the mouse. Sweep 010 uses a −40 pA step between 100 and 700 ms. The bundled 900 ms trace averages each 25 samples into 1 ms and reports each bin’s center time. This particular NWB stores numeric values that the authors read directly as mV and pA despite SI unit tags and conversion factor 1. Source-pinned preprocessing follows their explicit interpretation. [DANDI v0.211014.0809](https://dandiarchive.org/dandiset/000008/0.211014.0809) · [Authors' extraction notebook](https://github.com/berenslab/mini-atlas/blob/3bf98a524b8e48aa8647e1b9ae8f2351d9c712c9/code/preprocess-ephys-files.ipynb)

The example comparison gives every simulation the recorded pre-step baseline, measured stimulus and fixed 20 ms time constant. The test-set resistance predictions see expression and morphometry. The comparison includes a constant-voltage control and the mean resistance from training mice. Errors are in mV against the 1-ms recording bins. Optimality depends on the observation window. For example, during the last 100 ms of stimulation, joint ridge has lower error than weighting. One sweep provides no cohort-level validation of voltage prediction, firing or a complete digital twin. [Sweep comparison](../reports/sweep-comparison.json)

## Data credits and terms

Data are adapted from *Phenotypic variation of transcriptomic cell types in mouse motor cortex* by Scala, Kobak, Bernabucci and colleagues, from the Tolias, Berens and Sandberg laboratories of the BRAIN Initiative Cell Census Network. The BICCN external-use policy assigns CC BY 4.0 to open-access datasets generated by members; this project is listed in its primary motor cortex collection. The authors' repository has no separate data licence for these four study tables. The attribution covers their data. BIOMORPH extracted the features listed above, normalized counts and selected the cohort. [Study](https://doi.org/10.1038/s41586-020-2907-3) · [BICCN study collection](https://biccn.org/science/cell-census-primary-motor-cortex) · [BICCN terms](https://biccn.org/terms-of-use) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

Geometries are adapted from NeuroMorpho.Org (RRID:SCR_002145), Tolias archive, under CC BY 4.0. Cite the Scala study and Tecuatl C, Ljungquist B and Ascoli GA (2024), *Accelerating the continuous community sharing of digital neuromorphology data*. BIOMORPH converted standardized SWCs to JSON and removed comments. [Archive terms](https://neuromorpho.org/useterm.jsp) · [Archive citation](https://doi.org/10.1096/fba.2024-00048)

The sweep is adapted from DANDI:000008, *Phenotypic variation within and across transcriptomic cell types in mouse motor cortex*, under CC BY 4.0. The immutable asset ID, acquisition, unit interpretation and display averaging are recorded in the specimen manifest. Any redistributor of the data or the self-contained studio should retain these credits, licence links and descriptions of changes. [DANDI dataset](https://dandiarchive.org/dandiset/000008/0.211014.0809) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
