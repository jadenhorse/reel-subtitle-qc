"""Generate starter contract and supplier-declared receipt drafts."""
from pathlib import Path
import hashlib
import json
from .core import QCError, label, parse_contract, read_bytes, MAX_TRACKS


def starter_contract(series_id,episode_count,source,languages,revision=None):
    if type(episode_count) is not int or not 1<=episode_count<=9999:
        raise QCError("episode count must be between 1 and 9999")
    langs=languages.split(",") if isinstance(languages,str) else languages
    if not isinstance(langs,list) or len(set(langs))!=len(langs):
        raise QCError("languages must be unique")
    if episode_count*len(langs)>MAX_TRACKS:
        raise QCError("track count exceeds limit")
    profiles={}
    for lang in langs:
        label(lang,"language")
        cjk=lang.split("-")[0].lower() in ("zh","ja","ko")
        profiles[lang]={"max_cps":12 if cjk else 20,"max_lines":2,"max_line_chars":20 if cjk else 42}
    result={"schema":"reelqc-contract-1","series_id":series_id,
            "episodes":[f"EP{i:03d}" for i in range(1,episode_count+1)],
            "source_language":source,"languages":profiles,"min_source_coverage":0.65,
            "glossary":[],"episode_duration_ms":{}}
    if revision is not None: result["expected_revision"]=revision
    parse_contract(result)
    return result


def draft_receipt(root,contract,revision):
    """Hash expected delivered files; revision is a human declaration, not verified."""
    c=parse_contract(contract);label(revision,"declared revision")
    root=Path(root).resolve()
    if not root.is_dir(): raise QCError("delivery root is not a directory")
    tracks=[]
    for ep in c["episodes"]:
        for lang in c["languages"]:
            try:
                raw=read_bytes(root/ep/(lang+".srt"),root)
            except (QCError,OSError) as exc:
                raise QCError(f"cannot hash required track {ep}/{lang}.srt") from exc
            tracks.append({"episode":ep,"language":lang,"revision":revision,
                           "sha256":hashlib.sha256(raw).hexdigest()})
    return {"schema":"reelqc-receipt-1","series_id":c["series_id"],
            "tracks":tracks,"scope":"Supplier-generated draft, declared revision, not authenticated provenance."}


def save_json(path,obj):
    with Path(path).open("x",encoding="utf-8") as f:
        json.dump(obj,f,ensure_ascii=False,indent=2,allow_nan=False);f.write("\n")
