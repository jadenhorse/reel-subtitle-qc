"""Offline radar workbench using synthetic examples and authorized user input."""
from .core import QCError
from .radar import FIELDS, parse_csv, radar_report, analyze_script
from .radar_data import survey_data, synthetic_history_rows
from .demo import srt

# Original fictional sample, never represented as a released drama.
DEMO_SRT=srt([
    (0,2000,"你被解雇了，今晚必须离开公司。"),
    (2000,4500,"你以为我只是助理？其实我是这家公司的继承人。"),
    (4500,8000,"总裁，这份董事会决议为什么有你的签名？"),
    (8000,11000,"三年前，爸爸失踪前把证据交给了我。"),
    (12000,15000,"我不会原谅你的背叛。"),
    (16000,19000,"她想离婚，但丈夫拿出了一封信。"),
    (20000,23000,"别打开这封信，有人一直在监视我们。"),
    (24000,27000,"等等，真正的继承人到底是谁？"),
])


DEMO_SRT_EN=srt([
    (0,2000,"You are fired. Leave tonight."),
    (2000,4500,"I am not just an assistant. I am the heir."),
    (4500,8000,"CEO, why did you sign this document?"),
    (8000,11000,"My father gave me the evidence before he went missing."),
    (12000,15000,"I will never forgive your betrayal."),
    (16000,19000,"She wants a divorce, but her husband has a letter."),
    (20000,23000,"Do not open it. Someone knows the secret."),
    (24000,27000,"Wait. Who is the real heir?"),
])


def market_bundle(csv_text=None, synthetic_history=False):
    if synthetic_history or csv_text is None:
        rows=synthetic_history_rows();origin="synthetic_history"
    else:
        if not isinstance(csv_text,str): raise QCError("Expected CSV text.")
        rows=parse_csv(csv_text.encode("utf-8"));origin="user_csv"
    if origin=="synthetic_history": refs=[{"name":"虚构两期示例（非真实市场）","url":"","note":"仅演示同口径占比变化算法；不作为题材建议。"}]
    else: refs=[{"name":"用户导入快照","url":"","note":"数据来自用户 CSV；逐条来源见榜单表。未独立核验。"}]
    return {**radar_report(rows),"origin":origin,"surveys":survey_data(),"sources":refs,
            "csv_fields":list(FIELDS),"demo_script":DEMO_SRT,"demo_script_en":DEMO_SRT_EN}


def handle_radar(server,route,payload):
    if route=="/radar-market":
        if set(payload)=={"synthetic_history"} and payload["synthetic_history"] is True:
            return market_bundle(synthetic_history=True)
        if set(payload) not in (set(),{"csv"}) or ("csv" in payload and not isinstance(payload["csv"],str)): raise QCError("Invalid market request.")
        return market_bundle(payload["csv"] if "csv" in payload else None)
    if route!="/radar-script" or set(payload)!={"text","kind","use_model"} or type(payload["use_model"]) is not bool:
        raise QCError("Invalid script request.")
    report=analyze_script(payload["text"],payload["kind"])
    if payload["use_model"]:
        try:
            report=analyze_script(payload["text"],payload["kind"],server.get_semantic_engine())
        except (QCError,RuntimeError,OSError,ValueError):
            report["model"]={"status":"unavailable","candidates":[],
                             "reason":"本地 MiniLM 未安装或推理失败；规则结果仍可使用，没有模拟分数。"}
    return report


PAGE=r"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ReelQC · 爆款选题雷达</title><style>
.radar-title{margin-bottom:11px}.rq-route-radar .rq-top{margin-bottom:18px}.rq-route-radar #status.success{display:none}.rq-route-radar #market .cards{padding:9px 0;margin:12px 0 17px}.rq-route-radar #market .cards .card{padding:5px 10px}.rq-route-radar #market .cards .card strong{font-size:28px}.radar-tabs{display:flex;gap:8px;margin:4px 0 15px;border-bottom:1px solid var(--line)}.radar-tabs button{border:0;border-bottom:2px solid transparent;border-radius:0;padding:10px 18px 13px;color:var(--muted);font-size:15px;min-height:40px;font-weight:650}.radar-tabs button.active{color:var(--accent);border-bottom-color:var(--accent);background:transparent}.radar-toolbar{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin:8px 0 9px}.radar-toolbar label{min-width:0;display:flex;flex-direction:row;align-items:center;gap:8px;font-size:13px}.radar-toolbar label select{margin-top:0}.radar-toolbar select{min-width:240px;max-width:100%;height:39px}.radar-action{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.radar-import{position:relative;display:inline-flex;align-items:center;gap:8px;border:1px solid var(--border);border-radius:7px;min-height:39px;padding:9px 14px;color:var(--ink);cursor:pointer;font-size:14px;font-weight:650;overflow:hidden}.radar-import input{position:absolute;inset:0;opacity:0;width:100%;height:100%;cursor:pointer;margin:0}.radar-toolbar .radar-import{min-width:0;width:auto;display:inline-flex;flex-direction:row;gap:8px;align-items:center}.radar-import:focus-within{outline:2px solid var(--accent);outline-offset:2px}
.radar-hint{color:var(--muted);font-size:13px;margin:4px 0 14px}.radar-split{display:grid;grid-template-columns:1.15fr .85fr;gap:16px;margin:12px 0;min-width:0}.radar-split>section{min-width:0;margin:0;padding:15px 17px}.radar-split h2{font-size:20px;display:flex;justify-content:space-between;align-items:baseline;gap:9px;margin-bottom:11px}.radar-split h2 small{font-weight:400;letter-spacing:0}
.radar-bars{display:flex;flex-direction:column;gap:8px}.radar-bar{display:grid;grid-template-columns:minmax(112px,140px) 1fr 103px;align-items:center;gap:10px;min-width:0;font-size:13px}.radar-bar .label{color:#d7deea;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.radar-track{background:#252c39;height:8px;border-radius:8px;overflow:hidden}.radar-fill{height:100%;border-radius:8px;background:var(--accent)}.radar-fill.lb{background:repeating-linear-gradient(90deg,#a7a0ff 0 5px,#6d68a6 5px 8px)}.radar-bar .value{text-align:right;font-variant-numeric:tabular-nums;font-weight:650;color:var(--ink);white-space:nowrap}.radar-pair{display:flex;gap:8px;justify-content:space-between;align-items:center;border-bottom:1px solid var(--line);padding:7px 0;font-size:13px}.radar-pair:first-child{padding-top:0}.radar-pair:last-child{border:0}.radar-pair b{font-weight:660}.radar-chip{display:inline-block;border:1px solid #444b63;border-radius:5px;background:#22283a;color:#d2d8ff;padding:3px 7px;font-size:12px;line-height:1.3;margin:2px 4px 2px 0}.radar-more{border:0;min-height:28px;padding:5px 0;color:var(--accent);font-size:12px;background:transparent}.radar-callout{border-left:3px solid var(--accent);background:#1b2230;padding:11px 14px;border-radius:0 7px 7px 0;color:var(--muted);font-size:13px;line-height:1.65;margin-top:10px}
.radar-compare{border:1px solid var(--line);border-radius:9px;background:var(--surface);padding:13px 16px;margin:13px 0}.radar-compare summary{cursor:pointer;font-weight:650;color:var(--ink)}.radar-compare .scroll{max-height:260px}.radar-compare table{min-width:420px}.radar-compare .radar-toolbar{margin:13px 0 8px}.radar-compare .radar-hint{margin:9px 0 0}.radar-table-section{background:transparent;border:0;padding:0;margin:23px 0}.radar-table-section h2{margin:0 0 11px}.radar-table-section table{min-width:740px}.radar-table-section .scroll{max-height:360px}.radar-table-section a{color:#d6d7ff;text-decoration:none}.radar-table-section a:hover{text-decoration:underline}.radar-source{border-top:1px solid var(--line);margin:20px 0 0;padding:16px 0}.radar-source p{font-size:13px;margin:7px 0}.radar-source a{color:var(--accent);text-decoration:none}.radar-source a:hover{text-decoration:underline}
.radar-script{display:grid;grid-template-columns:1fr 1fr;gap:16px}.radar-script>section{min-width:0;margin:0}.radar-script textarea{width:100%;min-height:245px;max-height:620px;resize:vertical;font-size:13px;line-height:1.6;font-family:ui-monospace,monospace;margin:8px 0 0}.radar-script label{font-size:13px}.radar-forms{display:flex;flex-wrap:wrap;gap:9px;align-items:center}.radar-forms select{max-width:180px;margin:0}.radar-check{display:flex;gap:7px;align-items:center}.radar-check input{width:16px;height:16px;min-height:0;accent-color:var(--accent)}.radar-note{color:var(--muted);font-size:13px}.radar-script.has-result textarea{min-height:180px;max-height:360px}.radar-result-empty{color:var(--faint);text-align:center;min-height:310px;display:grid;place-content:center}.radar-script-card{background:var(--surface);border:1px solid var(--line);border-radius:9px;padding:18px}.radar-eyeline{font-size:13px;color:var(--muted);margin:8px 0}.radar-badges{display:flex;flex-wrap:wrap;gap:6px}.radar-script table{min-width:470px}.radar-evidence{font-size:12px;color:var(--muted)}.radar-sugs{margin:13px 0 0;padding:0;list-style:none;display:grid;gap:8px}.radar-sugs li{background:#1b2230;border:1px solid #303a4c;border-radius:7px;padding:10px 12px;color:#d5dbea;font-size:13px}.radar-error{color:var(--hold);font-size:13px}.radar-model{font-size:13px;color:var(--muted);margin:8px 0}.radar-footer{border-top:1px solid var(--line);padding:13px 0;margin-top:20px;color:var(--muted);font-size:12px}
@media(max-width:1100px){.radar-split,.radar-script{grid-template-columns:1fr}.radar-toolbar label{min-width:0;width:100%;flex-direction:column;align-items:flex-start}.radar-toolbar select{width:100%}}
@media(max-width:760px){.radar-tabs{gap:0;overflow:auto}.radar-tabs button{font-size:12px;padding:9px 12px}.radar-split>section,.radar-script>section{padding:13px}.radar-bar{grid-template-columns:minmax(82px,106px) 1fr 94px;font-size:12px;gap:7px}.radar-script textarea{min-height:220px}.radar-action button,.radar-import{font-size:12px;padding:8px}.radar-table-section .scroll{max-width:100%;position:relative}.radar-toolbar label{width:100%}.radar-toolbar select{width:100%}}
</style></head><body><main>
<div class="rq-title radar-title"><div><h1>爆款选题雷达</h1><p>内置原创虚构数据；导入已获授权的榜单 CSV，建立可验证的选题假设。</p></div><div class="rq-btns"><button class="rq-btn outline" id="resetMarket">__ICON_FOLDER__ 虚构示例</button><button class="rq-btn" id="exportRadar">__ICON_DOWNLOAD__ 导出分析</button></div></div>
<div class="radar-tabs" role="group" aria-label="选题分析工作区"><button class="active" data-tab="market" aria-pressed="true">榜单观察</button><button data-tab="survey" aria-pressed="false">区域偏好</button><button data-tab="script" aria-pressed="false">剧本分析</button></div>
<div id="status" role="status" hidden></div>
<div id="market">
<div class="cards"><div class="card"><span>观察记录</span><strong id="countTitles">—</strong></div><div class="card"><span>独立快照</span><strong id="countCohorts">—</strong></div><div class="card"><span>平台</span><strong id="countPlatforms">—</strong></div><div class="card"><span>趋势可比样本</span><strong id="countTrends">—</strong></div></div>
<div class="radar-toolbar"><label>选择榜单快照<select id="cohort" aria-label="榜单快照"></select></label><div class="radar-action"><button id="historyDemo">两期趋势演示</button><button id="csvTemplate">__ICON_DOWNLOAD__ CSV 模板</button><label class="radar-import">__ICON_FILE__ 导入自己的榜单 CSV<input id="csvFile" type="file" accept=".csv" aria-label="导入榜单 CSV"></label></div></div>
<div id="cohortMeta" class="radar-hint"></div><div class="radar-split"><section><h2>题材出现分布 <small>按标题去重 · 可多标签</small></h2><div class="radar-bars" id="themeBars"></div><button id="moreThemes" class="radar-more" hidden>显示全部题材</button></section><section><h2>高频题材组合 <small>同一标题同时出现</small></h2><div id="pairs"></div><div id="idea" class="radar-callout"></div></section></div>
<details class="radar-compare" id="compareSection"><summary>并列比较两个快照</summary><div class="radar-toolbar"><label>参照快照<select id="compareCohort" aria-label="参照快照"></select></label><small>按各自样本列出数量，不计算跨来源排名或差值。</small></div><div class="scroll"><table><thead><tr><th>归一化题材</th><th id="compareA">当前样本</th><th id="compareB">参照样本</th></tr></thead><tbody id="compareRows"></tbody></table></div><p class="radar-hint" id="compareNote"></p></details>
<section class="radar-table-section"><div class="radar-toolbar"><h2>榜单条目与证据</h2><span id="rowCount" class="radar-hint"></span></div><div class="scroll"><table><thead><tr><th>位置</th><th>剧名</th><th>归一化题材</th><th>页面显示计数*</th><th>来源</th></tr></thead><tbody id="titleRows"></tbody></table></div><p class="radar-hint">* 仅保存原页面计数字符；口径和曝光归因未核实，不能跨平台比较或推断收入。</p></section>
<section><h2>趋势证据</h2><p id="trend"></p><div id="trendRows"></div></section>
<div id="sourceList" class="radar-source"></div>
</div>
<div id="survey" hidden>
<div class="radar-toolbar"><label>调研口径<select id="surveySet" aria-label="地区调查"></select></label><div class="radar-hint">不混用不同问卷、不同地区或不同分母。</div></div>
<div class="radar-split"><section><h2>题材偏好 <small id="surveyMetric"></small></h2><div id="surveyBars" class="radar-bars"></div></section><section><h2>样本与边界</h2><p id="surveyMarket"></p><p id="surveyNotes"></p><div id="surveySource"></div><div class="radar-callout">问卷兴趣不是付费率，也不是作品成功率。本区域问卷全部为虚构数据，仅演示分母及下界的展示方法。</div></section></div>
<div class="radar-source"><p>建议：优先将目标市场的题材偏好用于低成本 A/B 测试，再根据首集留存、付费转化和获客成本评估是否继续制作。</p></div>
</div>
<div id="script" hidden>
<div class="radar-script"><section><h2>输入剧本 / 字幕</h2><div class="radar-forms"><select id="scriptKind" aria-label="剧本格式"><option value="text">纯文本 / 剧本</option><option value="srt">SRT 时间轴字幕</option></select><label class="radar-import">__ICON_FILE__ 导入文本<input id="scriptFile" type="file" accept=".txt,.srt" aria-label="导入剧本文本"></label><button id="scriptExample">__ICON_PLAY__ 合成剧本</button></div><textarea id="scriptText" aria-label="剧本内容" placeholder="粘贴剧本或 SRT。带真实时间轴才分析前 10 秒；无时间轴仅分析前 3 个文本单元。"></textarea><div class="radar-forms" style="margin-top:10px"><label class="radar-check"><input id="useModel" type="checkbox" checked>使用本地 MiniLM 题材相似度</label><button class="primary" id="analyzeScript">__ICON_RUN__ 分析剧本</button></div><p class="radar-note">仅本机处理；上限 250 KB。模型仅排列与题材描述的相似度，不给爆款概率。</p></section>
<section><h2>叙事特征 <small id="scriptMode"></small></h2><div id="scriptEmpty" class="radar-result-empty"><p>等待文本或 SRT 分析<br>冲突、揭晓、悬念、关系线索 · 时间轴证据</p></div><div id="scriptResult" hidden><div class="cards" style="margin:0 0 15px"><div class="card"><span>文本单元</span><strong id="scriptUnits"></strong></div><div class="card"><span>开头冲突</span><strong id="hookConflict"></strong></div><div class="card"><span>反转线索</span><strong id="revealCount"></strong></div><div class="card"><span>结尾悬念</span><strong id="endSuspense"></strong></div></div>
<div class="scroll"><table><thead><tr><th>信号</th><th>全篇</th><th>开头</th><th>结尾</th><th>每10单元</th></tr></thead><tbody id="signalRows"></tbody></table></div><p class="radar-eyeline" id="scriptWindow"></p><h2>关系角色线索</h2><div id="roleChips" class="radar-badges"></div></div></section></div>
<div id="scriptDetails" hidden><div class="radar-split"><section><h2>模型题材候选 <small>余弦相似度</small></h2><div id="modelStatus" class="radar-model"></div><div class="scroll"><table style="min-width:470px"><thead><tr><th>题材候选</th><th>平均相似度</th><th>最相似单元</th><th>当前榜单支持*</th></tr></thead><tbody id="modelRows"></tbody></table></div><p id="modelCohort" class="radar-hint"></p><p class="radar-note">* 当前选中的榜单样本中出现的标题数，不是爆款概率。模型基于自编题材描述，未用爆款标签训练。</p></section><section><h2>下一轮验证建议</h2><ul id="suggestions" class="radar-sugs"></ul></section></div>
<section class="radar-table-section"><h2>可定位触发依据</h2><p id="evidenceMeta" class="radar-hint"></p><div class="scroll"><table><thead><tr><th>文本 / 字幕单元</th><th>开始时间</th><th>类型</th><th>命中词（非原文全文）</th></tr></thead><tbody id="evidenceRows"></tbody></table></div></section></div></div>
<footer class="radar-footer">只做证据化选题与文本筛查。内置示例为虚构数据；用户导入数据亦非自动核验的实时市场数据，不能据此计算真实爆款率或ROI；真实播放、留存、转化和投放成本需用户依法提供。</footer>
</main><script nonce="__NONCE__">
"use strict";
const $=id=>document.getElementById(id),TOKEN="__TOKEN__";
let marketReport=null,scriptReport=null,active="market",currentCohort=null,locked=false,expandedThemes=false;
const displayCatalog=__RADAR_DISPLAY_CATALOG__;
const uiEnglish=document.documentElement.lang==="en";
const viewLabel=value=>uiEnglish&&Object.hasOwn(displayCatalog,value)?displayCatalog[value]:value;
const syntheticLabel=value=>marketReport?.origin==="synthetic_history"?viewLabel(value):value;
function msg(text,error=false){$("status").hidden=false;$("status").className=error?"error":text.includes("已加载")||text.startsWith("分析完成")?"success":"";$("status").textContent=text}
async function post(route,payload){const r=await fetch(route,{method:"POST",headers:{"Content-Type":"application/json","X-ReelQC-Token":TOKEN},body:JSON.stringify(payload),cache:"no-store"}),d=await r.json();if(!r.ok)throw Error(d.error||"请求失败");return d}
function el(tag,text,cls){const x=document.createElement(tag);if(text!==undefined)x.textContent=text;if(cls)x.className=cls;return x}
function link(text,url){if(!url)return el("span",text);try{const u=new URL(url);if(u.protocol!=="https:"||u.username||u.password)return el("span",text);const a=el("a",text);a.href=url;a.rel="noopener noreferrer";a.target="_blank";return a}catch{return el("span",text)}}
function bar(label,value,caption,lower=false){const r=el("div",undefined,"radar-bar"),name=el("span",label,"label");name.title=label;const track=el("div",undefined,"radar-track"),fill=el("div",undefined,"radar-fill"+(lower?" lb":""));fill.style.width=Math.max(0,Math.min(100,Number(value)))+"%";track.append(fill);r.append(name,track,el("span",caption,"value"));return r}
function row(values){const tr=el("tr");for(const v of values){const td=el("td");if(v instanceof Node)td.append(v);else td.textContent=v===null||v===undefined?"—":String(v);tr.append(td)}return tr}
function chips(values){const span=el("span");for(const v of values)span.append(el("span",viewLabel(v),"radar-chip"));return span}
function selectTab(name){active=name;for(const k of ["market","survey","script"])$(k).hidden=k!==name;for(const b of document.querySelectorAll(".radar-tabs button")){const on=b.dataset.tab===name;b.classList.toggle("active",on);b.setAttribute("aria-pressed",String(on))}if(name==="script"&&scriptReport)renderModel()}
for(const b of document.querySelectorAll(".radar-tabs button"))b.onclick=()=>selectTab(b.dataset.tab);
function renderMarket(m){marketReport=m;$("countTitles").textContent=m.observations;$("countCohorts").textContent=m.cohorts.length;$("countPlatforms").textContent=new Set(m.cohorts.map(c=>c.platform)).size;$("countTrends").textContent=m.cohorts.filter(c=>c.comparison.comparable).length;
$("cohort").replaceChildren();for(let i=0;i<m.cohorts.length;i++){const c=m.cohorts[i],o=el("option",c.platform+" · "+syntheticLabel(c.list_name)+" · "+c.observed_date);o.value=String(i);$("cohort").append(o)}if(m.origin==="synthetic_history")$("cohort").value=String(m.cohorts.length-1);$("sourceList").replaceChildren(el("h2","来源与采样说明"));for(const s of m.sources){const p=el("p");p.append(link(viewLabel(s.name),s.url),document.createTextNode(" · "+viewLabel(s.note)));$("sourceList").append(p)}
$("surveySet").replaceChildren();for(let i=0;i<m.surveys.length;i++){const opt=el("option",viewLabel(m.surveys[i].name));opt.value=String(i);$("surveySet").append(opt)}renderCohort();renderSurvey()}
function renderCohort(){if(!marketReport)return;currentCohort=marketReport.cohorts[Number($("cohort").value)];if(!currentCohort)return;const c=currentCohort;
$("cohortMeta").textContent=(marketReport.origin==="synthetic_history"?"虚构演示 · ":marketReport.origin==="user_csv"?"用户数据（未核验） · ":"虚构示例 · ")+c.observed_date+" · "+syntheticLabel(c.market)+" · "+c.sample_size+" 条 · 标签覆盖 "+c.tagged_titles+"/"+c.sample_size+" · "+({platform:"平台原始标签",analyst:"研究员基于官方简介标记",user:"用户标签"}[c.tag_basis])+" · "+(c.rank_kind==="ranked_display"?"TOP显示名次":"页面展示顺序（不等同热度排名）");
$("themeBars").replaceChildren();for(const t of c.themes.slice(0,expandedThemes?c.themes.length:6))$("themeBars").append(bar(viewLabel(t.tag),t.share,t.count+"/"+c.sample_size+" · "+t.share+"%"));if(!c.themes.length)$("themeBars").append(el("p","该样本没有可用标签。"));$("moreThemes").hidden=c.themes.length<=6;$("moreThemes").textContent=expandedThemes?"收起题材":"显示全部 "+c.themes.length+" 个题材";
$("pairs").replaceChildren();for(const p of c.combinations.slice(0,4)){const item=el("div",undefined,"radar-pair");item.append(chips(p.tags),el("b",p.count+" 部 · "+p.share+"%"));$("pairs").append(item)}
if(!c.combinations.length)$("pairs").append(el("p","样本中未出现已标注的题材组合。"));
$("idea").textContent=c.combinations.length?(marketReport.origin==="synthetic_history"?"虚构示例组合：「":"试验方向：可先测试「")+c.combinations[0].tags.map(viewLabel).join("＋")+"」组合，它在本页出现 "+c.combinations[0].count+" 次；只是创意假设而非成功因果。":"需要更多已标注样本，暂不建议按组合做判断。";
$("titleRows").replaceChildren();for(const r of c.titles)$("titleRows").append(row([r.position,syntheticLabel(r.title),chips(r.tags),r.display_counter||"未披露",link("原页",r.tag_source_url||r.source_url)]));$("rowCount").textContent=c.titles.length+" 条观察";
const t=c.comparison;$("trend").textContent=t.comparable?"同口径 "+t.old_date+" → "+t.new_date+"；仅比较选定榜单的出现份额变化。":"不可计算趋势："+viewLabel(t.reason);$("trendRows").replaceChildren();if(t.comparable){for(const d of t.deltas.slice(0,8)){const p=el("p",viewLabel(d.tag)+" · "+d.old_count+" → "+d.new_count+" · "+(d.delta_pp>0?"+":"")+d.delta_pp+" 个百分点");$("trendRows").append(p)}}renderComparison();renderModel()}
function renderComparison(){if(!marketReport||!currentCohort)return;let prior=$("compareCohort").value;$("compareCohort").replaceChildren();const others=marketReport.cohorts.filter(c=>c.id!==currentCohort.id);$("compareSection").hidden=!others.length;
for(const c of others){const o=el("option",c.platform+" · "+c.observed_date+" · "+syntheticLabel(c.list_name));o.value=c.id;$("compareCohort").append(o)}
if(others.some(c=>c.id===prior))$("compareCohort").value=prior;
const b=others.find(c=>c.id===$("compareCohort").value)||others[0];if(!b)return;
const a=currentCohort,ta=new Map(a.themes.map(t=>[t.tag,t.count])),tb=new Map(b.themes.map(t=>[t.tag,t.count])),keys=[...new Set([...ta.keys(),...tb.keys()])].sort((x,y)=>Math.max(tb.get(y)||0,ta.get(y)||0)-Math.max(tb.get(x)||0,ta.get(x)||0)||x.localeCompare(y));$("compareA").textContent=a.platform+" · "+a.observed_date+" (n="+a.sample_size+")";$("compareB").textContent=b.platform+" · "+b.observed_date+" (n="+b.sample_size+")";$("compareRows").replaceChildren();for(const key of keys.slice(0,20))$("compareRows").append(row([viewLabel(key),(ta.get(key)||0)+"/"+a.sample_size,(tb.get(key)||0)+"/"+b.sample_size]));
$("compareNote").textContent="当前标签口径 "+a.tag_basis+"（覆盖 "+a.tagged_titles+"/"+a.sample_size+"）；参照 "+b.tag_basis+"（覆盖 "+b.tagged_titles+"/"+b.sample_size+"）。不同平台、地区、标签口径和采样规模不代表真实市场份额。"}
$("compareCohort").onchange=renderComparison;
function renderSurvey(){if(!marketReport)return;const s=marketReport.surveys[Number($("surveySet").value)];if(!s)return;$("surveyMetric").textContent=viewLabel(s.metric);$("surveyMarket").textContent=viewLabel(s.market)+" · "+s.date;$("surveyNotes").textContent=viewLabel(s.notes);$("surveySource").replaceChildren(link("原创虚构示例",s.source_url));$("surveyBars").replaceChildren();for(const [name,v,kind] of s.values)$("surveyBars").append(bar(viewLabel(name),v,(kind==="greater_than"?">":"")+v+"%",kind==="greater_than"))}
$("cohort").onchange=()=>{expandedThemes=false;renderCohort()};$("moreThemes").onclick=()=>{expandedThemes=!expandedThemes;renderCohort()};$("surveySet").onchange=renderSurvey;
async function loadMarket(csv,synthetic=false){try{msg("正在解析市场快照…");const d=await post("/radar-market",synthetic?{synthetic_history:true}:csv===undefined?{}:{csv});renderMarket(d);msg((d.origin==="synthetic_history"?"虚构两期演示，非真实市场":"导入数据")+"已加载；结论仅在各自样本口径内成立。")}catch(e){msg(e.message,true)}}
$("resetMarket").onclick=()=>{selectTab("market");loadMarket()};$("historyDemo").onclick=()=>loadMarket(undefined,true);$("csvFile").onchange=async()=>{const f=$("csvFile").files[0];if(!f)return;if(f.size>1000000){msg("CSV 超过 1 MB",true);return}await loadMarket(await f.text())};
function download(name,type,data){const a=el("a"),url=URL.createObjectURL(new Blob([data],{type}));a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)}
$("csvTemplate").onclick=()=>{if(marketReport)download("reelqc-radar-template.csv","text/csv;charset=utf-8",marketReport.csv_fields.join(",")+"\n")};
$("exportRadar").onclick=()=>{if(marketReport)download("reelqc-radar-analysis.json","application/json;charset=utf-8",JSON.stringify({market:marketReport,script_features:scriptReport,selected_cohort:currentCohort?.id||null},(k,v)=>k.startsWith("demo_script")?undefined:v,2))};
$("scriptFile").onchange=async()=>{const f=$("scriptFile").files[0];if(!f)return;if(f.size>250000){msg("剧本超过 250 KB",true);return}$("scriptKind").value=f.name.toLowerCase().endsWith(".srt")?"srt":"text";$("scriptText").value=await f.text()};
$("scriptExample").onclick=()=>{if(marketReport){$("scriptKind").value="srt";$("scriptText").value=uiEnglish?marketReport.demo_script_en:marketReport.demo_script;runScript()}};
function fmt(ms){if(ms===null)return "无时间";const s=Math.floor(ms/1000);return String(Math.floor(s/60)).padStart(2,"0")+":"+String(s%60).padStart(2,"0")+"."+String(ms%1000).padStart(3,"0")}
function renderModel(){if(!scriptReport)return;const m=scriptReport.model;$("modelRows").replaceChildren();$("modelCohort").textContent=currentCohort?"参照："+currentCohort.platform+" · "+currentCohort.observed_date:"没有选定参照榜单。";
$("modelStatus").textContent=m.status==="scored"?"本地模型 · "+m.sampled_units+" 个采样文本单元 · 按平均相似度排列":viewLabel(m.reason)||"未启用语义模型。";
for(const c of m.candidates||[]){const t=currentCohort?.themes.find(t=>t.tag===c.tag);$("modelRows").append(row([viewLabel(c.tag),c.mean_similarity.toFixed(3),c.best_unit,t?t.count+"/"+currentCohort.sample_size:currentCohort?"本样本未标注":"—"]))}
if(!(m.candidates||[]).length){const tr=el("tr"),td=el("td","无评分结果。");td.colSpan=4;tr.append(td);$("modelRows").append(tr)}}
function showScript(r){scriptReport=r;document.querySelector(".radar-script").classList.add("has-result");$("scriptEmpty").hidden=true;$("scriptResult").hidden=false;$("scriptDetails").hidden=false;$("scriptMode").textContent=r.mode==="timed"?"时间轴":"纯文本";
$("scriptUnits").textContent=r.units;const by=Object.fromEntries(r.signals.map(s=>[s.signal,s]));$("hookConflict").textContent=by.conflict.opening_units;$("revealCount").textContent=by.reveal.units;$("endSuspense").textContent=by.suspense.ending_units;
$("scriptWindow").textContent=viewLabel(r.opening_label)+" · "+r.opening_units+" 条；"+viewLabel(r.ending_label)+" · "+r.ending_units+" 条。反转密度是关键词线索，不是已确认的剧情反转。";$("signalRows").replaceChildren();for(const s of r.signals)$("signalRows").append(row([viewLabel(s.label),s.units,s.opening_units,s.ending_units,s.per_10_units]));$("roleChips").replaceChildren();for(const v of r.role_mentions){const chip=el("span",viewLabel(v.category)+" · "+v.units+" 单元","radar-chip");chip.title=v.matched_terms.join("、");$("roleChips").append(chip)}if(!r.role_mentions.length)$("roleChips").append(el("span","未命中关系角色词。"));
$("suggestions").replaceChildren();for(const a of r.suggestions)$("suggestions").append(el("li",viewLabel(a)));$("evidenceMeta").textContent="显示 "+r.evidence.length+" 项；超出证据上限省略 "+r.evidence_omitted+" 项。未保存原文。";$("evidenceRows").replaceChildren();for(const e of r.evidence)$("evidenceRows").append(row([e.unit,fmt(e.start_ms),viewLabel(e.label),e.matches.join("、")]));
renderModel()}
async function runScript(){if(locked)return;locked=true;$("analyzeScript").disabled=true;$("scriptExample").disabled=true;try{msg("本机提取叙事线索与可选模型题材候选…");showScript(await post("/radar-script",{text:$("scriptText").value,kind:$("scriptKind").value,use_model:$("useModel").checked}));msg("分析完成。所有结果为筛查候选，不等于作品成功率。")}catch(e){msg(e.message,true)}finally{locked=false;$("analyzeScript").disabled=false;$("scriptExample").disabled=false}}
$("analyzeScript").onclick=runScript;loadMarket();
</script></body></html>"""
