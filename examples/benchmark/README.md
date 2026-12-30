# Original synthetic semantic challenge

This 30-case set consists of 15 situations each with English → Simplified Chinese and English → Brazilian Portuguese pairs. Six acceptable and nine review-needed cases per language; translations and test labels were written by the project for this test. They are not independent reviewer labels or sampled real deliveries. The same situations repeat across languages, so there are only 15 independent scenarios at most. It is a failure-discovery challenge, not a production translation-quality estimate.

## Reproduce

```sh
python -m pip install '.[semantic]'
python scripts/install-minilm.py
python examples/benchmark/run.py --out challenge.json
```

The model identifier and SHA hashes, case SHA, threshold, all per-language/category metrics, review reasons, missed cases and false alarms are stored in [the actual local run](reference.json). A missing target is unscored but still reviewed. A correct translation flagged for review is counted as a false alarm; a wrong translation with no signal is a miss. The challenge uses the shared real temporal review algorithm directly on constructed cues, not an alternative classifier or a production SRT decoder performance test.

| Threshold | Review-needed found / 18 | Misses | Acceptable incorrectly flagged / 12 | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| 0.48 | 12 | 6 | 0 | 100% | 66.7% |
| 0.65 | 14 | 4 | 1 | 93.3% | 77.8% |
| 0.80 | 15 | 3 | 3 | 83.3% | 83.3% |

These are observations on this tiny fixture, not a general accuracy claim. At the default threshold, both negation, both role-swap and both temporal errors were missed. Higher thresholds cost more false alarms and still miss some dangerous cases. Do not tune and report this same dataset as a held-out test. The default 0.48 remains unchanged; a later independent, human-reviewed corpus is needed for calibration.

## Next evaluation

Use authorized varied subtitles, independent reviewers, split by series before threshold selection, evaluate by language, genre and error category, and explicitly retain failed/skipped/unscored windows. Measure reviewer time and missed critical problems as well as review precision and recall.
