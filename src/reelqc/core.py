"""Deterministic delivery checks. No network, translation model, or video access."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import math
import re
import unicodedata
from collections import Counter

MAX_BYTES = 4_000_000
MAX_TRACKS = 3000
MAX_CUES = 20_000
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
HASH = re.compile(r"[a-fA-F0-9]{64}\Z")
TS = r"(\d{2,}):(\d{2}):(\d{2})[,.](\d{3})"
TIMING = re.compile(r"^" + TS + r"\s*-->\s*" + TS + r"\s*$")
TAGS = re.compile(r"</?(?:b|i|u|s|font)(?:\s+[^<>]*)?>", re.I)
SEVERITIES = ("blocker","warning")


class QCError(ValueError):
    pass


@dataclass(frozen=True)
class Cue:
    number: int
    start: int
    end: int
    text: str


def label(value, what):
    if not isinstance(value,str) or not SAFE_ID.fullmatch(value):
        raise QCError(f"invalid {what}: use alphanumeric, hyphen or underscore")
    return value


def finite(value, what, lower, upper):
    if type(value) not in (int,float) or not lower <= value <= upper or not math.isfinite(value):
        raise QCError(f"invalid {what}")
    return value


def unique_list(value, what):
    if not isinstance(value,list) or not value:
        raise QCError(f"{what} must be a nonempty list")
    result=[label(x,what) for x in value]
    if len({x.casefold() for x in result}) != len(result):
        raise QCError(f"duplicate {what}")
    return result


def read_bytes(path, root=None):
    path=Path(path)
    if root is not None:
        root=Path(root).resolve()
        # Never follow an input symlink or a symlinked ancestor under the root.
        if not path.resolve().is_relative_to(root):
            raise QCError("input path escapes root")
        for part in [path,*path.parents]:
            if part==root: break
            if part.is_symlink(): raise QCError("symlink input not supported")
    elif path.is_symlink():
        raise QCError("symlink input not supported")
    if not path.is_file():
        raise QCError("input is not a regular file")
    with path.open("rb") as f:
        raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise QCError("input exceeds 4 MB limit")
    return raw


def load_json(path):
    def pairs(fields):
        result={}
        for k,v in fields:
            if k in result: raise QCError("duplicate JSON key")
            result[k]=v
        return result
    return json.loads(read_bytes(path).decode("utf-8-sig"),object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(QCError("non-finite JSON value")))


def parse_contract(c):
    if not isinstance(c,dict) or c.get("schema")!="reelqc-contract-1":
        raise QCError("expected reelqc-contract-1")
    series=label(c.get("series_id"),"series id")
    episodes=unique_list(c.get("episodes"),"episode")
    langs=c.get("languages")
    if not isinstance(langs,dict) or len(langs)<2:
        raise QCError("at least two language profiles required")
    if len(episodes)*len(langs)>MAX_TRACKS: raise QCError("track count exceeds limit")
    profiles={}
    if any(not isinstance(lang,str) for lang in langs) or len({lang.casefold() for lang in langs})!=len(langs):
        raise QCError("duplicate or invalid language id")
    for lang,profile in langs.items():
        label(lang,"language")
        if not isinstance(profile,dict): raise QCError("invalid language profile")
        profiles[lang]={"max_cps":finite(profile.get("max_cps",20),"max_cps",1,100),
                        "max_lines":finite(profile.get("max_lines",2),"max_lines",1,10),
                        "max_line_chars":finite(profile.get("max_line_chars",42),"max_line_chars",1,500)}
    for profile in profiles.values():
        for key in ("max_lines","max_line_chars"):
            if type(profile[key]) is not int: raise QCError(f"{key} must be an integer")
    source=label(c.get("source_language"),"source language")
    if source not in profiles: raise QCError("source language not listed")
    rev=c.get("expected_revision")
    if rev is not None: label(rev,"expected revision")
    coverage=finite(c.get("min_source_coverage",0.65),"min_source_coverage",0,1)
    glossary=c.get("glossary",[])
    if not isinstance(glossary,list): raise QCError("invalid glossary")
    seen=set()
    for term in glossary:
        if not isinstance(term,dict): raise QCError("invalid glossary entry")
        ident=label(term.get("id"),"term id")
        if ident in seen: raise QCError("duplicate term id")
        seen.add(ident)
        if not isinstance(term.get("source"),str) or not term["source"].strip(): raise QCError("invalid source term")
        translations=term.get("targets")
        if not isinstance(translations,dict) or not translations: raise QCError("invalid target terms")
        for lang,words in translations.items():
            if lang not in profiles or lang==source or not isinstance(words,list) or not words or any(not isinstance(w,str) or not w.strip() for w in words):
                raise QCError("invalid target term alternatives")
    lengths=c.get("episode_duration_ms",{})
    if not isinstance(lengths,dict): raise QCError("invalid episode durations")
    for ep,ms in lengths.items():
        if ep not in episodes or type(ms) is not int or ms<=0: raise QCError("invalid episode duration")
    return {"series_id":series,"episodes":episodes,"languages":profiles,"source_language":source,
            "expected_revision":rev,"min_source_coverage":coverage,"glossary":glossary,"episode_duration_ms":lengths}


def parse_receipt(receipt,c):
    if receipt is None: return {}
    if not isinstance(receipt,dict) or receipt.get("schema")!="reelqc-receipt-1" or receipt.get("series_id")!=c["series_id"]:
        raise QCError("receipt schema or series mismatch")
    items=receipt.get("tracks")
    if not isinstance(items,list) or len(items)>MAX_TRACKS: raise QCError("invalid receipt track list")
    result={}
    for row in items:
        if not isinstance(row,dict): raise QCError("invalid receipt row")
        ep=label(row.get("episode"),"receipt episode")
        lang=label(row.get("language"),"receipt language")
        if (ep,lang) in result or ep not in c["episodes"] or lang not in c["languages"]:
            raise QCError("duplicate or unexpected receipt track")
        revision=label(row.get("revision"),"receipt revision")
        digest=row.get("sha256")
        if not isinstance(digest,str) or not HASH.fullmatch(digest): raise QCError("invalid receipt sha256")
        result[(ep,lang)]={"revision":revision,"sha256":digest.lower()}
    return result


def issue(code,severity,episode,language,detail,cue=None):
    obj={"code":code,"severity":severity,"episode":episode,"language":language,"detail":detail,
         "cue":cue.number if cue else None,"start_ms":cue.start if cue else None}
    return obj


def to_ms(groups):
    h,m,s,ms=map(int,groups)
    if m>59 or s>59 or h>999: raise QCError("timestamp out of range")
    return ((h*60+m)*60+s)*1000+ms


def parse_srt(raw,ep,lang):
    try:
        text=raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return [],[issue("encoding","blocker",ep,lang,"Not valid UTF-8 (BOM allowed).")]
    text=text.replace("\r\n","\n").replace("\r","\n").strip()
    if not text: return [],[issue("empty_file","blocker",ep,lang,"Subtitle file contains no cues.")]
    blocks=re.split(r"\n[ \t]*\n+",text)
    if len(blocks)>MAX_CUES:
        return [],[issue("cue_limit","blocker",ep,lang,"Too many cues to verify.")]
    cues=[]
    problems=[]
    for pos,block in enumerate(blocks,1):
        lines=block.splitlines()
        if len(lines)<2 or not re.fullmatch(r"[0-9]{1,9}",lines[0].strip()):
            problems.append(issue("malformed_cue","blocker",ep,lang,f"Block {pos}: missing/invalid cue index."))
            continue
        number=int(lines[0])
        match=TIMING.fullmatch(lines[1].strip())
        if match is None:
            problems.append(issue("malformed_timing","blocker",ep,lang,f"Block {pos}: invalid timestamp."))
            continue
        try: start,end=to_ms(match.groups()[:4]),to_ms(match.groups()[4:])
        except QCError:
            problems.append(issue("malformed_timing","blocker",ep,lang,f"Block {pos}: timestamp out of range."))
            continue
        cue=Cue(number,start,end,"\n".join(lines[2:]))
        if end<=start:
            problems.append(issue("nonpositive_duration","blocker",ep,lang,"Cue end must follow its start.",cue))
            continue
        if number!=pos:
            problems.append(issue("cue_numbering","warning",ep,lang,f"Expected sequential cue number {pos}.",cue))
        cues.append(cue)
    if not cues:
        problems.append(issue("no_valid_cues","blocker",ep,lang,"No valid cues parsed."))
    return cues,problems


def visible(text):
    return TAGS.sub("",text)


def count_chars(text):
    return sum(not (ch.isspace() or unicodedata.category(ch) in ("Mn","Me","Cf"))
               for ch in visible(text))


def local_checks(cues,ep,lang,profile,episode_duration):
    problems=[]
    last_start=-1
    furthest_end=-1
    for cue in cues:
        if cue.start<last_start:
            problems.append(issue("out_of_order","blocker",ep,lang,"Cue onset is earlier than the preceding cue.",cue))
        if cue.start<furthest_end:
            problems.append(issue("overlap","blocker",ep,lang,"Cue overlaps an earlier cue.",cue))
        if episode_duration is not None and cue.end>episode_duration:
            problems.append(issue("past_episode_end","blocker",ep,lang,"Cue extends beyond declared episode duration.",cue))
        last_start=cue.start; furthest_end=max(furthest_end,cue.end)
        n=count_chars(cue.text)
        if not n:
            problems.append(issue("empty_cue","blocker",ep,lang,"Cue has no visible text.",cue))
            continue
        cps=n*1000/(cue.end-cue.start)
        if cps>profile["max_cps"]:
            problems.append(issue("reading_speed","warning",ep,lang,f"{cps:.1f} chars/sec exceeds configured {profile['max_cps']}.",cue))
        lines=visible(cue.text).splitlines()
        if len(lines)>profile["max_lines"]:
            problems.append(issue("too_many_lines","warning",ep,lang,f"{len(lines)} lines exceeds configured {profile['max_lines']}.",cue))
        if any(count_chars(line)>profile["max_line_chars"] for line in lines):
            problems.append(issue("line_length","warning",ep,lang,f"Line exceeds configured {profile['max_line_chars']} visible characters.",cue))
    return problems


def normalized(text):
    return " ".join(unicodedata.normalize("NFKC",visible(text)).casefold().split())


def contains_term(haystack, term):
    needle=normalized(term)
    if not needle: return False
    # Whole words for Latin-like phrases; CJK terms are ordinarily not space-delimited.
    if needle.isascii() and needle[0].isalnum() and needle[-1].isalnum():
        return re.search(r"(?<!\w)"+re.escape(needle)+r"(?!\w)",haystack) is not None
    return needle in haystack


def merged_intervals(cues):
    merged=[]
    for cue in sorted(cues,key=lambda x:(x.start,x.end)):
        if not count_chars(cue.text): continue
        if merged and cue.start<=merged[-1][1]:
            merged[-1]=(merged[-1][0],max(merged[-1][1],cue.end))
        else: merged.append((cue.start,cue.end))
    return merged


def evaluate_alignment(source,target,ep,lang,c):
    result=[]
    target=sorted([q for q in target if count_chars(q.text)],key=lambda x:x.start)
    coverage=merged_intervals(target)
    pointer=0
    term_pointer=0
    # Use merged interval union so overlaps cannot inflate coverage.
    for cue in sorted(source,key=lambda x:x.start):
        if not count_chars(cue.text): continue
        while pointer<len(coverage) and coverage[pointer][1]<=cue.start: pointer+=1
        i=pointer; covered=0
        while i<len(coverage) and coverage[i][0]<cue.end:
            a,b=coverage[i]
            covered+=max(0,min(b,cue.end)-max(a,cue.start));i+=1
        ratio=covered/(cue.end-cue.start)
        if ratio<c["min_source_coverage"]:
            result.append(issue("source_coverage","warning",ep,lang,
                                f"Only {ratio:.0%} of source cue duration covered; review suspected omission/retiming.",cue))
        while term_pointer<len(target) and target[term_pointer].end<=cue.start: term_pointer+=1
        i=term_pointer; matching=[]
        while i<len(target) and target[i].start<cue.end:
            if target[i].end>cue.start: matching.append(target[i].text)
            i+=1
        source_text=normalized(cue.text)
        target_text=normalized(" ".join(matching))
        for term in c["glossary"]:
            accepted=term["targets"].get(lang,[])
            if accepted and contains_term(source_text,term["source"]) and not any(contains_term(target_text,w) for w in accepted):
                result.append(issue("glossary_review","warning",ep,lang,
                                    f"Configured term ID {term['id']} not found in overlapping target cues; human review needed.",cue))
    return result


def audit(root,contract,receipt=None):
    c=parse_contract(contract); r=parse_receipt(receipt,c)
    root=Path(root).resolve()
    if not root.is_dir(): raise QCError("delivery root is not a directory")
    findings=[]; tracks=[]; parsed={}; expected=set()
    for ep in c["episodes"]:
        for lang,p in c["languages"].items():
            name=f"{ep}/{lang}.srt";expected.add(name)
            path=root/name
            row={"episode":ep,"language":lang,"path":name,"present":False,
                 "cue_count":0,"sha256":None,"revision":None}
            tracks.append(row)
            if not path.exists() and not path.is_symlink():
                findings.append(issue("missing_track","blocker",ep,lang,"Required subtitle track is missing."))
                continue
            row["present"]=True
            try: raw=read_bytes(path,root)
            except (QCError,OSError):
                findings.append(issue("unreadable_track","blocker",ep,lang,"Unsafe, oversized or unreadable subtitle file."))
                continue
            digest=hashlib.sha256(raw).hexdigest()
            row["sha256"]=digest
            recorded=r.get((ep,lang))
            if recorded:
                row["revision"]=recorded["revision"]
                if recorded["sha256"]!=digest:
                    findings.append(issue("receipt_hash_mismatch","blocker",ep,lang,"Track bytes differ from supplier-declared SHA256."))
                if c["expected_revision"] is not None and recorded["revision"]!=c["expected_revision"]:
                    findings.append(issue("revision_mismatch","blocker",ep,lang,"Declared track revision differs from contract."))
            elif receipt is not None or c["expected_revision"] is not None:
                findings.append(issue("missing_receipt","blocker",ep,lang,"Track has no corresponding receipt entry."))
            cues,problems=parse_srt(raw,ep,lang)
            row["cue_count"]=len(cues)
            findings.extend(problems)
            checks=local_checks(cues,ep,lang,p,c["episode_duration_ms"].get(ep))
            findings.extend(checks)
            # Invalid or overlapping tracks must not supply alignment evidence.
            if not any(x["severity"]=="blocker" for x in problems+checks):
                parsed[(ep,lang)]=cues
    # Detect unexpected subtitle filenames without following directory symlinks.
    for directory in sorted(root.iterdir(),key=lambda p:p.name):
        if directory.is_symlink() or not directory.is_dir(): continue
        for path in sorted(directory.iterdir(),key=lambda p:p.name):
            if path.suffix.lower()==".srt" and path.relative_to(root).as_posix() not in expected:
                findings.append(issue("unexpected_track","warning",None,None,"Unexpected .srt in a first-level episode folder; review delivery inventory."))
    for ep in c["episodes"]:
        source=parsed.get((ep,c["source_language"]))
        for lang in c["languages"]:
            if lang==c["source_language"]: continue
            target=parsed.get((ep,lang))
            if target is not None and source is not None:
                findings.extend(evaluate_alignment(source,target,ep,lang,c))
            elif target is not None:
                findings.append(issue("alignment_not_checked","warning",ep,lang,"Source track is unavailable or structurally invalid."))
    grouped=Counter((x["episode"],x["language"],x["severity"]) for x in findings)
    for row in tracks:
        row["blockers"]=grouped[(row["episode"],row["language"],"blocker")]
        row["warnings"]=grouped[(row["episode"],row["language"],"warning")]
        row["status"]="HOLD" if row["blockers"] else "REVIEW" if row["warnings"] else "CHECKED"
    counts=Counter(x["severity"] for x in findings)
    findings.sort(key=lambda f:(0 if f["severity"]=="blocker" else 1,f["episode"] or "",f["language"] or "",f["start_ms"] if f["start_ms"] is not None else -1,f["code"]))
    return {"schema":"reelqc-report-1","series_id":c["series_id"],
            "source_language":c["source_language"],"expected_revision":c["expected_revision"],
            "status":"HOLD" if counts["blocker"] else "REVIEW" if counts["warning"] else "CHECKED",
            "summary":{"episodes":len(c["episodes"]),"languages":len(c["languages"]),
                       "expected_tracks":len(tracks),"present_tracks":sum(x["present"] for x in tracks),
                       "blockers":counts["blocker"],"warnings":counts["warning"]},
            "tracks":tracks,"findings":findings,
            "scope":"Structural and heuristic checks only. No media sync, semantic correctness, or provenance authentication. Receipt identity is operator supplied."}
