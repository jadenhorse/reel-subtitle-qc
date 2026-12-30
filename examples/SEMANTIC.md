# Semantic review v0.4

Model: [sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2), revision [86741b4e3f5cb7765a600d3a3d55a0f6a6cb443d](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/tree/86741b4e3f5cb7765a600d3a3d55a0f6a6cb443d), Apache-2.0. [Official INT8 ONNX artifact](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/blob/86741b4e3f5cb7765a600d3a3d55a0f6a6cb443d/onnx/model_qint8_arm64.onnx). The model is not bundled in the ReelQC source distribution.

- ONNX SHA-256: `783fea82d71a58179b830a4dbd2d58447e640609e98eedf9ffa12622d375a672`
- tokenizer SHA-256: `2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8`
- Local inference: ONNX Runtime CPU provider, attention-mask mean pooling, L2 normalization, 384-dimensional vectors, cosine similarity. No remote inference, no pickle or remote code loading.
- Rule sequence: validate SRT, exclude invalid or absent track pairs, join timestamp-overlap components (including one-to-many/many-to-one), compute temporal coverage and review candidates, score only bounded meaningful windows. Numerical changes, substantial exact source copies, and unpaired source/target are rules rather than model detections.
- Review threshold is a configurable hypothesis, not a trained classifier or calibrated confidence. The model may miss negation, names, numbers, subtle tone or culturally adapted paraphrases; timestamps may be wrong. Local inference is not evaluation of audio or picture sync.
- Per report, scan limit defaults to 500 windows (maximum 3,000); skipped and unscored windows are disclosed. The model is not used to override the structural result. Use real bilingual reviewer labels to tune thresholds across language and content types.

## Reproduce the sample

```sh
python3 scripts/install-minilm.py --verify-only
PYTHONPATH=src python3 -m reelqc semantic-demo --out semantic-demo
```

The original synthetic fixture has 6 English cues and Chinese/Portuguese targets (12 review windows). The Mac ARM64 model run at the default 0.48 cosine threshold scored 11 windows; three candidates were surfaced: intentionally unrelated translation (zh, score ~0.0505), missing target window (no score), and numeric change (score ~0.7804, rule candidate). A correct one-to-two split produced a ~0.8873 score. These are example scores, not production precision/recall or a guarantee of correct translation. Scores can vary slightly with runtime/architecture.

Offline unit tests use an explicitly named stub for edge-case checks. The actual-model test is opt-in via `REELQC_TEST_MODEL=.models/minilm PYTHONPATH=src python3 -m unittest discover -s tests`. The Browser workflow was also exercised with the real local model and original synthetic inputs on the Mac.
