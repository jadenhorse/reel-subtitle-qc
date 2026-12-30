"""Evidence-first short-drama theme exploration. No hit-rate prediction."""
from __future__ import annotations

import csv
import io
import math
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from itertools import combinations
from urllib.parse import urlsplit
from .core import QCError, parse_srt, count_chars, visible, local_checks
from .semantic import cosine

FIELDS = ("observed_date","platform","market","list_name","rank_kind","tag_basis",
          "title_id","title","position","tags","display_counter","source_url","tag_source_url")
MAX_ROWS = 2000
MAX_CSV = 1_000_000
MAX_SCRIPT = 250_000
MAX_UNITS = 10000

# Explicit, reviewable normalization. Platform tags and analyst tags are kept in separate cohorts.
ALIASES = {
    "revenge":"复仇逆袭","comeback":"复仇逆袭","underdog rise":"复仇逆袭","counterattack":"复仇逆袭",
    "secret identity":"隐藏身份","concealed identity":"隐藏身份","hidden identity":"隐藏身份","undercover":"隐藏身份",
    "ceo":"富豪 / 总裁","billionaire":"富豪 / 总裁","wealthy":"富豪 / 总裁",
    "romance":"爱情","sweet love":"爱情","true love":"爱情","soulmate":"爱情","destiny":"命运 / 宿命",
    "family":"家庭关系","strong female lead":"女性主角 / 成长","independent woman":"女性主角 / 成长",
    "fantasy":"奇幻","werewolf":"狼人奇幻","werewolves":"狼人奇幻","mafia":"黑帮题材",
    "contract marriage":"契约婚姻 / 假关系","contract relationship":"契约婚姻 / 假关系","marriage before love":"契约婚姻 / 假关系",
    "enemies to lovers":"欢喜冤家","forbidden love":"禁忌爱情","lgbtq romance":"多元爱情",
    "sports":"运动题材","action":"动作","betrayal":"背叛关系","love triangle":"背叛关系",
    "rebirth":"穿越 / 重生","time travel":"穿越 / 重生","mystery":"悬疑惊悚","second chance":"破镜重圆",
    "comedy":"喜剧","urban":"都市","爱情":"爱情","隐藏身份":"隐藏身份","复仇":"复仇逆袭",
    "复仇逆袭":"复仇逆袭","家庭冲突":"家庭关系","家庭关系":"家庭关系","霸总":"富豪 / 总裁",
    "富豪 / 总裁":"富豪 / 总裁","霸总 / 富豪爱情":"富豪 / 总裁","女性成长":"女性主角 / 成长","女性主角 / 成长":"女性主角 / 成长","奇幻":"奇幻","狼人奇幻":"狼人奇幻",
    "暗黑 / 黑帮爱情":"黑帮题材","黑帮题材":"黑帮题材","契约婚姻":"契约婚姻 / 假关系","契约婚姻 / 假关系":"契约婚姻 / 假关系",
    "背叛关系":"背叛关系","穿越 / 重生":"穿越 / 重生","悬疑惊悚":"悬疑惊悚","破镜重圆":"破镜重圆",
    "运动题材":"运动题材","喜剧":"喜剧","都市":"都市","多元爱情":"多元爱情",
}
GENRES = {
    "隐藏身份":"A character conceals their real identity, inheritance, wealth, authority or profession before a dramatic revelation.",
    "复仇逆袭":"A betrayed or underestimated protagonist seeks justice, rises in status, and confronts those who harmed them.",
    "家庭关系":"Marriage, parents, children and relatives face family pressure, abandonment, loyalty and interpersonal conflict.",
    "富豪 / 总裁":"A wealthy executive, billionaire or influential boss has power, status, money and relationships across social classes.",
    "爱情":"Two characters struggle with trust, affection, emotional intimacy, romantic misunderstandings and reconciliation.",
    "女性主角 / 成长":"A woman leads the story, reclaims her independence, makes her own decisions and refuses unfair treatment.",
    "奇幻":"Magic, supernatural abilities, dragons, mystical kingdoms and prophecies shape the characters' conflict.",
    "狼人奇幻":"Werewolf packs, alpha leaders, mates, supernatural identity and pack rivalry drive a fantasy romance.",
    "黑帮题材":"Crime families, dangerous rivals, power struggles and divided allegiances shape the characters relationships.",
    "契约婚姻 / 假关系":"A fake engagement, contract marriage or pretend relationship becomes an authentic romance.",
    "背叛关系":"An affair, infidelity, deceit, broken trust or a competing lover creates a relationship crisis.",
    "穿越 / 重生":"Time travel, rebirth or a second life allows a character to alter previous decisions and their future.",
    "悬疑惊悚":"A mystery, a hidden secret, a suspicious clue or unexpected danger requires investigation.",
    "破镜重圆":"Separated former lovers confront their past and get a second chance at rebuilding their relationship.",
    "运动题材":"Competitive sports, athletes, training, teammates, rivals and sporting events drive the story.",
    "喜剧":"Humorous situations, playful misunderstandings, amusing dialogue and unexpected comic contrasts.",
    "多元爱情":"A love story centers on LGBTQ+ relationships or other diverse identities and experiences.",
}
SIGNALS = {
    "conflict": ("冲突线索",("背叛","离婚","解雇","逼迫","威胁","拒绝","陷害","羞辱","滚出去","不同意","杀了",
                              "betray","divorce","fired","fire you","threat","refuse","leave me","get out","cheat","humiliate","accuse")),
    "reveal": ("反转 / 揭晓线索",("竟然","没想到","原来","真相","真实身份","其实","继承人","冒名","揭穿","复仇","重生",
                                "actually","truth","real identity","secret identity","heir","heiress","revealed","revenge","reborn","turns out")),
    "suspense": ("悬念线索",("为什么","是谁","到底","秘密","等等","来不及","证据","消失","失踪","最后机会","？","?",
                            "why","who","secret","evidence","missing","wait","last chance","what if","don't tell")),
    "emotion": ("情绪 / 关系线索",("爱你","恨你","后悔","原谅","结婚","丈夫","妻子","妈妈","爸爸","孩子","女儿","儿子","前任",
                                  "love","hate","regret","forgive","marry","husband","wife","mother","father","child","daughter","son","ex")),
}
ROLES = {
    "家庭关系":("丈夫","妻子","妈妈","爸爸","母亲","父亲","女儿","儿子","孩子","婚姻","husband","wife","mother","father","daughter","son","child","marriage"),
    "情感关系":("前任","恋人","未婚夫","爱人","第三者","boyfriend","girlfriend","fiance","lover","ex","affair"),
    "职场权力":("总裁","董事长","老板","上司","下属","助理","经理","继承人","ceo","boss","manager","assistant","employee","heir"),
    "对立关系":("敌人","对手","竞争","仇人","陷害","rival","enemy","opponent","betray"),
}


def norm(text):
    return " ".join(unicodedata.normalize("NFKC",text).casefold().split())


def canonical(tag):
    key=norm(tag)
    return ALIASES.get(key, key or "")


def safe_url(value):
    if not value: return ""
    try:
        p=urlsplit(value)
        if p.scheme!="https" or not p.hostname or p.username is not None or p.password is not None or len(value)>600:
            raise QCError("Source URL must be HTTPS without embedded credentials.")
    except ValueError as exc:
        raise QCError("Invalid source URL.") from exc
    return value


def csv_bytes(rows):
    out=io.StringIO(newline="")
    writer=csv.DictWriter(out,fieldnames=FIELDS,lineterminator="\n")
    writer.writeheader();writer.writerows(rows)
    return out.getvalue().encode("utf-8")


def parse_csv(raw):
    if not isinstance(raw,bytes) or not 1 <= len(raw) <= MAX_CSV: raise QCError("CSV must be 1 byte to 1 MB.")
    try:
        reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True)
        if tuple(reader.fieldnames or ())!=FIELDS: raise QCError("CSV template columns are required in the exact order.")
        rows=[]
        for row in reader:
            if len(rows)>=MAX_ROWS or None in row or any(not isinstance(x,str) for x in row.values()):
                raise QCError("Invalid CSV row or row limit exceeded.")
            rows.append(row)
        if not rows: raise QCError("No market observations in CSV.")
        return validate_rows(rows)
    except (UnicodeError,csv.Error) as exc:
        raise QCError("Use a valid UTF-8 CSV.") from exc


def validate_rows(rows):
    if not isinstance(rows,list) or not 1 <= len(rows) <= MAX_ROWS: raise QCError("Expected 1–2000 market observations.")
    seen=set(); positions=set(); result=[]
    for raw in rows:
        if not isinstance(raw,dict) or set(raw)!=set(FIELDS) or any(not isinstance(v,str) or len(v)>600 for v in raw.values()):
            raise QCError("Invalid market row fields or field size.")
        r={k:v.strip() for k,v in raw.items()}
        if any(not r[k] for k in ("observed_date","platform","market","list_name","title_id","title","position")):
            raise QCError("Date, platform, market, list, title ID, title and position are required.")
        try:
            if date.fromisoformat(r["observed_date"]).isoformat()!=r["observed_date"]: raise ValueError()
        except ValueError as exc: raise QCError("Observed date must be YYYY-MM-DD.") from exc
        if r["rank_kind"] not in ("display_order","ranked_display") or r["tag_basis"] not in ("platform","analyst","user"):
            raise QCError("Invalid rank_kind or tag_basis.")
        if not re.fullmatch(r"[1-9]\d{0,4}",r["position"]): raise QCError("Position must be a positive integer.")
        if any(ord(c)<32 or ord(c)==127 for v in r.values() for c in v): raise QCError("Control characters are not accepted.")
        for field in ("source_url","tag_source_url"): safe_url(r[field])
        tags=[x.strip() for x in r["tags"].split("|") if x.strip()]
        if len(tags)>20 or any(len(x)>80 for x in tags): raise QCError("Too many or overlong tags.")
        r["tags"]="|".join(tags)
        key=cohort_key(r)
        ident=key+(norm(r["title_id"]),)
        slot=key+(int(r["position"]),)
        if ident in seen: raise QCError("Duplicate title ID in a cohort.")
        if slot in positions: raise QCError("Duplicate display position in a cohort.")
        seen.add(ident);positions.add(slot);result.append(r)
    return result


def cohort_key(row):
    return tuple(row[k] for k in ("platform","market","list_name","rank_kind","tag_basis","observed_date"))


def build_cohort(key,rows):
    platform,market,list_name,rank_kind,tag_basis,observed_date=key
    ordered=sorted(rows,key=lambda x:int(x["position"]))
    n=len(ordered); counts=Counter(); pairs=Counter();records=[];tagged=0
    for r in ordered:
        tags=sorted(set(canonical(t) for t in r["tags"].split("|") if t.strip()))
        if tags: tagged+=1
        counts.update(tags);pairs.update(combinations(tags,2))
        records.append({"title_id":r["title_id"],"title":r["title"],"position":int(r["position"]),
                        "raw_tags":r["tags"].split("|") if r["tags"] else [],"tags":tags,
                        "display_counter":r["display_counter"],"source_url":r["source_url"],"tag_source_url":r["tag_source_url"]})
    def values(counts):return [{"tag":k,"count":v,"share":round(v/n*100,1)} for k,v in sorted(counts.items(),key=lambda y:(-y[1],y[0]))]
    combos=[{"tags":list(k),"count":v,"share":round(v/n*100,1)} for k,v in sorted(pairs.items(),key=lambda y:(-y[1],y[0]))]
    return {"id":"|".join(key),"platform":platform,"market":market,"list_name":list_name,"rank_kind":rank_kind,
            "tag_basis":tag_basis,"observed_date":observed_date,"sample_size":n,"tagged_titles":tagged,
            "themes":values(counts),"combinations":combos,"titles":records,
            "source_urls":sorted(set(x["source_url"] for x in records if x["source_url"])),
            "scope":"Selected display sample only. Multi-label shares need not sum to 100%. Not population demand, revenue or release hit rate."}


def compare_cohorts(old,new):
    fields=("platform","market","list_name","rank_kind","tag_basis")
    if any(old[k]!=new[k] for k in fields): return {"comparable":False,"reason":"平台、地区、榜单或标签口径不同。"}
    if old["observed_date"]>=new["observed_date"]: return {"comparable":False,"reason":"需要先后两个不同观察日期。"}
    if old["sample_size"]!=new["sample_size"] or old["sample_size"]!=old["tagged_titles"] or new["sample_size"]!=new["tagged_titles"]:
        return {"comparable":False,"reason":"样本规模或标签覆盖不一致，无法可靠计算榜单占比变化。"}
    if sorted(x["position"] for x in old["titles"])!=sorted(x["position"] for x in new["titles"]):
        return {"comparable":False,"reason":"观察到的榜单位置区间不一致。"}
    a={x["tag"]:x["count"] for x in old["themes"]};b={x["tag"]:x["count"] for x in new["themes"]}
    n=new["sample_size"]
    deltas=[{"tag":k,"old_count":a.get(k,0),"new_count":b.get(k,0),"delta_pp":round((b.get(k,0)-a.get(k,0))/n*100,1)} for k in a.keys()|b.keys()]
    deltas.sort(key=lambda x:(-abs(x["delta_pp"]),x["tag"]))
    return {"comparable":True,"old_date":old["observed_date"],"new_date":new["observed_date"],
            "deltas":deltas,"common_titles":len({x["title_id"] for x in old["titles"]}&{x["title_id"] for x in new["titles"]}),
            "scope":"Same-size selected-list share change only; not market growth or causal effect."}


def radar_report(rows):
    rows=validate_rows(rows)
    grouped=defaultdict(list)
    for r in rows: grouped[cohort_key(r)].append(r)
    cohorts=[build_cohort(k,v) for k,v in sorted(grouped.items())]
    for c in cohorts:
        earlier=[old for old in cohorts if all(old[k]==c[k] for k in ("platform","market","list_name","rank_kind","tag_basis")) and old["observed_date"]<c["observed_date"]]
        c["comparison"]=compare_cohorts(max(earlier,key=lambda x:x["observed_date"]),c) if earlier else {"comparable":False,"reason":"仅有一个同口径日期；尚不能计算趋势。"}
    return {"schema":"reelqc-radar-1","observations":len(rows),"cohorts":cohorts,
            "scope":"Original fictional example or user-uploaded snapshot. Not live rankings, no hit probability, no comparable views across platforms."}


def match_terms(text,terms):
    value=norm(text)
    result=[];seen=set()
    for t in terms:
        n=norm(t)
        if n in seen: continue
        seen.add(n)
        if n.isascii() and any(ch.isalnum() for ch in n):
            found=re.search(r"(?<!\w)"+re.escape(n)+r"(?!\w)",value) is not None
        else: found=n in value
        if found: result.append(t)
    return result


def script_units(text,kind):
    if not isinstance(text,str) or not 1<=len(text.encode("utf-8"))<=MAX_SCRIPT:
        raise QCError("Script or SRT must be nonempty and at most 250 KB.")
    if kind=="srt":
        cues,findings=parse_srt(text.encode("utf-8"),"script","source")
        checks=local_checks(cues,"script","source",{"max_cps":100,"max_lines":10,"max_line_chars":500},None)
        if not cues or any(x["severity"]=="blocker" for x in findings+checks):
            raise QCError("SRT has malformed or overlapping cues. Repair timing in single-batch QC first.")
        units=[{"unit":q.number,"start_ms":q.start,"end_ms":q.end,"text":visible(q.text)} for q in cues if count_chars(q.text)]
        mode="timed"
    elif kind=="text":
        lines=[x.strip() for x in text.splitlines() if x.strip()]
        if len(lines)==1:
            lines=[x.strip() for x in re.split(r"(?<=[。！？.!?])\s*|；",lines[0]) if x.strip()]
        units=[{"unit":i+1,"start_ms":None,"end_ms":None,"text":x} for i,x in enumerate(lines) if count_chars(x)]
        mode="untimed"
    else: raise QCError("Choose text or srt format explicitly.")
    if not units or len(units)>MAX_UNITS: raise QCError("No readable units or too many script units.")
    return units,mode


def features(units,mode):
    opening=[u for u in units if u["start_ms"]<10000] if mode=="timed" else units[:3]
    end_limit=max(u["end_ms"] for u in units)-10000 if mode=="timed" else None
    ending=[u for u in units if u["end_ms"]>end_limit] if mode=="timed" else units[-3:]
    opening_ids={id(u) for u in opening};ending_ids={id(u) for u in ending}
    result=[];evidence=[];roles=[]
    for key,(name,terms) in SIGNALS.items():
        count=0;op=0;end=0
        for u in units:
            hits=match_terms(u["text"],terms)
            if hits:
                count+=1;op+=id(u) in opening_ids;end+=id(u) in ending_ids
                if len(evidence)<200:
                    evidence.append({"signal":key,"label":name,"unit":u["unit"],"start_ms":u["start_ms"],
                                     "matches":hits,"opening":id(u) in opening_ids,"ending":id(u) in ending_ids})
        result.append({"signal":key,"label":name,"units":count,"opening_units":op,
                       "ending_units":end,"per_10_units":round(10*count/len(units),2)})
    for label,terms in ROLES.items():
        hits=Counter(term for u in units for term in match_terms(u["text"],terms))
        if hits: roles.append({"category":label,"units":sum(bool(match_terms(u["text"],terms)) for u in units),
                               "matched_terms":sorted(hits)})
    evidence.sort(key=lambda x:(x["unit"],x["signal"]))
    return result,evidence,roles,len(opening),len(ending)


def model_candidates(units,engine):
    # Equal-spaced sample of up to 24 textual units. Similarities are illustrative hypotheses.
    n=len(units);indices=sorted({round(i*(n-1)/max(1,min(n,24)-1)) for i in range(min(n,24))})
    sample=[]
    for i in indices:
        t=" ".join(units[i]["text"].split())
        # Do not silently truncate content. Very long lines are skipped and disclosed.
        if 3<=count_chars(t) and len(t)<=160: sample.append((units[i]["unit"],t))
    if not sample: return {"status":"unscored","sampled_units":0,"selected_units":len(indices),"candidates":[],"reason":"没有合适的短文本窗口。"}
    names=list(GENRES)
    vec=engine.encode([x[1] for x in sample]+[GENRES[name] for name in names])
    if len(vec)!=len(sample)+len(names): raise QCError("Unexpected embedding count.")
    values=[]
    for i,name in enumerate(names):
        anchor=vec[len(sample)+i]
        if anchor is None: continue
        scores=[(cosine(v,anchor),sample[j][0]) for j,v in enumerate(vec[:len(sample)]) if v is not None]
        if not scores: continue
        best,unit=max(scores,key=lambda x:(x[0],-x[1]))
        avg=sum(x[0] for x in scores)/len(scores)
        values.append({"tag":name,"max_similarity":round(best,4),"mean_similarity":round(avg,4),"best_unit":unit,
                       "scored_units":len(scores)})
    values.sort(key=lambda x:(-x["mean_similarity"],-x["max_similarity"],x["tag"]))
    return {"status":"scored" if values else "unscored","model":engine.name,"sampled_units":len(sample),
            "selected_units":len(indices),"candidates":values[:5],
            "scope":"Similarity to invented genre descriptions, not probability or confirmed genre. Human review required; mean cosine is an exploratory ordering only."}


def analyze_script(text,kind,engine=None):
    units,mode=script_units(text,kind)
    signals,evidence,roles,opening,ending=features(units,mode)
    model={"status":"not_requested","candidates":[]}
    if engine is not None: model=model_candidates(units,engine)
    by={r["signal"]:r for r in signals}
    suggestions=[]
    if not opening:
        suggestions.append("开头没有时间内字幕线索；核对真实首屏及对白，不据此判定开场弱。")
    elif not (by["conflict"]["opening_units"] or by["reveal"]["opening_units"]):
        suggestions.append("开头未命中冲突或揭晓关键词；用同一题材制作一个明确目标或矛盾的对照开场。")
    else:
        suggestions.append("开头已命中冲突或揭晓线索；用两版开场做等预算测试，不把关键词当作留存。")
    if not by["suspense"]["ending_units"] and not by["reveal"]["ending_units"]:
        suggestions.append("结尾未命中悬念或揭晓线索；人工检查是否有未完成的叙事问题，尝试对照结尾。")
    else:
        suggestions.append("结尾存在悬念或揭晓线索；人工确认反转是否铺垫合理、是否推动下一集。")
    suggestions.append("选题验证须收集曝光、独立观看、首集留存、付费转化、成本；没有这些数据不输出爆款概率。")
    total_evidence=sum(x["units"] for x in signals)
    return {"schema":"reelqc-script-signals-1","input_sha256":__import__("hashlib").sha256(text.encode()).hexdigest(),
            "mode":mode,"units":len(units),"opening_label":"前10秒字幕线索" if mode=="timed" else "前3个文本单元（无时间）",
            "ending_label":"最后10秒字幕线索" if mode=="timed" else "最后3个文本单元（无时间）",
            "opening_units":opening,"ending_units":ending,
            "signals":signals,"role_mentions":roles,"evidence":evidence,
            "evidence_omitted":total_evidence-len(evidence),"model":model,"suggestions":suggestions,
            "scope":"Heuristic keyword markers, not verified plot twists, characters/relationship graph, acting, visual hook, or outcome. No original dialogue in results."}
