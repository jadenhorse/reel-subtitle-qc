"""Optional local semantic review. Scores are screening signals, never approval."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from html import escape
import hashlib
import math
from pathlib import Path
import re
from typing import Protocol

from .core import (Cue, QCError, audit, count_chars, parse_contract, parse_srt,
                   read_bytes, visible, merged_intervals)

MODEL_ID = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
MODEL_REVISION = "86741b4e3f5cb7765a600d3a3d55a0f6a6cb443d"
MODEL_SHA = "783fea82d71a58179b830a4dbd2d58447e640609e98eedf9ffa12622d375a672"
TOKENIZER_SHA = "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8"
RULESET = "reelqc-semantic-1"
DEFAULT_THRESHOLD = 0.48
DEFAULT_LIMIT = 500
MAX_WINDOWS = 3000
NUMBER = re.compile(r"(?<!\d)\d+(?:[.,]\d+)*(?!\d)")
MAX_GROUP_CUES = 8
MAX_GROUP_MS = 18000


class Embedder(Protocol):
    name: str
    def encode(self, texts): ...


def sha_file(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


class LocalMiniLM:
    """Pinned ARM64 ONNX model; only local files, no Hugging Face runtime."""
    name = f"{MODEL_ID}@{MODEL_REVISION[:8]} / int8-arm64"
    def __init__(self, model_dir):
        root = Path(model_dir)
        weight, tokenizer = root / "model.onnx", root / "tokenizer.json"
        if not weight.is_file() or not tokenizer.is_file():
            raise QCError("Local MiniLM model is not installed. Install the pinned model first; no remote inference fallback.")
        if sha_file(tokenizer) != TOKENIZER_SHA:
            raise QCError("Tokenizer SHA-256 mismatch; refusing unverified tokenizer.")
        if sha_file(weight) != MODEL_SHA:
            raise QCError("Model SHA-256 mismatch; refusing to load unverified weights.")
        try:
            import numpy as np
            import onnxruntime as ort
            from tokenizers import Tokenizer
        except ImportError as exc:
            raise QCError("Optional dependencies missing. Install reel-subtitle-qc[semantic].") from exc
        self.np = np
        try:
            self.tokenizer = Tokenizer.from_file(str(tokenizer))
            self.tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
            self.tokenizer.enable_truncation(max_length=128)
            opt = ort.SessionOptions()
            opt.intra_op_num_threads = 4
            opt.inter_op_num_threads = 1
            self.session = ort.InferenceSession(str(weight), sess_options=opt, providers=["CPUExecutionProvider"])
        except Exception as exc:
            raise QCError("Local tokenizer or ONNX model failed to load.") from exc
        self.inputs = {i.name for i in self.session.get_inputs()}
        self.output = "last_hidden_state" if "last_hidden_state" in {o.name for o in self.session.get_outputs()} else self.session.get_outputs()[0].name
        self.model_sha256 = MODEL_SHA
        self.tokenizer_sha256 = TOKENIZER_SHA

    def encode(self, texts):
        np = self.np
        result = []
        for offset in range(0, len(texts), 32):
            enc = self.tokenizer.encode_batch(texts[offset:offset+32])
            fields = {"input_ids": np.array([e.ids for e in enc], dtype=np.int64),
                      "attention_mask": np.array([e.attention_mask for e in enc], dtype=np.int64),
                      "token_type_ids": np.array([e.type_ids for e in enc], dtype=np.int64)}
            try:
                out = self.session.run([self.output], {name: fields[name] for name in self.inputs})[0]
            except Exception as exc:
                raise QCError("Local model inference failed; no semantic score returned.") from exc
            # Sentence Transformers model uses attention-mask mean pooling.
            if out.ndim != 3 or out.shape[-1] != 384:
                raise QCError("Unexpected MiniLM output shape.")
            mask = fields["attention_mask"][..., None].astype(np.float32)
            pooled = (out * mask).sum(axis=1) / np.maximum(mask.sum(axis=1), 1.0)
            norm = np.linalg.norm(pooled, axis=1, keepdims=True)
            if not np.isfinite(pooled).all() or (norm <= 0).any():
                raise QCError("Model returned invalid embedding.")
            result.extend(None if enc[i].overflowing else vector for i,vector in enumerate((pooled / norm).tolist()))
        return result


@dataclass(frozen=True)
class Window:
    source: tuple[Cue, ...]
    target: tuple[Cue, ...]


def align_windows(source, target):
    """Temporal connected components; handles 1:N, N:1 without cue-index matching.

    Valid tracks have non-overlapping ordered cues. A small incidental overlap
    (< 15% of the shorter cue and < 100ms) does not connect neighboring dialogue.
    """
    s = sorted((q for q in source if count_chars(q.text)), key=lambda q: (q.start, q.end))
    t = sorted((q for q in target if count_chars(q.text)), key=lambda q: (q.start, q.end))
    # Union-find over source+target. Every source cue is represented, even with no target.
    parent = list(range(len(s) + len(t)))
    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    def union(a, b):
        ra, rb = root(a), root(b)
        if ra != rb:
            parent[rb] = ra
    j = 0
    for i, q in enumerate(s):
        while j < len(t) and t[j].end <= q.start:
            j += 1
        k = j
        while k < len(t) and t[k].start < q.end:
            u = t[k]
            overlap = min(q.end, u.end) - max(q.start, u.start)
            if overlap >= min(100, 0.15 * min(q.end-q.start, u.end-u.start)) and overlap > 0:
                union(i, len(s) + k)
            k += 1
    components = {}
    for i, q in enumerate(s):
        components.setdefault(root(i), [[], []])[0].append(q)
    for i, q in enumerate(t):
        components.setdefault(root(len(s) + i), [[], []])[1].append(q)
    return [Window(tuple(src), tuple(dst)) for src, dst in
            sorted(components.values(), key=lambda x: (x[0] or x[1])[0].start)]


def coverage(window):
    spans = merged_intervals(window.target)
    total = sum(q.end - q.start for q in window.source)
    covered = sum(max(0, min(q.end,b)-max(q.start,a)) for q in window.source for a,b in spans)
    return covered / total if total else 0.0


def cosine(a, b):
    if len(a) != len(b) or not a:
        raise QCError("Invalid embedding dimensions.")
    dot = sum(x*y for x,y in zip(a,b))
    norms = math.sqrt(sum(x*x for x in a)) * math.sqrt(sum(y*y for y in b))
    if not math.isfinite(dot) or not math.isfinite(norms) or norms <= 0:
        raise QCError("Invalid embedding score.")
    return max(-1.0, min(1.0, dot/norms))


def text_for(cues):
    return " ".join(" ".join(visible(q.text).split()) for q in cues)


def validate_options(threshold, limit):
    if (type(threshold) not in (int,float) or not math.isfinite(threshold) or
            not -1.0 <= threshold <= 1.0):
        raise QCError("Semantic threshold must be in [-1,1].")
    if type(limit) is not int or not 1 <= limit <= MAX_WINDOWS:
        raise QCError(f"Semantic window limit must be 1–{MAX_WINDOWS}.")


def review_tracks(parsed, contract, embedder, threshold=DEFAULT_THRESHOLD, limit=DEFAULT_LIMIT):
    c = parse_contract(contract)
    validate_options(threshold, limit)
    rows, pending, texts = [], [], []
    skipped_pairs = []
    omitted_by_limit = 0
    total_windows = 0
    for ep in c["episodes"]:
        src = parsed.get((ep, c["source_language"]))
        for lang in c["languages"]:
            if lang == c["source_language"]:
                continue
            tgt = parsed.get((ep, lang))
            if src is None or tgt is None:
                skipped_pairs.append({"episode": ep, "language": lang, "reason": "invalid_or_missing_track"})
                continue
            for w in align_windows(src, tgt):
                total_windows += 1
                if len(rows) >= limit:
                    omitted_by_limit += 1
                    continue
                cov = coverage(w)
                stext, ttext = text_for(w.source), text_for(w.target)
                anchor = w.source or w.target
                duration = max(x.end for x in anchor) - anchor[0].start
                issues = []
                row = {"episode": ep, "language": lang, "start_ms": anchor[0].start,
                       "end_ms": max(q.end for q in anchor),
                       "source_cues": [q.number for q in w.source],
                       "target_cues": [q.number for q in w.target],
                       "coverage": round(cov,3), "similarity": None,
                       "reasons": issues, "state": None}
                rows.append(row)
                if not w.source:
                    issues.append("no_aligned_source")
                    row["state"] = "REVIEW"
                    continue
                if not w.target:
                    issues.append("no_aligned_target")
                    row["state"] = "REVIEW"
                    continue
                if cov < c["min_source_coverage"]:
                    issues.append("low_time_coverage")
                # Numeric changes may be localization; flag for review, not an error.
                if Counter(NUMBER.findall(stext)) != Counter(NUMBER.findall(ttext)):
                    issues.append("numeric_change_candidate")
                if count_chars(stext)>=8 and stext.casefold()==ttext.casefold() and c["source_language"].split("-")[0].casefold()!=lang.split("-")[0].casefold():
                    issues.append("source_text_copied_candidate")
                if (len(w.source) + len(w.target) > MAX_GROUP_CUES or duration > MAX_GROUP_MS or
                        len(stext) > 160 or len(ttext) > 160):
                    issues.append("alignment_too_broad")
                    row["state"] = "REVIEW"
                    continue
                # Very short interjections are too ambiguous for reliable semantic screening.
                if count_chars(stext) < 3 or count_chars(ttext) < 3:
                    issues.append("short_text_unscored")
                    row["state"] = "REVIEW"
                    continue
                pending.append(row)
                texts.extend((stext, ttext))
    if pending:
        # The embedding batch is bounded by the explicit total-window limit.
        vectors = embedder.encode(texts)
        if len(vectors) != len(texts):
            raise QCError("Embedding count mismatch.")
        for i,row in enumerate(pending):
            if vectors[2*i] is None or vectors[2*i+1] is None:
                row["reasons"].append("model_token_limit")
                row["state"] = "REVIEW"
                continue
            score = cosine(vectors[2*i],vectors[2*i+1])
            row["similarity"] = round(score,4)
            if score < threshold:
                row["reasons"].append("semantic_mismatch_candidate")
            row["state"] = "REVIEW" if row["reasons"] else "NO_SIGNAL"
    counts = Counter(reason for row in rows for reason in row["reasons"])
    return {"schema": "reelqc-semantic-1", "ruleset": RULESET, "series_id": c["series_id"],
            "source_language": c["source_language"], "model": embedder.name,
            "model_sha256": getattr(embedder, "model_sha256", None),
            "tokenizer_sha256": getattr(embedder, "tokenizer_sha256", None),
            "threshold": threshold, "limit": limit,
            "summary": {"total_windows": total_windows, "examined_windows": len(rows),
                        "model_scored": sum(r["similarity"] is not None for r in rows),
                        "review_windows": sum(r["state"] == "REVIEW" for r in rows),
                        "no_signal_windows": sum(r["state"] == "NO_SIGNAL" for r in rows),
                        "omitted_by_limit": omitted_by_limit, "skipped_track_pairs": len(skipped_pairs),
                        "reason_counts": dict(sorted(counts.items()))},
            "track_pairs_skipped": skipped_pairs,"windows": rows,
            "scope": "Review candidates only. Similarity is not translation accuracy/probability. No signal is not approval. Model and threshold are not calibrated for all languages or genre; time alignment can be wrong. No subtitle text in the report."}


def semantic_audit(root, contract, embedder, threshold=DEFAULT_THRESHOLD, limit=DEFAULT_LIMIT, structural_report=None, receipt=None):
    root = Path(root).resolve()
    c = parse_contract(contract)
    structural = structural_report if structural_report is not None else audit(root, contract, receipt)
    parsed = {}
    for row in structural["tracks"]:
        if row["blockers"] or not row["present"]:
            continue
        ep, lang = row["episode"], row["language"]
        raw = read_bytes(root / ep / (lang+".srt"), root)
        if hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise QCError("Input changed since structural audit.")
        cues, issues = parse_srt(raw,ep,lang)
        if not any(x["severity"]=="blocker" for x in issues):
            parsed[(ep,lang)] = cues
    result = review_tracks(parsed, contract, embedder, threshold, limit)
    result["structural_status"] = structural["status"]
    result["structural_summary"] = structural["summary"]
    summary = result["summary"]
    result["screening_state"] = ("HOLD" if structural["status"]=="HOLD" else
        "REVIEW" if structural["status"]=="REVIEW" or summary["review_windows"]
        or summary["omitted_by_limit"] or summary["skipped_track_pairs"] else "NO_SIGNAL")
    # Bind findings to exact input bytes and criteria without exposing dialogue.
    from .redelivery import digest
    result["contract_sha256"] = digest(c)
    result["tracks"] = [{key: row[key] for key in ("episode","language","present","sha256","status")}
                        for row in structural["tracks"]]
    return result


def semantic_html(report):
    e=lambda x:escape(str(x),quote=True)
    s=report["summary"]
    cards=[("Structural · 规则质检",report.get("structural_status","—")),("Windows · 窗口数",s["examined_windows"]),
           ("Scored · 模型已评分",s["model_scored"]),("Review · 待复核",s["review_windows"])]
    top="".join(f'<div><small>{e(k)}</small><strong>{e(v)}</strong></div>' for k,v in cards)
    rows="".join("<tr>"+"".join(f"<td>{e(v)}</td>" for v in
        (r["episode"],r["language"],r["start_ms"],r["end_ms"],r["source_cues"],r["target_cues"],
         f'{r["coverage"]:.0%}',r["similarity"] if r["similarity"] is not None else "—",r["state"],", ".join(r["reasons"])))+"</tr>" for r in report["windows"])
    skipped="".join(f'<li>{e(x["episode"])} / {e(x["language"])}: {e(x["reason"])}</li>' for x in report["track_pairs_skipped"])
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ReelQC semantic review</title><style>body{{font:15px/1.5 system-ui;background:#f1f5f9;color:#182b3f;margin:0}}main{{max-width:1200px;margin:auto;padding:26px}}.cards{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}}.cards div,section{{background:white;border:1px solid #dce5ef;border-radius:12px;padding:16px}}strong{{font-size:24px;display:block}}table{{border-collapse:collapse;width:100%;min-width:850px}}th,td{{text-align:left;border-bottom:1px solid #e5edf4;padding:9px;vertical-align:top}}section{{margin:16px 0;overflow:auto}}small,p{{color:#5f7286}}</style><main><h1>多语种语义复核 / Semantic review</h1>
<p>{e(report["series_id"])} · {e(report["model"])} · threshold {e(report["threshold"])} · combined screening: {e(report.get("screening_state","—"))}</p>
<div class="cards">{top}</div><p>Omitted by limit / 因上限未扫描：{e(s["omitted_by_limit"])}；Skipped pairs / 无有效字幕轨对：{e(s["skipped_track_pairs"])}。Similarity is not translation accuracy. 分数不是翻译准确率。</p><section><table><thead><tr><th>Episode / 集数</th><th>Locale / 语种</th><th>Start ms</th><th>End ms</th><th>Source cues</th><th>Target cues</th><th>Coverage</th><th>Similarity</th><th>State</th><th>Review reasons</th></tr></thead><tbody>{rows}</tbody></table></section><section><h2>Skipped track pairs / 未扫描轨对</h2><ul>{skipped}</ul></section><p>{e(report["scope"])}</p></main></html>"""
