"""Named-baseline redelivery comparison without counterfeiting approval."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import tempfile
from collections import Counter
from html import escape
from .core import audit, label, parse_contract, read_bytes, QCError, HASH
from .setup import save_json

RULESET = "reelqc-structural-1"
SCHEMA = "reelqc-batch-1"


def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,
                                     separators=(",",":"),allow_nan=False).encode("utf-8")).hexdigest()


def comparison_contract(contract):
    c=parse_contract(contract)
    # A patch can mix original and correction versions. A global version requirement
    # would falsely reject retained tracks. Use explicit batch identity instead.
    if c["expected_revision"] is not None:
        raise QCError("redelivery contract must omit expected_revision; mixed batches use named manifests")
    return c


def verify_manifest(m,contract):
    c=comparison_contract(contract)
    if not isinstance(m,dict) or m.get("schema")!=SCHEMA:
        raise QCError("expected reelqc-batch-1 manifest")
    label(m.get("batch_id"),"batch id")
    if m.get("series_id")!=c["series_id"] or m.get("ruleset")!=RULESET or m.get("contract_sha256")!=digest(c):
        raise QCError("series, ruleset or contract mismatch")
    if m.get("mode") not in ("baseline","patch","full"):
        raise QCError("invalid batch mode")
    if m["mode"]=="baseline":
        if m.get("parent_id") is not None or m.get("parent_sha256") is not None:
            raise QCError("baseline must not declare a parent")
    else:
        label(m.get("parent_id"),"parent batch")
        parent=m.get("parent_sha256")
        if not isinstance(parent,str) or not HASH.fullmatch(parent):
            raise QCError("invalid parent manifest digest")
        if m["parent_id"]==m["batch_id"]:
            raise QCError("redelivery must have a new batch id")
    tracks=m.get("tracks")
    if not isinstance(tracks,list) or len(tracks)>len(c["episodes"])*len(c["languages"]):
        raise QCError("invalid manifest tracks")
    seen={}
    for slot in tracks:
        if not isinstance(slot,dict) or set(slot)!={"episode","language","sha256"}:
            raise QCError("invalid track entry")
        ep=label(slot["episode"],"episode");lang=label(slot["language"],"language")
        if ep not in c["episodes"] or lang not in c["languages"] or (ep,lang) in seen:
            raise QCError("unknown or duplicate slot")
        value=slot["sha256"]
        if not isinstance(value,str) or not HASH.fullmatch(value):
            raise QCError("invalid track hash")
        seen[(ep,lang)]=value.lower()
    return c,seen


def read_slots(root,c):
    root=Path(root).resolve()
    if not root.is_dir(): raise QCError("delivery must be a directory")
    result={}
    total=0
    root_names={x.name for x in root.iterdir()}
    for ep in c["episodes"]:
        folder=root/ep
        if folder.is_symlink(): raise QCError("symlinked episode folder is not supported")
        names={x.name for x in folder.iterdir()} if folder.is_dir() else set()
        for lang in c["languages"]:
            p=root/ep/(lang+".srt")
            if not p.exists() and not p.is_symlink(): continue
            if ep not in root_names or p.name not in names:
                raise QCError("track spelling differs from contract")
            raw=read_bytes(p,root)
            total+=len(raw)
            if total>128_000_000:
                raise QCError("redelivery comparison exceeds 128 MB limit")
            result[(ep,lang)]=raw
    # Unexpected subtitle files must not silently vanish in a redelivery receipt.
    for folder in root.iterdir():
        if folder.suffix.lower()==".srt" and folder.is_file():
            raise QCError("subtitle files must be inside named episode folders")
        if folder.is_symlink():
            if folder.name.casefold() in {ep.casefold() for ep in c["episodes"]}:
                raise QCError("symlinked episode folder is not supported")
            continue
        if not folder.is_dir(): continue
        for p in folder.iterdir():
            if p.suffix.lower()==".srt" and (folder.name,p.stem) not in result:
                raise QCError("unexpected subtitle path in redelivery package")
    return result


def snapshot(root,contract,batch_id,mode="baseline",parent=None):
    c=comparison_contract(contract)
    label(batch_id,"batch id")
    if mode not in ("baseline","full","patch"): raise QCError("invalid batch mode")
    if mode=="baseline" and parent is not None: raise QCError("baseline must not have a parent")
    if mode!="baseline":
        if parent is None: raise QCError("full and patch deliveries require a parent manifest")
        verify_manifest(parent,contract)
        if parent["batch_id"]==batch_id: raise QCError("batch id must change")
    files=read_slots(root,c)
    if mode=="patch" and not files: raise QCError("empty patch is not a redelivery")
    return {"schema":SCHEMA,"series_id":c["series_id"],"ruleset":RULESET,
            "contract_sha256":digest(c),"batch_id":batch_id,"mode":mode,
            "parent_id":parent["batch_id"] if parent else None,
            "parent_sha256":digest(parent) if parent else None,
            "tracks":[{"episode":ep,"language":lang,"sha256":hashlib.sha256(raw).hexdigest()}
                      for (ep,lang),raw in sorted(files.items())]}


def ensure_bytes(root,c,declared):
    data=read_slots(root,c)
    actual={slot:hashlib.sha256(raw).hexdigest() for slot,raw in data.items()}
    if actual!=declared:
        raise QCError("delivery files differ from declared manifest (missing, extra, or changed bytes)")
    return data


def qc_effective(data,contract):
    with tempfile.TemporaryDirectory(prefix="reelqc-compare-") as d:
        root=Path(d)
        for (ep,lang),raw in data.items():
            p=root/ep/(lang+".srt")
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(raw)
        return audit(root,contract)


def compare(base_root,base_manifest,new_root,new_manifest,contract):
    c,b=verify_manifest(base_manifest,contract)
    _,n=verify_manifest(new_manifest,contract)
    if new_manifest["mode"] not in ("patch","full"):
        raise QCError("comparison requires a patch or full redelivery manifest")
    if new_manifest["parent_id"]!=base_manifest["batch_id"] or new_manifest["parent_sha256"]!=digest(base_manifest):
        raise QCError("stale or unrelated baseline manifest")
    if new_manifest["mode"]=="patch" and not n: raise QCError("empty patch")
    before=ensure_bytes(base_root,c,b)
    incoming=ensure_bytes(new_root,c,n)
    after={**before,**incoming} if new_manifest["mode"]=="patch" else incoming
    old_report=qc_effective(before,contract)
    new_report=qc_effective(after,contract)
    old_rows={(t["episode"],t["language"]):t for t in old_report["tracks"]}
    new_rows={(t["episode"],t["language"]):t for t in new_report["tracks"]}
    changes=[]
    for slot,new in new_rows.items():
        prev=old_rows[slot]
        old_hash=prev["sha256"];new_hash=new["sha256"]
        if new_hash is None: content="missing"
        elif old_hash is None: content="newly_supplied"
        elif old_hash==new_hash: content="unchanged"
        else: content="replaced"
        old_issues=[f for f in old_report["findings"] if (f["episode"],f["language"])==slot]
        new_issues=[f for f in new_report["findings"] if (f["episode"],f["language"])==slot]
        # Compare the actual current finding locations/details, regardless of byte identity;
        # a source-track change can change checks for an untouched target.
        old_keys={digest(x):x for x in old_issues}; new_keys={digest(x):x for x in new_issues}
        resolved=[old_keys[k] for k in sorted(old_keys.keys()-new_keys.keys())]
        added=[new_keys[k] for k in sorted(new_keys.keys()-old_keys.keys())]
        if content=="missing": transition="missing"
        elif content=="newly_supplied": transition="newly_supplied"
        elif prev["status"]!="CHECKED" and new["status"]=="CHECKED":
            transition="fixed" if content=="replaced" else "rechecked_clear"
        elif content=="unchanged" and not added and not resolved: transition="unchanged"
        elif content=="unchanged": transition="rechecked_changed"
        elif new["status"]=="CHECKED": transition="replaced_clear"
        else: transition="needs_review"
        changes.append({"episode":slot[0],"language":slot[1],"content":content,"transition":transition,
                        "previous_status":prev["status"],"current_status":new["status"],
                        "previous_sha256":old_hash,"current_sha256":new_hash,
                        "incoming":slot in incoming,"prior_findings":old_issues,
                        "current_findings":new_issues,"no_longer_detected":resolved,"newly_detected":added})
    counts=Counter(t["transition"] for t in changes)
    # Effective snapshot corresponds to full current file set; report preserves ancestry.
    effective={"schema":SCHEMA,"series_id":c["series_id"],"ruleset":RULESET,
               "contract_sha256":digest(c),"batch_id":new_manifest["batch_id"],"mode":"full",
               "parent_id":base_manifest["batch_id"],"parent_sha256":digest(base_manifest),
               "tracks":[{"episode":ep,"language":lang,"sha256":hashlib.sha256(raw).hexdigest()}
                         for (ep,lang),raw in sorted(after.items())]}
    return {"schema":"reelqc-redelivery-1","series_id":c["series_id"],"ruleset":RULESET,
            "contract_sha256":digest(c),"base_batch":base_manifest["batch_id"],
            "incoming_batch":new_manifest["batch_id"],"mode":new_manifest["mode"],
            "status":new_report["status"],"summary":{"slots":len(changes),
            "previous_present":old_report["summary"]["present_tracks"],
            "effective_present":new_report["summary"]["present_tracks"],
            "transitions":dict(sorted(counts.items())),
            "blockers":new_report["summary"]["blockers"],"warnings":new_report["summary"]["warnings"]},
            "changes":changes,"prior_report":old_report,"current_report":new_report,
            "effective_manifest":effective,
            "scope":"Technical re-audit against unchanged rules; not buyer sign-off or semantic translation/media approval. Manifests are operator populated, not authenticated."}


def receipt_html(r):
    e=lambda v: escape(str(v),quote=True)
    rows=[]
    for t in r["changes"]:
        prior=", ".join(x["code"] for x in t["prior_findings"]) or "—"
        current=", ".join(x["code"] for x in t["current_findings"]) or "—"
        rows.append(f'<tr><td>{e(t["episode"])}</td><td>{e(t["language"])}</td><td>{e(t["transition"])}</td><td>{e(t["previous_status"])}</td><td>{e(t["current_status"])}</td><td>{e(prior)}</td><td>{e(current)}</td></tr>')
    s=r["summary"]
    cards=[("模式 / Mode",r["mode"]),("结果 / Result",r["status"]),("实收 / Present",f'{s["effective_present"]}/{s["slots"]}'),("阻断 / Blockers",s["blockers"])]
    cards_html="".join(f'<div><span>{e(k)}</span><strong>{e(v)}</strong></div>' for k,v in cards)
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Reel QC batch reconciliation</title>
<style>body{{background:#f4f7fa;color:#182c3d;font:15px/1.5 system-ui,sans-serif;margin:0}}main{{max-width:1080px;margin:auto;padding:32px 18px}}h1{{font-size:28px}}.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}}.cards div,section{{background:white;border:1px solid #d7e2ee;border-radius:12px;padding:16px}}strong{{display:block;font-size:26px}}.cards span,footer{{color:#65758a}}section{{margin:18px 0;overflow:auto}}table{{border-collapse:collapse;width:100%;min-width:700px}}td,th{{border-bottom:1px solid #e8edf4;padding:10px;text-align:left}}.tag{{color:#1d5eaf;font-weight:bold}}</style>
<main><div class="tag">REEL QC · BATCH RECONCILIATION</div><h1>复交验收单 / Redelivery receipt</h1><p>{e(r["series_id"])} · {e(r["base_batch"])} → {e(r["incoming_batch"])} · {e(r["ruleset"])}</p><div class="cards">{cards_html}</div>
<section><h2>轨道变化 / Slot transitions</h2><p>{e(s["transitions"])}</p><table><thead><tr><th>Episode / 集数</th><th>Locale / 语言</th><th>Transition / 变化</th><th>Before / 原状态</th><th>After / 现状态</th><th>Prior findings</th><th>Current findings</th></tr></thead><tbody>{"".join(rows)}</tbody></table></section><footer>{e(r["scope"])}</footer></main></html>"""


def write_comparison(r,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    save_json(out/"comparison.json",r)
    save_json(out/"effective_manifest.json",r["effective_manifest"])
    with (out/"receipt.html").open("x",encoding="utf-8") as f: f.write(receipt_html(r))
