"""Explicit buyer-side intake with no filename or picture-cut guessing."""
from __future__ import annotations

from collections import Counter
import csv
import hashlib
import io
from pathlib import Path
import tempfile
import unicodedata

from .core import MAX_BYTES, MAX_TRACKS, QCError, label
from .redelivery import comparison_contract, digest, snapshot, compare

FIELDS = ("path", "episode", "locale", "track", "declared_cut", "action", "note")
MAX_MAPPING = 1_000_000
MAX_TOTAL = 20 * 1024 * 1024


def validate_path(path):
    # Incoming names are opaque inventory IDs, never used as file-system destinations.
    if (not isinstance(path, str) or not 1 <= len(path) <= 512 or
            "\\" in path or ":" in path or any(ord(c) < 32 or ord(c) == 127 for c in path) or
            any(part in ("", ".", "..") for part in path.split("/")) or
            not path.lower().endswith(".srt")):
        raise QCError("Invalid relative subtitle path.")
    return path


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_mapping(raw):
    if not isinstance(raw, bytes) or len(raw) > MAX_MAPPING:
        raise QCError("Mapping CSV exceeds 1 MB.")
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise QCError("Expected CSV columns: " + ", ".join(FIELDS))
        rows = []
        for row in reader:
            if None in row or any(not isinstance(v, str) for v in row.values()):
                raise QCError("Malformed mapping row.")
            if len(rows) >= MAX_TRACKS or any(len(v) > 512 for v in row.values()):
                raise QCError("Mapping exceeds row or field limit.")
            validate_path(row["path"])
            rows.append(row)
        return rows
    except (UnicodeError, csv.Error) as exc:
        raise QCError("Mapping must be a valid UTF-8 CSV.") from exc


def write_mapping(rows):
    f = io.StringIO(newline="")
    writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return f.getvalue().encode("utf-8")


def inventory(files):
    if not isinstance(files, list) or not files or len(files) > MAX_TRACKS:
        raise QCError("Choose 1–3000 SRT files per batch.")
    names, result = set(), {}
    total = 0
    for row in files:
        if not isinstance(row, dict) or set(row) != {"path", "data"}:
            raise QCError("Invalid file entry.")
        path = validate_path(row["path"])
        key = unicodedata.normalize("NFC", path).casefold()
        raw = row["data"]
        if key in names:
            raise QCError("Duplicate or ambiguous incoming filename.")
        if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
            raise QCError("Invalid SRT bytes or file exceeds 4 MB.")
        names.add(key)
        total += len(raw)
        if total > MAX_TOTAL:
            raise QCError("Subtitle data exceeds 20 MB.")
        result[path] = raw
    return result


def preview(files, mapping_bytes, contract, expected_cut):
    c = comparison_contract(contract)
    label(expected_cut, "expected picture cut")
    contents = inventory(files)
    rows = read_mapping(mapping_bytes)
    paths = Counter(r["path"] for r in rows)
    slots = Counter((r["episode"], r["locale"]) for r in rows if r["action"] == "include")
    results = []
    selected = {}
    for row in rows:
        issues = []
        raw = contents.get(row["path"])
        if raw is None: issues.append("file_not_found")
        if paths[row["path"]] > 1: issues.append("duplicate_mapping")
        if row["action"] == "include":
            if row["episode"] not in c["episodes"]: issues.append("unknown_episode")
            if row["locale"] not in c["languages"]: issues.append("exact_locale_required")
            if row["track"] != "subtitles": issues.append("unsupported_track")
            if row["declared_cut"] != expected_cut: issues.append("declared_cut_mismatch")
            if slots[(row["episode"], row["locale"])] > 1: issues.append("duplicate_slot")
        elif row["action"] == "exclude":
            if not row["note"].strip(): issues.append("exclusion_needs_reason")
        else:
            issues.append("explicit_action_required")
        status = "HOLD" if issues else "MAPPED" if row["action"] == "include" else "EXCLUDED"
        results.append({**row, "status": status, "issues": issues,
                        "sha256": sha(raw) if raw is not None else None})
        if status == "MAPPED":
            selected[(row["episode"], row["locale"])] = raw
    for path in sorted(contents.keys() - paths.keys()):
        results.append({"path": path, "status": "HOLD", "issues": ["unmapped_input"], "sha256": sha(contents[path])})
    status = "HOLD" if any(r["status"] == "HOLD" for r in results) or not selected else "MAPPED"
    return {"status": status, "rows": results, "mapped": len(selected),
            "excluded": sum(r["status"] == "EXCLUDED" for r in results),
            "conflicts": sum(r["status"] == "HOLD" for r in results),
            "scope": "Declared cut only; no video or language approval."}, selected


def prepare_pair(baseline, incoming, contract, cut, baseline_id, incoming_id, mode):
    c = comparison_contract(contract)
    label(baseline_id, "baseline batch")
    label(incoming_id, "incoming batch")
    if baseline_id == incoming_id or mode not in ("patch", "full"):
        raise QCError("Select distinct batch IDs and patch/full mode.")
    a, first = preview(baseline["files"], baseline["mapping"], contract, cut)
    b, second = preview(incoming["files"], incoming["mapping"], contract, cut)
    # Bind the exact inventory, mapping and metadata to the review. Not an authenticated receipt.
    fingerprint = digest({"contract": c, "cut": cut, "baseline": baseline_id,
                          "incoming": incoming_id, "mode": mode, "a": a, "b": b})
    result = {"baseline": a, "incoming": b, "fingerprint": fingerprint,
              "status": "MAPPED" if a["status"] == b["status"] == "MAPPED" else "HOLD",
              "cut": cut, "baseline_id": baseline_id, "incoming_id": incoming_id, "mode": mode}
    return result, first, second


def stage(path, contents):
    path.mkdir()
    for (ep, locale), data in sorted(contents.items()):
        dest = path / ep / (locale + ".srt")
        dest.parent.mkdir(exist_ok=True)
        with dest.open("xb") as f:
            f.write(data)


def reconcile(baseline, incoming, contract, cut, baseline_id, incoming_id, mode, confirmed_fingerprint, semantic_engine_factory=None):
    pre, a, b = prepare_pair(baseline, incoming, contract, cut, baseline_id, incoming_id, mode)
    if pre["status"] != "MAPPED" or pre["fingerprint"] != confirmed_fingerprint:
        raise QCError("Resolve mappings and confirm the current preview before reconciliation.")
    with tempfile.TemporaryDirectory(prefix="reelqc-intake-") as temp:
        root = Path(temp).resolve()
        stage(root / "base", a)
        stage(root / "incoming", b)
        ma = snapshot(root / "base", contract, baseline_id)
        mb = snapshot(root / "incoming", contract, incoming_id, mode, ma)
        report = compare(root / "base", ma, root / "incoming", mb, contract)
        if semantic_engine_factory is not None:
            try:
                from .semantic import semantic_audit
                stage(root / "effective", {**a, **b} if mode == "patch" else b)
                report["semantic_review"] = semantic_audit(root / "effective", contract,
                    semantic_engine_factory(), structural_report=report["current_report"])
            except (QCError, OSError, RuntimeError, ValueError):
                # Do not overwrite the verified structural receipt if optional inference fails.
                report["semantic_error"] = "Optional model review did not complete; rule result is unchanged. Check local model and dependencies."
    report["intake"] = pre
    report["baseline_manifest"] = ma
    report["incoming_manifest"] = mb
    report["scope"] += " Mapping decisions and cut IDs are operator declarations; no picture verification."
    return report
