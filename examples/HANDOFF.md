# Synthetic intake / redelivery experiment

Run on a local machine, with the package installed or from this checkout:

```sh
PYTHONPATH=src python3 examples/handoff_drill.py --out handoff-demo
```

The output directory must not exist. The drill creates only invented inputs for two fictional suppliers, two episodes and two exact locales. The first CSV maps irregular filenames to episode, exact locale, track type and declared picture cut. The preview holds one ambiguous `pt` locale and two files claiming the same slot. A fictional buyer resolves the duplicate and explicitly excludes the unconfirmed locale. Originals remain untouched; selected files are copied to an isolated staging directory.

The second batch is a patch. It fixes a timing overlap in E01/pt-BR but does not deliver E02/pt-BR. The actual v0.2 comparison retains both English tracks and the missing subtitle remains a blocker (HOLD). A confirmed mapping is not a release approval.

- [Initial import preview](handoff_initial_preview.json)
- [Partial redelivery receipt](handoff_partial_receipt.html)

This is a synthetic workflow experiment, not a production filename importer, a vendor integration, an authenticated cut check or a complete localization workflow. Any real pilot should first establish what customers actually receive, who declares the picture cut, and how they handle a partial correction. Compare hands-on preparation time, false blockers and missed deliverables with existing tools; do not upload unreleased material.

The idea is not that local SRT checking is unique: commercial media-QC tools already provide that. The narrower hypothesis is that an independent recipient can preflight messy supplier exports and track corrections without moving the supplier onto a new platform.
