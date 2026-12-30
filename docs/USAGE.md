# Reel Subtitle QC

**Stop a missing or wrong-revision subtitle track from slipping into a multilingual series delivery.**

Reel Subtitle QC is a local-first checker for batch SRT handoffs. The deterministic core has zero third-party dependencies; v0.4 adds an opt-in local model layer. It does not transcribe, translate, render, or send scripts anywhere. Think of it as a buyer-side checklist and review queue for localization deliveries, not a replacement for a subtitle editor or human language reviewer.

[中文说明](../README.zh-CN.md) · [Synthetic HTML demo](../examples/report.html) · [Sample JSON](../examples/report.json) · [Sample CSV](../examples/findings.csv)

## Try in 30 seconds

Python 3.10+ (3.12 tested locally). No API key or third-party runtime dependency for structural rules and redelivery; optional semantic review needs local ONNX Runtime, NumPy, and tokenizers.

```sh
python -m pip install .
reelqc demo --out demo-output
```

Open `demo-output/report/report.html`. The invented four-episode, three-language package contains **11 of 12 expected tracks**, a previous revision, an overlapping cue, a cue past a declared episode end, suspected coverage gaps and an inconsistent configured character name. The report contains timestamps and rule IDs, not dialogue. The demo is synthetic, not evidence from a real studio.

## Local browser workbench

![Synthetic local workbench](../examples/workbench-v05.png)

```sh
reelqc web --port 8765
```

Open http://127.0.0.1:8765/?lang=en (use the printed loopback address). Switch EN / 中文 from any workspace; explicit language choice persists across workspace navigation. On macOS, the source repository also includes a double-click `Start-ReelQC.command` launcher if Python 3.10+ is installed. Click the synthetic demo button, or choose a subtitle delivery folder and contract/receipt JSON. Results are shown locally and exportable as HTML, JSON and CSV. The loopback service binds only to 127.0.0.1, checks origin and a per-launch request token, and processes uploads in a temporary directory; it sends no external requests. Web input is capped at 20 MB; use the CLI for larger authorized deliveries. Stop the server with Ctrl-C.

## Audit a handoff

```text
delivery/
  EP001/zh.srt
  EP001/en.srt
  EP001/ja.srt
  EP002/zh.srt
  ...
```

A contract explicitly names expected episode IDs, language codes and house limits. Generate an editable starter with:

```sh
reelqc init --series sample-series --episodes 60 --source zh --languages zh,en,ja,ko --revision v2 --out contract.json
```

Edit the generated house rules and expected episodes before auditing. For example:

```json
{
  "schema": "reelqc-contract-1",
  "series_id": "sample-series",
  "episodes": ["EP001", "EP002"],
  "source_language": "zh",
  "expected_revision": "v2",
  "languages": {
    "zh": {"max_cps": 12, "max_lines": 2, "max_line_chars": 18},
    "en": {"max_cps": 20, "max_lines": 2, "max_line_chars": 42}
  },
  "episode_duration_ms": {"EP001": 90000, "EP002": 85000},
  "min_source_coverage": 0.65,
  "glossary": [
    {"id": "character-lin", "source": "林遥", "targets": {"en": ["Lin Yao"]}}
  ]
}
```

The thresholds are configurable illustrative house rules, not assertions of Netflix or other platform compliance. Use the rules required for your own delivery. Character counts approximate visible Unicode code points, omitting spaces, combining marks and supported formatting tags; they are not exact grapheme counts.

When a version is required, supply a receipt with one declared revision and SHA-256 of each delivered track. Example receipt:

```json
{
  "schema": "reelqc-receipt-1",
  "series_id": "sample-series",
  "tracks": [
    {
      "episode": "EP001",
      "language": "en",
      "revision": "v2",
      "sha256": "REPLACE_WITH_64_HEX_DIGITS"
    }
  ]
}
```

The **supplier** can generate a draft with `reelqc receipt --root delivery --contract contract.json --revision v2 --out receipt.json`. This must not be represented as buyer-side independent provenance verification. Generate each hash from the exact delivered bytes (e.g. `shasum -a 256 delivery/EP001/en.srt` on macOS). A receipt only compares supplied metadata and bytes, not proof of origin, authenticity or correct video version. Omit `expected_revision` and `--receipt` for structural-only checks.

```sh
reelqc audit --root delivery --contract contract.json --receipt receipt.json --out qc-output
```

Outputs: `report.html` (filterable), `report.json`, `findings.csv`. Output must be a new directory; inputs are never rewritten.

## Checks and release policy

| Check | Result |
|---|---|
| Required episode/language track missing; unreadable or malformed SRT | Blocker |
| SHA-256 mismatch, declared revision mismatch or missing required receipt entry | Blocker |
| Invalid duration, overlapping / out-of-order cue, declared episode end exceeded | Blocker |
| Empty visible cue | Blocker |
| Reading speed, line length/count, numbering, unexpected track | Review |
| Source-time coverage, configured glossary term in overlapping target cues | Review |

- **HOLD** = blocker(s); exit 1.
- **REVIEW** = warning(s), no blockers; exit 1.
- **CHECKED** = no issue detected by enabled checks; exit 0, **not** human language or video approval.
- Invalid inputs / output path already exists = exit 2.
- SRT UTF-8 (including BOM), CRLF or LF, standard numeric cue indices and timestamps; no ASS/VTT styling parser yet.
- The alignment heuristic uses union-of-target time intervals, not cue number equality; splitting and merging cues can be legitimate. Glossary checks are literal, contextual candidates, not translation truth or evidence of missing meaning.
- Receipt versions are operator supplied. Source and target structural checks are not media sync checks. No audio/video, account, credentials or network needed.
- Files are limited to 4 MB and 20,000 cues; contracts to 3,000 tracks. Symlinked tracks are rejected. Use authorized directories, review output identifiers and hashes before sharing.
- Reports intentionally omit actual subtitle text and glossary values. A source glossary term ID and timestamp are enough for reviewers to find it locally.

## Redelivery comparison (v0.2 CLI)

[Sample redelivery receipt](../examples/redelivery_receipt.html) · [Structured comparison](../examples/redelivery_comparison.json)

```sh
reelqc redelivery-demo --out redelivery-demo
```

A synthetic 2-episode × 2-language order begins with three tracks, a timing overlap, and a missing language. A declared patch corrects the overlap and supplies the missing file; the other two tracks stay untouched. Re-auditing the effective delivery finds four technically checked slots. A patch containing only the correction leaves the missing slot blocked; a full-package delivery with omitted tracks is incomplete.

```sh
reelqc snapshot --root base --contract contract.json --batch A --out A.json
reelqc snapshot --root incoming --contract contract.json --batch B --mode patch --parent A.json --out B.json
reelqc compare --base-root base --base-manifest A.json --incoming-root incoming --incoming-manifest B.json --contract contract.json --out comparison
```

Use `--mode full` only when the incoming package is intended to replace the entire baseline. Supply the named parent manifest; contract/ruleset and parent digest must match. Snapshot manifests are operator-created hashes of actual files, not authenticated provider records. The comparison path requires a contract without a global `expected_revision` because a valid patch retains older files. It never edits base or incoming files; it re-runs checks on the effective dataset, including untouched translations whose source changed. Findings that are no longer detected are not proof of linguistic correction. The effective manifest records slot hashes and batch identity; retain/reconstruct its corresponding actual files locally before using it as a subsequent baseline. The report does not bundle real subtitle bytes. Inputs are bounded to 128 MB per package. The browser now offers a separate buyer-intake and redelivery workbench (see below). The original single-package audit remains available.

Mature workspaces already support parts of this process: [Plint](https://docs.plint.com/books/plint-core-end-user-documentation/page/proofing-and-qc-work) has version comparison and reopened review jobs, and [Netflix Asset QC](https://partnerhelp.netflixstudios.com/hc/en-us/articles/28045031279251-Asset-QC-Export-QC-Report) reports issue history by delivery version. Our hypothesis is a smaller local, vendor-neutral buyer-side handoff tool, not a claim that version tracking is new.

## Why not another translator?

[Subtitle Edit](https://github.com/SubtitleEdit/subtitleedit) and [Subtitle Studio](https://github.com/JohnXu22786/subtitle-studio) are capable subtitle authoring and translation workflows. Reel QC focuses on acceptance across a **series × languages × delivery revision** and provides a small independent review report. It can sit downstream of any translator; it does not require their services and does not copy their code.

## Development

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

The synthetic scale regression covers 60 episodes × 4 languages (240 tracks, 19,200 cues). It is a structural compatibility/load fixture, not a translation corpus.

[Synthetic supplier handoff drill](../examples/HANDOFF.md): explicit filename mapping preview and one partial correction, leaving a missing delivery blocked. A local experiment, not a production importer.

## Buyer intake & redelivery (v0.3 browser)

Run `reelqc web` and open **http://127.0.0.1:8765/intake** (or use the link on the single-package workbench). Load the fictional two-supplier example, inspect the conflicts, apply the example buyer decisions, and compare the partial correction. One repaired track does not remove the outstanding missing-track blocker.

For local files:
1. Choose the unchanged contract JSON, two distinct batch IDs, and a declared cut ID. Use a contract without a global expected revision.
2. Choose the baseline and incoming SRT folders. Generate blank mappings or import UTF-8 CSVs. The file path is relative to the chosen folder (including subfolders), and must be exact. Map explicit episode and locale, track `subtitles`, declared cut, and action `include`/`exclude`; exclusions need a reason.
3. Preview both mappings. Conflicts, ambiguous locales, unknown cuts and unmapped inputs prevent comparison. Edit the mapping and preview again.
4. Explicitly confirm the current preview and choose patch (retain omitted baseline tracks) or full (omissions are missing). Download the HTML receipt or structured JSON including the reviewed mapping, manifests and current/previous checks.

All user-selected files are handled on loopback only. The two packages together are limited to 20 MB raw input, 4 MB per subtitle and 3,000 tracks per package. Original files are untouched; canonical staging is temporary and has no user-supplied filenames. The browser is stateless; changing data or metadata invalidates the confirmed preview. A declared cut is not verified against video. Only one subtitle track per episode/locale; no semantic approval.

## Optional local semantic review (v0.4; redesigned workspace in v0.5)

Rule checks remain independent. After structural validation, the optional second layer aligns overlapping source/target timestamps using temporal connected components (one-to-many and many-to-one). Text windows are embedded with [paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), attention-mask mean pooling, and normalized 384-dimensional cosine similarity. The pinned Apache-2.0 CPU INT8 ONNX artifact and tokenizer are verified before use. No hosted inference or API key.

Install only if you want the model layer (tested on Apple Silicon; other architectures are not verified):
```sh
python3 -m pip install '.[semantic]'
python3 scripts/install-minilm.py  # explicit public model download, ~127 MB
reelqc semantic-demo --out semantic-demo
reelqc semantic-audit --root delivery/ --contract contract.json --out semantic-output --threshold 0.48 --limit 500
reelqc web --model-dir .models/minilm
```

The browser at `/semantic` accepts standard SRT directories, contract, optional receipt, a configurable experimental threshold and scan limit. The `/intake` workbench can optionally review the effective redelivery using the same model; the structural HOLD is never overridden. If the model is absent or invalid, there is no fake score or online fallback. The ordinary structural workflow is unchanged.

The output records cue ranges, target cue IDs, time coverage, cosine value, and explicit candidate reasons. Missing or unmatched target/source, changed numerals and exact substantial source copies are deterministic cues; low cosine is model-based. Structurally invalid/missing pairs, very short text, overly broad alignments and overlong model input are explicitly unscored or skipped. All reports show coverage and scan limits. `NO_SIGNAL` means no candidate under the current checks, not a translation-quality approval or a probability.

[Real model synthetic example](../examples/semantic_reference.html) · [Structured results](../examples/semantic_reference.json) · [Algorithm/provenance and limitations](../examples/SEMANTIC.md). The demonstration uses 12 synthetic English→Chinese/Portuguese windows, 11 scored and 3 review candidates. This is a smoke test, not an accuracy measurement. Calibrate thresholds on human-reviewed language/genre data before relying on them.

Release roadmap: batch review acknowledgement, saved multi-batch projects, WebVTT support, and real authorized corpus calibration. Please use only invented or authorized subtitle content when reporting bugs.

## v0.5 workspace design

The shared graphite workspace brings all three local tools into a single navigation: single batch, redelivery, and AI semantic review. The semantic view puts inputs, combined screening, model coverage, review filters, and report export into one screen; the responsive table scrolls independently on narrow displays. No algorithm or model weights changed from v0.4.

## v0.6 / Story selection radar

Open `/radar` from the shared local workbench. Explore the clearly labeled fictional two-date snapshots and fictional survey examples, or import your authorized data. Inspect tag frequency, co-occurrence, source links and a side-by-side sample comparison. Import a UTF-8 CSV using the exact template, or load the explicitly fictional two-date demo to test comparable-scope changes. One sample/date is not a trend.

Paste a plain script or choose a local SRT. The workbench extracts keyword evidence (opening conflict, reveal, suspense, relationship), distinguishes timed from untimed units, and optionally screens theme similarity using the installed MiniLM. It displays the corresponding count in the selected market snapshot, never a hit-rate probability.

```sh
reelqc radar-market --out fictional-radar.json
reelqc radar-market --csv examples/radar_synthetic_history.csv --out synthetic-trend.json
reelqc radar-script --file script.srt --kind srt --use-model --out script-signals.json
```

[Sampling and methods](../examples/RADAR.md) · [Synthetic two-date CSV](../examples/radar_synthetic_history.csv) · [Future outcome template](../examples/radar_outcomes_template.csv). The model and original QC workflows remain local and unchanged. No live scraping API, causal prediction or automatic ranking by ROI.

