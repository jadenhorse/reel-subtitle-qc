"""Local, escaped, text-free QC reports."""
import csv
import json
from pathlib import Path
from html import escape

RULE_ZH = {
    "missing_track":"缺少字幕", "unreadable_track":"文件无法安全读取",
    "encoding":"编码不支持", "empty_file":"空字幕文件", "cue_limit":"超出条数限制",
    "malformed_cue":"字幕结构异常", "malformed_timing":"时间戳异常",
    "nonpositive_duration":"时长无效", "cue_numbering":"编号不连续",
    "no_valid_cues":"无有效字幕", "overlap":"字幕时间重叠",
    "out_of_order":"时间顺序错误", "past_episode_end":"超过剧集时长",
    "empty_cue":"字幕内容为空", "reading_speed":"阅读速度过快",
    "too_many_lines":"行数超限", "line_length":"单行长度超限",
    "source_coverage":"疑似覆盖不足", "glossary_review":"词表待核查",
    "receipt_hash_mismatch":"文件哈希不符", "revision_mismatch":"声明版本不符",
    "missing_receipt":"缺少交付清单记录", "unexpected_track":"非预期字幕",
    "alignment_not_checked":"未验证原文时间覆盖",
}


def show_time(ms):
    if ms is None: return "—"
    seconds,millis=divmod(ms,1000)
    minute,sec=divmod(seconds,60)
    hour,minute=divmod(minute,60)
    return f"{hour:02d}:{minute:02d}:{sec:02d}.{millis:03d}"


def html_report(r):
    def e(v): return escape(str(v if v is not None else "—"),quote=True)
    s=r["summary"]
    cards=[("交付状态 · Delivery",r["status"]),("字幕轨 · Tracks",f'{s["present_tracks"]}/{s["expected_tracks"]}'),
           ("阻断项 · Blockers",s["blockers"]),("复核项 · Warnings",s["warnings"])]
    cards_html="".join(f'<div class="card"><span>{e(a)}</span><strong>{e(b)}</strong></div>' for a,b in cards)
    tracks="".join(f'<tr><td>{e(t["episode"])}</td><td>{e(t["language"])}</td><td>{e(t["revision"])}</td><td>{e(t["cue_count"])}</td><td>{e(t["blockers"])}</td><td>{e(t["warnings"])}</td><td><b class="{e(t["status"].lower())}">{e(t["status"])}</b></td></tr>' for t in r["tracks"])
    rows="".join(f'<tr class="finding" data-severity="{e(x["severity"])}"><td><b class="{e(x["severity"])}">{e(x["severity"])}</b></td><td>{e(x["episode"])}</td><td>{e(x["language"])}</td><td>{e(show_time(x["start_ms"]))}</td><td>{e(RULE_ZH.get(x["code"],x["code"]))}<br><small>{e(x["code"])}</small></td><td>{e(x["detail"])}</td></tr>' for x in r["findings"])
    demo_badge="  ·  SYNTHETIC DEMO / 合成样例" if r["scope"].startswith("SYNTHETIC DEMO") else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light"><title>Reel Subtitle QC · {e(r["series_id"])}</title>
<style>
:root{{--ink:#162435;--muted:#66768b;--line:#dbe4ee;--accent:#145dba}}*{{box-sizing:border-box}}body{{margin:0;background:#f5f8fc;color:var(--ink);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}main{{max-width:1150px;margin:auto;padding:35px 20px 60px}}header{{display:flex;align-items:center;justify-content:space-between;gap:20px;flex-wrap:wrap}}.brand{{letter-spacing:.12em;color:var(--accent);font-size:12px;font-weight:700}}h1{{margin:8px 0 0;font-size:32px;letter-spacing:-.04em}}p{{color:var(--muted);margin:8px 0}}.badge{{background:#fff;border:1px solid var(--line);border-radius:999px;padding:8px 15px;font-size:13px}}.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:14px;margin:25px 0}}.card,section{{background:#fff;border:1px solid var(--line);border-radius:14px;padding:18px}}.card span{{color:var(--muted)}}.card strong{{display:block;font-size:30px;margin-top:7px;letter-spacing:-.025em}}section{{margin:17px 0;overflow:auto}}h2{{font-size:20px;margin:0 0 12px}}table{{border-collapse:collapse;width:100%;min-width:690px}}th,td{{padding:12px 9px;border-bottom:1px solid #edf0f6;text-align:left;vertical-align:top}}th{{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.04em}}tr:last-child td{{border-bottom:0}}.hold,.blocker{{color:#a0293b}}.review,.warning{{color:#975607}}.checked{{color:#13714e}}.toolbar{{display:flex;gap:10px;align-items:center;margin:0 0 14px;flex-wrap:wrap}}input,select{{background:white;border:1px solid var(--line);font:inherit;border-radius:8px;padding:8px 10px}}input{{min-width:190px}}footer{{font-size:13px;color:var(--muted)}}[hidden]{{display:none!important}}
</style></head><body><main>
<header><div><div class="brand">REEL QC / DELIVERY REVIEW</div><h1>字幕交付验收 · Subtitle Delivery</h1><p>{e(r["series_id"])} · {e(r["expected_revision"])} · {e(s["episodes"])} episodes / {e(s["languages"])} languages</p></div><div class="badge">离线 · 不含字幕原文{demo_badge}</div></header>
<div class="cards">{cards_html}</div>
<section><h2>交付矩阵 / Delivery matrix</h2><p>CHECKED = 现有检查未发现问题，不等于翻译验收。 / Not a human translation approval.</p>
<table><thead><tr><th>集数 / Episode</th><th>语种 / Language</th><th>版本 / Revision</th><th>条数 / Cues</th><th>阻断 / Blockers</th><th>复核 / Warnings</th><th>结果 / Result</th></tr></thead><tbody>{tracks}</tbody></table></section>
<section><h2>问题清单 / Findings</h2><div class="toolbar"><label>严重程度 / Severity <select id="severity"><option value="">全部 / All</option><option value="blocker">阻断 / Blockers</option><option value="warning">复核 / Warnings</option></select></label><label>搜索 / Find <input id="search" placeholder="Episode, locale, rule"></label><span id="count">{len(r["findings"])} items</span></div>
<table><thead><tr><th>严重度 / Severity</th><th>集数 / Episode</th><th>语种 / Language</th><th>时间 / Time</th><th>规则 / Issue</th><th>详情 / Detail</th></tr></thead><tbody>{rows}</tbody></table></section>
<footer>{e(r["scope"])} · Reports may still contain sensitive project identifiers and file hashes. Review before sharing.</footer></main>
<script>
const filter=()=>{{let s=document.getElementById('severity').value,q=document.getElementById('search').value.toLowerCase(),n=0;for(const row of document.querySelectorAll('.finding')){{row.hidden=Boolean((s && row.dataset.severity!==s)||(q && !row.textContent.toLowerCase().includes(q)));if(!row.hidden)n++}}document.getElementById('count').textContent=n+' items'}};
document.getElementById('severity').addEventListener('change',filter);document.getElementById('search').addEventListener('input',filter);
</script></body></html>"""


def spreadsheet_safe(value):
    if isinstance(value,str) and value.lstrip().startswith(("=","+","-","@","\t","\r")):
        return "'"+value
    return value


def write_reports(report,out):
    out=Path(out)
    out.mkdir(parents=True,exist_ok=False)
    with (out/"report.json").open("x",encoding="utf-8") as f:
        json.dump(report,f,ensure_ascii=False,indent=2,allow_nan=False);f.write("\n")
    (out/"report.html").write_text(html_report(report),encoding="utf-8")
    fields=["severity","episode","language","cue","start_ms","code","detail"]
    with (out/"findings.csv").open("x",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=fields,lineterminator="\n");writer.writeheader()
        for row in report["findings"]:
            writer.writerow({k:spreadsheet_safe(row[k]) for k in fields})
