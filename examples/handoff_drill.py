"""Synthetic, local-only experiment: buyer intake before redelivery.
Run from repo: PYTHONPATH=src python3 examples/handoff_drill.py --out /tmp/reelqc-handoff
Not a production importer or an adapter for any named vendor.
"""
from collections import Counter
import argparse
import csv
import hashlib
from pathlib import Path, PurePosixPath
from reelqc.core import QCError, parse_contract, read_bytes
from reelqc.demo import srt
from reelqc.redelivery import snapshot, compare, write_comparison
from reelqc.setup import save_json

FIELDS = ("supplier", "filename", "episode", "locale", "track", "declared_cut", "action", "note")


def mapping(path, rows):
    with path.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(dict(zip(FIELDS, row)) for row in rows)


def preview(root, csv_path, contract, expected_cut):
    root = Path(root).resolve()
    c = parse_contract(contract)
    with csv_path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise QCError("unexpected mapping headers")
        rows = list(reader)
    slots = Counter((r["episode"], r["locale"]) for r in rows if r["action"] == "include")
    files = Counter((r["supplier"], r["filename"]) for r in rows)
    report = []
    selected = {}
    for r in rows:
        issues = []
        raw = None
        filename = PurePosixPath(r["filename"])
        if (r["supplier"] not in {"supplier-a", "supplier-b"} or
                filename.is_absolute() or len(filename.parts) != 1 or
                filename.suffix.lower() != ".srt" or "\\" in r["filename"]):
            issues.append("invalid_source_path")
        else:
            try:
                raw = read_bytes(root / r["supplier"] / filename.name, root)
            except (QCError, OSError):
                issues.append("unreadable_source")
        if files[(r["supplier"], r["filename"])] != 1:
            issues.append("duplicate_input_row")
        if r["action"] == "exclude":
            if not r["note"].strip():
                issues.append("exclusion_needs_reason")
        elif r["action"] == "include":
            if r["episode"] not in c["episodes"]:
                issues.append("unrecognized_episode")
            if r["locale"] not in c["languages"]:
                issues.append("exact_locale_required")
            if r["track"] != "subtitles":
                issues.append("unsupported_track")
            if r["declared_cut"] != expected_cut:
                issues.append("declared_cut_mismatch")
            if slots[(r["episode"], r["locale"])] > 1:
                issues.append("duplicate_slot")
        else:
            issues.append("explicit_action_required")
        state = "HOLD" if issues else "EXCLUDED" if r["action"] == "exclude" else "MAPPED"
        report.append({**r, "status": state, "issues": issues,
                       "sha256": hashlib.sha256(raw).hexdigest() if raw is not None else None})
        if state == "MAPPED":
            selected[(r["episode"], r["locale"])] = raw
    # The experiment's flat supplier folders are never silently trimmed.
    listed = set(files)
    discovered = {(p.parent.name, p.name) for p in root.glob("*/*")
                  if p.suffix.lower() == ".srt"}
    for supplier, filename in sorted(discovered - listed):
        report.append({"supplier": supplier, "filename": filename,
                       "status": "HOLD", "issues": ["unmapped_input"]})
    return {"status": "HOLD" if any(r["status"] == "HOLD" for r in report) else "MAPPED",
            "rows": report, "scope": "Operator-declared mapping; picture cut and translation not verified."}, selected


def stage(root, mapping_file, contract, expected_cut, staged):
    result, selected = preview(root, mapping_file, contract, expected_cut)
    if result["status"] != "MAPPED":
        raise QCError("mapping preview must be resolved before staging")
    staged.mkdir()
    for (ep, locale), data in sorted(selected.items()):
        p = staged / ep / (locale + ".srt")
        p.parent.mkdir(exist_ok=True)
        p.write_bytes(data)
    return result


def run(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    c = {"schema": "reelqc-contract-1", "series_id": "synthetic-handoff",
         "episodes": ["E01", "E02"], "source_language": "en-US",
         "languages": {"en-US": {"max_cps": 20}, "pt-BR": {"max_cps": 20}}}
    original = out / "original"; patch = out / "patch"
    a = original / "supplier-a"; b = original / "supplier-b"; p = patch / "supplier-b"
    for folder in (a, b, p):
        folder.mkdir(parents=True)
    (a / "01_eng_FINAL.srt").write_text(srt([(0, 2000, "Hi."), (3000, 5000, "Come in.")]), encoding="utf-8")
    (a / "Episode 2 - EN.srt").write_text(srt([(0, 2000, "Wait here.")]), encoding="utf-8")
    (b / "episode1 br delivered.srt").write_text(srt([(0, 3500, "Oi."), (3000, 5000, "Entre.")]), encoding="utf-8")
    (b / "ep1_pt_alt.srt").write_text(srt([(0, 2000, "Olá.")]), encoding="utf-8")
    (b / "ep02_PT.srt").write_text(srt([(0, 2000, "Espere.")]), encoding="utf-8")
    (p / "E1_fix_final2.srt").write_text(srt([(0, 2000, "Oi."), (3000, 5000, "Entre.")]), encoding="utf-8")
    cut = "cut-07"
    def row(supplier, name, ep, lang, action="include", reason=""):
        return (supplier, name, ep, lang, "subtitles", cut, action, reason)
    rows = [row("supplier-a", "01_eng_FINAL.srt", "E01", "en-US"),
            row("supplier-a", "Episode 2 - EN.srt", "E02", "en-US"),
            row("supplier-b", "episode1 br delivered.srt", "E01", "pt-BR"),
            row("supplier-b", "ep1_pt_alt.srt", "E01", "pt-BR"),
            row("supplier-b", "ep02_PT.srt", "E02", "pt")]
    mapping(out / "initial.csv", rows)
    initial, _ = preview(original, out / "initial.csv", c, cut)
    save_json(out / "initial-preview.json", initial)
    assert initial["status"] == "HOLD"
    assert sum("duplicate_slot" in r["issues"] for r in initial["rows"]) == 2
    assert sum("exact_locale_required" in r["issues"] for r in initial["rows"]) == 1
    rows = rows[:3] + [
        row("supplier-b", "ep1_pt_alt.srt", "E01", "pt-BR", "exclude", "Fictional buyer confirms delivered file is authoritative"),
        row("supplier-b", "ep02_PT.srt", "E02", "pt", "exclude", "Locale not confirmed; wait for replacement")]
    mapping(out / "buyer-confirmed.csv", rows)
    mapping(out / "patch.csv", [row("supplier-b", "E1_fix_final2.srt", "E01", "pt-BR")])
    before_hashes = {x: hashlib.sha256(x.read_bytes()).hexdigest() for x in original.glob("*/*.srt")}
    base_root, patch_root = out / "staged-base", out / "staged-patch"
    confirmed = stage(original, out / "buyer-confirmed.csv", c, cut, base_root)
    patch_preview = stage(patch, out / "patch.csv", c, cut, patch_root)
    save_json(out / "confirmed-preview.json", confirmed)
    save_json(out / "patch-preview.json", patch_preview)
    ma = snapshot(base_root, c, "BATCH-1")
    mb = snapshot(patch_root, c, "BATCH-2", "patch", ma)
    r = compare(base_root, ma, patch_root, mb, c)
    r["scope"] = "SYNTHETIC HANDOFF DRILL ONLY. " + r["scope"]
    write_comparison(r, out / "report")
    assert r["status"] == "HOLD" and r["summary"]["transitions"] == {"fixed": 1, "missing": 1, "unchanged": 2}
    assert all(hashlib.sha256(x.read_bytes()).hexdigest() == h for x, h in before_hashes.items())
    save_json(out / "contract.json", c)
    save_json(out / "baseline.json", ma)
    save_json(out / "patch-manifest.json", mb)
    return {"initial_status": initial["status"], "confirmed_mapping_status": confirmed["status"],
            "redelivery_status": r["status"], "summary": r["summary"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    print(run(parser.parse_args().out))
