"""Local semantic review transport and UI. No network inference path."""
from pathlib import Path
import tempfile

from .core import QCError, audit
from .semantic import (DEFAULT_THRESHOLD, DEFAULT_LIMIT, MODEL_ID, MODEL_REVISION,
                       validate_options, semantic_audit, semantic_html)
from .semantic_demo import create_fixture


def handle_semantic(server, route, payload):
    if route == "/semantic-status":
        if payload:
            raise QCError("Expected an empty object.")
        return {"model": MODEL_ID, "revision": MODEL_REVISION, "available": all(
            (server.model_dir / name).is_file() for name in ("model.onnx","tokenizer.json")),
            "loaded": server.semantic_engine is not None}
    keys = {"threshold", "limit"}
    if route == "/semantic-audit":
        keys.add("upload")
    if set(payload) != keys:
        raise QCError("Invalid semantic review request.")
    threshold,limit=payload["threshold"],payload["limit"]
    validate_options(threshold,limit)
    engine=server.get_semantic_engine()
    if route == "/semantic-demo":
        with tempfile.TemporaryDirectory(prefix="reelqc-semantic-demo-") as d:
            root,c=create_fixture(Path(d)/"example")
            struct=audit(root,c)
            result=semantic_audit(root,c,engine,threshold,limit,structural_report=struct)
            result["scope"]="SYNTHETIC EXAMPLE ONLY. "+result["scope"]
    else:
        if not isinstance(payload["upload"],dict):
            raise QCError("Invalid subtitle upload.")
        from .web import run_upload
        data=run_upload(payload["upload"],semantic_engine=engine,threshold=threshold,limit=limit)
        struct,result=data["structural"],data["semantic"]
    return {"report":result,"structural":struct,"html":semantic_html(result)}


PAGE = r"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ReelQC · AI 语义复核</title><style>
.rq-export-menu{position:relative}.rq-export-menu summary{list-style:none;cursor:pointer}.rq-export-menu summary::-webkit-details-marker{display:none}.rq-export-menu[open] summary{border-color:var(--accent)}.rq-export-options{position:absolute;right:0;top:calc(100% + 7px);z-index:10;min-width:155px;padding:6px;background:var(--surface2);border:1px solid var(--border);border-radius:8px;box-shadow:0 8px 20px #0008}.rq-export-options button{display:flex;width:100%;justify-content:flex-start;border:0}.rq-export-options button:hover{background:var(--accent-bg)}.rq-route-semantic .rq-btns button{font-size:16px;min-height:46px;padding:11px 19px}.rq-route-semantic .rq-btns .rq-icon{width:21px;height:21px}.rq-route-semantic #skippedSection{border:1px solid var(--line);border-radius:8px;padding:13px 16px;display:block;background:var(--surface)}.rq-route-semantic #skippedSection[hidden]{display:none}
@media(max-width:760px){.rq-route-semantic .rq-btns button{font-size:13px;min-height:38px;padding:8px 12px}.rq-export-options{right:0}}
</style></head><body><main>
<div class="rq-title"><div><h1>语义质检</h1><p>定位疑似错译、漏译与数字变化。</p></div><div class="rq-btns"><button id="demo" class="rq-btn outline">__ICON_PLAY__ 合成演示</button><button class="primary rq-btn" id="run">__ICON_RUN__ 运行质检</button></div></div>
<div class="rq-file-grid">
<label><span>字幕目录</span><span class="rq-picker">__ICON_FOLDER__<span class="rq-file-name" id="folderName">选择标准字幕目录</span>__ICON_FOLDER_END__<input id="folder" type="file" webkitdirectory multiple aria-label="字幕目录"></span></label>
<label><span>合同 JSON</span><span class="rq-picker">__ICON_FILE__<span class="rq-file-name" id="contractName">选择合同文件</span>__ICON_FOLDER_END__<input id="contract" type="file" accept=".json" aria-label="合同 JSON"></span></label>
<label><span>收据（选填）</span><span class="rq-picker">__ICON_FILE__<span class="rq-file-name" id="receiptName">选择收据文件</span>__ICON_FOLDER_END__<input id="receipt" type="file" accept=".json" aria-label="收据 JSON"></span></label>
<label><span>相似度阈值</span><input id="threshold" type="number" min="-1" max="1" step="0.01" value="0.48"></label>
<label><span>扫描上限</span><input id="limit" type="number" min="1" max="3000" step="1" value="500"></label>
</div>
<div id="status" role="status" aria-live="polite" hidden></div>
<div id="empty" class="rq-blank">__ICON_AI__<h2>尚未运行质检</h2><p>选择字幕目录与合同，或先运行合成演示。以时间窗口对齐、模型相似度及规则提示建立人工复核队列。</p><button id="startDemo" class="rq-btn outline">__ICON_PLAY__ 体验合成案例</button><small>本地 MiniLM · 384 维向量 · 不上传字幕</small></div>
<div id="results" hidden>
<section aria-label="质检结果"><div class="cards"><div class="card"><span>综合筛查</span><strong id="struct"></strong></div><div class="card"><span>检查窗口</span><strong id="windows"></strong></div><div class="card"><span>模型评分</span><strong id="scored"></strong></div><div class="card"><span>人工复核</span><strong id="review"></strong></div></div>
<div class="rq-queue"><div class="rq-queue-left"><h2>复核队列</h2><div class="rq-tabs" role="group" aria-label="结果筛选"><button id="tabReview" data-show="review" class="active" aria-pressed="true">待复核 <b id="reviewTabCount">0</b></button><button id="tabAll" data-show="all" aria-pressed="false">全部 <b id="allTabCount">0</b></button><button id="tabClean" data-show="clean" aria-pressed="false">无信号 <b id="cleanTabCount">0</b></button></div></div>
<div class="rq-queue-right"><select id="show" class="rq-visually-hidden" aria-label="筛选状态"><option value="review">待复核</option><option value="all">全部窗口</option><option value="clean">无模型信号</option></select><select id="language" aria-label="筛选语种"><option value="">全部语种</option></select>
<details class="rq-export-menu"><summary class="rq-btn rq-export">__ICON_DOWNLOAD__ 导出报告 __ICON_CHEVRON__</summary><div class="rq-export-options"><button id="exportHtml">HTML 验收单</button><button id="exportJson">JSON 结构化报告</button></div></details></div></div>
<div class="scroll"><table><thead><tr><th>集数</th><th>语种</th><th>时间轴</th><th>原文 / 译文条号</th><th>覆盖率</th><th>余弦相似度</th><th>判定依据</th></tr></thead><tbody id="rows"></tbody></table></div>
<div class="rq-meta"><span id="series"></span><span id="count"></span></div><p id="coverage" class="rq-meta"></p>
</section>
<section id="skippedSection" hidden><h2>未扫描字幕轨</h2><p id="skipped"></p></section></div>
<div class="rq-footwrap"><footer class="rq-footer"><span>__ICON_INFO__ 语义分数不是准确率，结果须人工复核。</span><span id="structSummary">规则质检独立运行 · 未开始</span></footer></div>
<script nonce="__NONCE__">
"use strict";
const $=x=>document.getElementById(x),TOKEN="__TOKEN__";let current=null;
const labels={no_aligned_target:"没有对齐译文，疑似漏译/错位",no_aligned_source:"没有对齐原文，疑似多译/错位",source_text_copied_candidate:"原文与译文相同，疑似未翻译",low_time_coverage:"时间覆盖不足",numeric_change_candidate:"数字变化（需判断本地化）",alignment_too_broad:"对齐窗口过宽，未评分",short_text_unscored:"短句语义不稳定，未评分",model_token_limit:"超过模型 token 上限，未评分",semantic_mismatch_candidate:"跨语言语义相似度低，疑似错译"};
function msg(text,error=false){$("status").hidden=false;$("status").className=error?"error":text.startsWith("完成")?"success":"";$("status").textContent=text}
function lock(on){for(const id of ["run","demo","startDemo","folder","contract","receipt","threshold","limit"])$(id).disabled=on}
function b64(arr){const bytes=new Uint8Array(arr);let s=[];for(let i=0;i<bytes.length;i+=8192)s.push(String.fromCharCode(...bytes.subarray(i,i+8192)));return btoa(s.join(""))}
async function enc(f){return b64(await f.arrayBuffer())}
async function post(route,payload){const r=await fetch(route,{method:"POST",headers:{"Content-Type":"application/json","X-ReelQC-Token":TOKEN},body:JSON.stringify(payload),credentials:"same-origin",cache:"no-store"});const data=await r.json();if(!r.ok)throw Error(data.error||"请求失败");return data}
async function modelStatus(){try{const r=await post("/semantic-status",{});$("modelState").title=r.model+" · "+r.revision;$("modelState").textContent="MiniLM · "+(r.loaded?"已加载":r.available?"已找到本地权重":"未安装本地权重")}catch(e){$("modelState").textContent="模型状态无法查询"}}
function ms(v){const s=Math.floor(v/1000);return String(Math.floor(s/60)).padStart(2,"0")+":"+String(s%60).padStart(2,"0")+(v%1000?"."+String(v%1000).padStart(3,"0"):"")}
const shortReason={no_aligned_target:"疑似漏译",no_aligned_source:"疑似多译",source_text_copied_candidate:"疑似未翻译",low_time_coverage:"覆盖不足",numeric_change_candidate:"数字变化",alignment_too_broad:"窗口过宽",short_text_unscored:"短句未评分",model_token_limit:"超长未评分",semantic_mismatch_candidate:"疑似错译"};
function renderRows(){if(!current)return;const r=current.report,filter=$("show").value,lang=$("language").value;$("rows").replaceChildren();let n=0;
for(const b of document.querySelectorAll(".rq-tabs button")){const active=b.dataset.show===filter;b.classList.toggle("active",active);b.setAttribute("aria-pressed",String(active))}
for(const w of r.windows){if(lang&&w.language!==lang)continue;if(filter==="review"&&w.state!=="REVIEW")continue;if(filter==="clean"&&w.state!=="NO_SIGNAL")continue;
const tr=document.createElement("tr");for(const value of [w.episode,w.language,ms(w.start_ms)+" – "+ms(w.end_ms),w.source_cues.join(",")+" / "+(w.target_cues.join(",")||"—"),Math.round(w.coverage*100)+"%",w.similarity===null?"未评分":w.similarity.toFixed(3)]){const td=document.createElement("td");td.textContent=value;tr.append(td)}
tr.children[4].className="rq-coverage "+(w.coverage<0.65?"hold":"pass");const td=document.createElement("td");
for(const reason of w.reasons){const chip=document.createElement("span");chip.className="rq-reason"+(reason==="semantic_mismatch_candidate"?" error-text":"");chip.textContent=shortReason[reason]||reason;chip.title=labels[reason]||reason;const full=document.createElement("span");full.className="rq-visually-hidden";full.textContent=labels[reason]||reason;chip.append(full);td.append(chip)}
if(!w.reasons.length){const chip=document.createElement("span");chip.className="rq-reason pass";chip.textContent="无信号";td.append(chip)}tr.append(td);$("rows").append(tr);n++}
if(!n){const row=document.createElement("tr"),cell=document.createElement("td");cell.colSpan=7;cell.className="empty";cell.textContent="当前筛选下无复核窗口";row.append(cell);$("rows").append(row)}
$("count").textContent="显示 "+n+" 项"}
function show(data,synthetic){current=data;$("empty").hidden=true;$("results").hidden=false;const r=data.report,s=r.summary,z=data.structural.summary;
$("series").textContent=(synthetic?"合成样例 · ":"")+r.series_id+" · 阈值 "+r.threshold;
$("struct").textContent=({HOLD:"阻断",REVIEW:"待复核",NO_SIGNAL:"无信号"})[r.screening_state]||r.screening_state;$("struct").className=r.screening_state.toLowerCase();$("windows").textContent=s.examined_windows+" / "+s.total_windows;$("scored").textContent=s.model_scored;$("review").textContent=s.review_windows;
$("reviewTabCount").textContent=s.review_windows;$("allTabCount").textContent=s.examined_windows;$("cleanTabCount").textContent=s.no_signal_windows;
$("coverage").textContent="未检查 "+s.omitted_by_limit+" · 未扫描轨对 "+s.skipped_track_pairs+" · 未评分窗口 "+(s.examined_windows-s.model_scored);
$("skippedSection").hidden=!r.track_pairs_skipped.length;$("skipped").textContent=r.track_pairs_skipped.map(x=>x.episode+" / "+x.language+"：轨道缺失或无效").join("；");
$("structSummary").textContent="规则质检 "+r.structural_status+" · 阻断 "+z.blockers+" · 复核 "+z.warnings;
$("show").value="review";$("language").replaceChildren();const langs=["",...new Set(r.windows.map(w=>w.language))];for(const l of langs){const opt=document.createElement("option");opt.value=l;opt.textContent=l||"全部语种";$("language").append(opt)}renderRows();
if(synthetic){$("folderName").textContent="合成示例 / 3 条字幕轨";$("contractName").textContent="合成合同";$("receiptName").textContent="不需要收据"}
else { $("folderName").textContent=$("folder").files.length+" 个文件";$("contractName").textContent=$("contract").files[0]?.name||"选择合同文件";$("receiptName").textContent=$("receipt").files[0]?.name||"选择收据文件"}
}
async function upload(){const files=[...$("folder").files].filter(f=>f.name.toLowerCase().endsWith(".srt")),c=$("contract").files[0],receipt=$("receipt").files[0];if(!files.length||files.length>3000||!c)throw Error("请选择字幕目录与合同 JSON");if(c.size>1000000||(receipt&&receipt.size>1000000))throw Error("JSON 超过1 MB");let total=c.size+(receipt?receipt.size:0);for(const f of files){if(f.size>4000000)throw Error("单轨超过4 MB");total+=f.size}if(total>20*1024*1024)throw Error("总输入超过20 MB");let tracks=[];for(const f of files){const parts=f.webkitRelativePath.split("/");if(parts.length!==3)throw Error("请选择 EP001/en-US.srt 标准目录");tracks.push({path:parts.slice(1).join("/"),data:await enc(f)})}return {tracks,contract:await enc(c),receipt:receipt?await enc(receipt):null}}
async function run(demo){lock(true);current=null;$("results").hidden=true;$("empty").hidden=true;try{let threshold=Number($("threshold").value),limit=Number($("limit").value);if(!Number.isFinite(threshold)||threshold<-1||threshold>1||!Number.isInteger(limit)||limit<1||limit>3000)throw Error("阈值或扫描上限不合法");msg("正在本机推理，首次加载模型可能需要几秒…");const p={threshold,limit};if(!demo)p.upload=await upload();show(await post(demo?"/semantic-demo":"/semantic-audit",p),demo);msg("完成：结果只作为复核候选，不是自动验收结论。");await modelStatus()}catch(e){msg("未完成："+e.message,true);$("empty").hidden=false}finally{lock(false)}}
$("run").onclick=()=>run(false);$("demo").onclick=$("startDemo").onclick=()=>run(true);$("show").onchange=renderRows;$("language").onchange=renderRows;
for(const b of document.querySelectorAll(".rq-tabs button"))b.onclick=()=>{$("show").value=b.dataset.show;renderRows()};
const pickerNames=[["folder","folderName","选择标准字幕目录"],["contract","contractName","选择合同文件"],["receipt","receiptName","选择收据文件"]];
function markChanged(){if(current)msg("输入或策略已变更；下方保留上一次报告，需重新运行以获取新结果。")}
for(const [id] of pickerNames)$(id).onchange=()=>{for(const [i,name,blank] of pickerNames)$(name).textContent=$(i).files.length?(i==="folder"?$(i).files.length+" 个文件":$(i).files[0].name):blank;markChanged()};
$("threshold").onchange=$("limit").onchange=markChanged;

function download(name,type,data){const a=document.createElement("a"),url=URL.createObjectURL(new Blob([data],{type}));a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)}
$("exportHtml").onclick=()=>{if(current){download("reelqc-semantic.html","text/html;charset=utf-8",current.html);document.querySelector(".rq-export-menu").open=false}};
$("exportJson").onclick=()=>{if(current){download("reelqc-semantic.json","application/json;charset=utf-8",JSON.stringify(current.report,null,2));document.querySelector(".rq-export-menu").open=false}};
modelStatus();
</script></body></html>"""
