# Milestone C implementation plan

The deliverable is a local CPU release for one cross-modal neuronal prediction task. The motivating evidence and its uncertainty are recorded in `design-basis.json`. Existing central banks, live models and historical receipts are read-only inputs.

1. Audit the central catalogues and receipts. Pin their versions, note independent replications and locate matching implementations.
2. Select a small distributable public dataset from one experiment. Require stable cell IDs, at least three genuinely paired modalities and a meaningful electrophysiology target. Check animal or experiment identifiers and group the evaluation accordingly. Archive the source checksums, units and preprocessing decisions.
3. Freeze the prediction target, masks, split method, seeds and models before inspecting held-out performance. Fit a training mean, separate ridge specialists, joint ridge, a small nonlinear neural baseline, equal late fusion and validation-weighted late fusion. The latter pair shares fitted specialists. Where all evidence is hidden, use a labeled training prior.
4. Evaluate complete, missing and corrupted measurements. Calibrate descriptive prediction intervals on separate groups, then measure coverage and width on held-out groups. Report predictions, signed paired effects with uncertainty, individual seeds and resource measurements. Do not promote experimental weights based on this panel.
5. Ship an offline specimen inspector, reproducible command-line benchmark, install/run instructions, capability matrix, evidence audit, technical briefing and limitations. Replay the release, exercise the interface and test provenance, isolation and masking before handoff.

Budget estimate per benchmark: one CPU thread, under five minutes, under 1 GB peak process memory. Prefer selected tables and small morphology records. Read sizes before fetching larger files. Leave raw sequencing archives, large checkpoints, full NWB collections, cloud provisioning, long training and milestones D–F outside this execution.
