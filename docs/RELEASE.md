# Release checklist — v0.7.0

This is a local release candidate, not a published release or a promise of adoption. Local verification: macOS Python 3.12 / 147 tests with pinned model; 30-case challenge; isolated wheel and zipapp smoke; confirmed browser demo. Windows/Linux CI is configured, not yet run.

## Verify

- [x] Review the exact tracked/source archive allowlist. No `.models`, `.git`, caches, credentials, private data, absolute personal paths, work files, or unrelated artifacts. Screenshots/reports contain only only original synthetic examples; no third-party snapshots, compiled survey values, or platform screenshots.
- [x] Check MIT license for authored code and model's separate Apache-2.0 license/verified provenance. Do not redistribute model weights in the portable build.
- [x] Run offline unit tests and local model tests separately; record pass/skip counts. Run the original challenge and compare per-case misses.
- [x] Build zipapp twice and compare SHA-256; run the zipapp using isolated Python outside the checkout. Open the local workbench and test the sample.
- [x] Build wheel and install in isolated virtual environment. Run core CLI.
- [ ] Once publication is approved, create the repository in the owner's account, add a release tag from the verified source, attach `ReelQC.pyz` and SHA-256, and let CI run before calling cross-platform support verified.

## Discoverability

Suggested description: "Offline multilingual subtitle delivery QA, redelivery diff & local AI review."

Suggested topics: `subtitles`, `subtitle-qc`, `localization`, `srt`, `short-drama`, `offline-first`, `onnx`, `python`.

Begin with real localization QA users, not broad AI hype. The first goal is to have users reproduce the synthetic demo and tell us which handoff problem is missing. Publish a concise usage walkthrough only where community rules permit. No bought stars, bots, unsolicited promotional spam or invented customer evidence.

Milestones: verified public release → 10 genuine stars and 3 actionable workflow requests → 25 stars and 2 independent contributors → 100 genuine stars. Targets are aspirational, not guaranteed. Prioritize real issue resolution and clear onboarding over adding unrelated modules.
