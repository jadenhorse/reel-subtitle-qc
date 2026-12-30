# ReelQC

**Know what is missing, what changed, and what still needs review before a multilingual series ships.**

A local-first subtitle delivery gate for localization producers, reviewers and independent short-drama studios. Inspect hundreds of SRT tracks, reconcile redelivery patches, and optionally screen translation mismatches with a pinned local model.

**No API key · no account · Python 3.10+ · MIT code license**

**[Download portable v0.8.0](https://github.com/jadenhorse/reel-subtitle-qc/releases/download/v0.8.0/ReelQC-v0.8.0-Portable.zip)** · [中文](README.zh-CN.md) · [Usage guide](docs/USAGE.md) · [Sample audit report](examples/report.html) · [Redelivery report](examples/redelivery_receipt.html) · [Model challenge](examples/benchmark/README.md)

![English workbench displaying an original synthetic delivery](examples/workbench-v08-en.png)

[Watch the 28-second actual workbench walkthrough](examples/quick-demo.webp) (original fictional data; actual local model in semantic view).

## 30-second tryout

**[Download v0.8.0 portable ZIP](https://github.com/jadenhorse/reel-subtitle-qc/releases/download/v0.8.0/ReelQC-v0.8.0-Portable.zip)** · [Release and checksums](https://github.com/jadenhorse/reel-subtitle-qc/releases/tag/v0.8.0) · [28-second video](https://github.com/jadenhorse/reel-subtitle-qc/releases/download/v0.8.0/ReelQC-v0.8.0-quick-demo.mp4)

Extract the ZIP and run (Python 3.10+):

```sh
python3 ReelQC.pyz web --port 0
```

Open the printed loopback address, choose **EN / 中文**, and click **Try sample**. On Windows with Python installed, substitute `py -3` for `python3`. The portable archive is reproducible; the basic app needs only the Python standard library. It does **not** include model weights. The CLI is English; the browser supports **EN / 中文** on all four workspaces. The language switch preserves navigation; reports retain stable rule IDs and original user data.

To build from source: `python3 scripts/build-standalone.py --out ReelQC.pyz`. For an installed CLI instead: `python -m pip install .` and then `reelqc --help`.

## Three real workflow problems

| Problem | What ReelQC checks |
|---|---|
| Missing or wrong-version assets | Explicit episode × locale matrix, SRT parsing, timestamps, revision declarations and content hashes |
| Repeated handoffs | Named baseline and patch/full manifests; reviewed mappings; effective batch re-audit without rewriting originals |
| Translation review overload | Optional offline multilingual embedding review, timing alignment, numeric-change and copied-text candidates |

The included fictional delivery is **4 episodes × 3 languages = 12 expected tracks**, with 11 present. It has 4 blockers and 5 warnings. Try a different fixture with `python3 ReelQC.pyz redelivery-demo --out redelivery-demo`. Explicit patches preserve unchanged tracks; full replacements do not. [See the buyer intake walkthrough.](examples/HANDOFF.md)

### Local AI, measurable limits

The optional layer uses pinned multilingual MiniLM INT8 ONNX, timing connected components and cosine similarity; it never overrides structural HOLD. The [30-case original synthetic challenge](examples/benchmark/README.md) shows that similar wording can hide swapped roles, opposite polarity or incorrect timing. It reports misses and false alarms rather than claiming production accuracy. The [setup and model notes](examples/SEMANTIC.md) explain how to install and verify the separately downloaded model. Apple Silicon tested; other model architectures unverified.

### Story selection radar (experimental)


Explore original fictional snapshots and fictional survey examples or import an authorized CSV; compare only matching cohorts across dates. Enter a script to extract opening, suspense and theme markers locally. Opportunity signals are descriptive, **not a hit-rate predictor**. [Data, methods and limitations](examples/RADAR.md).

## Use your own authorized files

Organize SRT files as `delivery/EP001/en.srt`, `delivery/EP001/zh.srt`, etc.

```sh
python3 ReelQC.pyz init --series example --episodes 60 --source en --languages en,zh,pt-BR --out contract.json
python3 ReelQC.pyz audit --root delivery --contract contract.json --out qc-output
```

Adjust the contract for your actual delivery. Reports are HTML, JSON and CSV. Return code 1 means a HOLD or REVIEW; 2 means invalid input. CHECKED means enabled checks found no issues, **not** linguistic or video acceptance. [Detailed workflow, thresholds, version checks and limits](docs/USAGE.md).

## Contribute

**[First-user feedback: what should the supplier resend?](https://github.com/jadenhorse/reel-subtitle-qc/issues/2)** Try the fictional partial-redelivery scenario (3/4 tracks, one missing). Tell us what is unclear or missing in a real workflow; no private files or stars required.

- [Contributor guide](CONTRIBUTING.md) and [security reporting](SECURITY.md).
- Request a rule or share a minimal **synthetic** scenario; do not upload private scripts, identifiers or real receipts.
- Test offline with `python -m pip install .`, followed by `python -m unittest discover -s tests -v`.
- [Changelog](CHANGELOG.md) · [Release checklist](docs/RELEASE.md) · [License](LICENSE).

ReelQC complements tools like Subtitle Edit and established localization platforms; it does not replace an editor, independent provenance verification, professional language review or video sync inspection.
