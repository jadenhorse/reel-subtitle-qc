"""Bounded loopback transport and workbench for explicit intake."""
from __future__ import annotations
from html import escape
import tempfile
from pathlib import Path
from .core import MAX_BYTES, MAX_TRACKS, QCError, load_json
from .intake import MAX_MAPPING, MAX_TOTAL, prepare_pair, reconcile
from .redelivery import receipt_html
from .intake_demo import synthetic_payload


def run_intake(payload, *, compare_now=False, semantic_engine_factory=None):
    from .web import decode_upload
    keys = {"contract", "cut", "baseline_id", "incoming_id", "mode", "baseline", "incoming"}
    if compare_now:
        keys.add("fingerprint")
        if "semantic" in payload:
            keys.add("semantic")
            if type(payload["semantic"]) is not bool:
                raise QCError("Semantic option must be boolean.")
    if set(payload) != keys:
        raise QCError("Invalid intake request fields.")
    contract_raw = decode_upload(payload["contract"], MAX_MAPPING)
    total = len(contract_raw)
    with tempfile.TemporaryDirectory(prefix="reelqc-intake-contract-") as temp:
        path = Path(temp) / "contract.json"
        path.write_bytes(contract_raw)
        contract = load_json(path)
    batches = []
    for name in ("baseline", "incoming"):
        b = payload[name]
        if not isinstance(b, dict) or set(b) != {"files", "mapping"}:
            raise QCError("Expected files and mapping CSV for both batches.")
        m = decode_upload(b["mapping"], MAX_MAPPING)
        total += len(m)
        files = b["files"]
        if not isinstance(files, list) or not 1 <= len(files) <= MAX_TRACKS:
            raise QCError("Select 1–3000 SRT tracks in each batch.")
        decoded = []
        for entry in files:
            if not isinstance(entry, dict) or set(entry) != {"path", "data"}:
                raise QCError("Invalid file entry.")
            raw = decode_upload(entry["data"], MAX_BYTES)
            total += len(raw)
            if total > MAX_TOTAL:
                raise QCError("Combined upload exceeds 20 MB.")
            decoded.append({"path": entry["path"], "data": raw})
        batches.append({"files": decoded, "mapping": m})
    args = (*batches, contract, payload["cut"], payload["baseline_id"], payload["incoming_id"], payload["mode"])
    if not compare_now:
        result, _, _ = prepare_pair(*args)
        return result
    if payload.get("semantic") and semantic_engine_factory is None:
        raise QCError("Local semantic engine is not configured.")
    r = reconcile(*args, payload["fingerprint"],
                  semantic_engine_factory=semantic_engine_factory if payload.get("semantic") else None)
    # Include the reviewed decisions in the separately downloadable human receipt.
    pre = r["intake"]
    e = lambda x: escape(str(x), quote=True)
    rows = []
    for side in ("baseline", "incoming"):
        for t in pre[side]["rows"]:
            rows.append("<tr>" + "".join(f"<td>{e(v)}</td>" for v in
                       (side, t["path"], t.get("episode", ""), t.get("locale", ""), t.get("status", ""),
                        t.get("note", ""))) + "</tr>")
    mapping_html = f"<section><h2>导入映射 / Intake decisions</h2><p>Declared picture cut: {e(pre['cut'])}; not independently verified.</p><table><thead><tr><th>Batch</th><th>Path</th><th>Episode</th><th>Locale</th><th>Decision</th><th>Note</th></tr></thead><tbody>{''.join(rows)}</tbody></table></section>"
    html = receipt_html(r).replace("<footer>", mapping_html + "<footer>", 1)
    semantic = r.get("semantic_review")
    if semantic:
        from .semantic import semantic_html
        inner = semantic_html(semantic)
        body = inner.split("<main>",1)[-1].split("</main>",1)[0]
        # Avoid nested documents; the standalone report's content already escapes fields.
        html = html.replace("<footer>", "<section><h2>Optional semantic review (does not override rules) / 可选语义复核</h2>"+body+"</section><footer>",1)
    elif r.get("semantic_error"):
        html = html.replace("<footer>", "<section>"+e(r["semantic_error"])+"</section><footer>",1)
    return {"report": r, "html": html}


PAGE = r"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ReelQC 交付复查</title><style>
:root{--bg:#f2f5f9;--ink:#182b3f;--muted:#60748b;--border:#dce5ef;--navy:#142b41;--accent:#1866b9;--alert:#a33244;--pass:#167555}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC",sans-serif}header{background:var(--navy);color:white}header>div{max-width:1200px;margin:auto;padding:20px 28px;display:flex;align-items:center;justify-content:space-between;gap:16px}.brand{font-weight:800;font-size:20px}.nav{color:#c5d9ea;text-decoration:none;border:1px solid #49627a;border-radius:8px;padding:8px 12px}main{max-width:1200px;margin:auto;padding:28px 28px 60px}.eyebrow{font-size:12px;font-weight:800;color:var(--accent);letter-spacing:.08em}h1{font-size:32px;margin:6px 0 12px}h2{font-size:20px;margin:0 0 12px}p{color:var(--muted);margin:9px 0 15px}section,.panel,.card{border:1px solid var(--border);border-radius:14px;background:white;padding:20px;margin:14px 0} .grid{display:grid;grid-template-columns:1fr 1fr;gap:15px}.grid .panel{margin:0} .fields{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}label{display:block;font-weight:650;margin:8px 0}input,select,textarea,button{font:inherit}input,select,textarea{width:100%;margin-top:5px;border:1px solid #bacbdc;padding:9px;border-radius:8px;background:#fbfcfe;color:var(--ink)}textarea{font:12px/1.6 ui-monospace,monospace;min-height:125px;resize:vertical;white-space:pre}input[type=file]{border-style:dashed}button{cursor:pointer;border:1px solid #c2d5ec;border-radius:8px;background:white;color:var(--accent);padding:9px 14px;font-weight:650}button.primary{background:var(--accent);border-color:var(--accent);color:white}button:disabled{opacity:.4;cursor:not-allowed}.actions{display:flex;gap:9px;flex-wrap:wrap;margin:12px 0}.note{background:#edf4fc;padding:12px;border-radius:9px;color:#315978;font-size:13px}#status{padding:12px;border-radius:9px;background:#e9f2fa;white-space:pre-wrap}.error{color:var(--alert)!important;background:#fae9ea!important}.hold{color:var(--alert);font-weight:700}.mapped,.checked{color:var(--pass);font-weight:700}.excluded{color:var(--muted)}.scroll{overflow:auto;max-height:440px}table{width:100%;border-collapse:collapse;min-width:790px}td,th{padding:9px;border-bottom:1px solid #e8eef3;text-align:left;vertical-align:top;overflow-wrap:anywhere}th{position:sticky;top:0;background:#f6f9fc;color:var(--muted);font-size:12px}.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}.card{margin:8px 0;padding:14px}.card strong{display:block;font-size:26px}.card span,small{font-size:12px;color:var(--muted)}[hidden]{display:none!important}@media(max-width:760px){.grid,.fields{grid-template-columns:1fr}.cards{grid-template-columns:1fr 1fr}header>div,main{padding-left:14px;padding-right:14px}h1{font-size:25px}}
</style></head><body><header><div><div class="brand">REELQC / 复交验收</div><div><a class="nav" href="/">单批质检</a> <a class="nav" href="/semantic">AI 语义复核</a></div></div></header><main>
<div class="rq-title"><div><h1>复交验收</h1><p>确认供应商映射，追踪部分返修与未交付项。</p></div><div class="rq-btns"><button class="rq-btn outline" id="demo">__ICON_PLAY__ 双供应商演示</button><button id="demoFix" hidden>应用示例确认</button><button class="rq-btn" id="real">实际文件</button></div></div>
<section id="meta"><h2>01 · 批次与合同</h2><label>合同 JSON <input id="contract" type="file" accept=".json"></label>
<div class="fields"><label>声明剪辑版本<input id="cut" value="cut-01"></label><label>初交批次 ID<input id="baseId" value="BATCH-01"></label><label>复交批次 ID<input id="newId" value="BATCH-02"></label><label>复交方式<select id="mode"><option value="patch">增量（保留未替换项）</option><option value="full">全量（未交即缺失）</option></select></label></div>
<div class="note">同一合同、一种字幕轨。剪辑版本是填写者声明，不验证实际画面剪辑。不同语种必须使用合同规定的精确代码。</div></section>
<div class="grid" id="inputs">
<div class="panel"><h2>02 · 初交</h2><label>初交文件夹<input id="baseFiles" type="file" webkitdirectory multiple></label><small id="baseCount">尚未选择</small><div class="actions"><button id="baseTemplate">生成空映射</button></div><label>导入 CSV（可选）<input type="file" id="baseCsv" accept=".csv"></label><label>映射 CSV<textarea id="baseMap" aria-label="初交映射 CSV" spellcheck="false"></textarea></label></div>
<div class="panel"><h2>03 · 复交</h2><label>复交文件夹<input id="newFiles" type="file" webkitdirectory multiple></label><small id="newCount">尚未选择</small><div class="actions"><button id="newTemplate">生成空映射</button></div><label>导入 CSV（可选）<input type="file" id="newCsv" accept=".csv"></label><label>映射 CSV<textarea id="newMap" aria-label="复交映射 CSV" spellcheck="false"></textarea></label></div>
</div>
<p class="note">映射需明确集数与语种，排除项必填理由；根目录名省略。可直接编辑 CSV，不必重命名文件。两批合计上限 20 MB。</p>
<label style="display:flex;gap:8px;align-items:center"><input id="semanticOpt" type="checkbox" style="width:auto;margin:0">复交后附加本地 AI 语义复核（选填，最多 500 窗口；不覆盖规则状态）</label><div class="actions"><button class="primary" id="preview">04 / 预览映射</button><button id="reconcile" disabled>05 / 确认当前映射并复查</button></div><div id="status" role="status" aria-live="polite" hidden></div>
<section id="previewPanel" hidden><h2>映射预览 · 人工确认</h2><p id="previewSummary"></p><div class="actions"><button id="demoFixHere" hidden>应用示例买方确认</button><button id="editMapping">返回编辑映射</button></div><div class="scroll"><table><thead><tr><th>批次</th><th>文件</th><th>集数 / 语种</th><th>声明版本</th><th>决定</th><th>冲突 / 理由</th></tr></thead><tbody id="previewRows"></tbody></table></div></section>
<section id="reportPanel" hidden><h2>复交验收单</h2><p id="reportSummary"></p><div class="cards"><div class="card"><span>技术状态</span><strong id="decision"></strong></div><div class="card"><span>实收 / 应交</span><strong id="presence"></strong></div><div class="card"><span>修复轨数</span><strong id="fixed"></strong></div><div class="card"><span>当前阻断</span><strong id="blocking" class="hold"></strong></div></div>
<div class="scroll"><table><thead><tr><th>集数</th><th>语种</th><th>变化</th><th>原状态</th><th>现状态</th><th>原问题</th><th>现问题</th></tr></thead><tbody id="changes"></tbody></table></div><div id="semanticResult" class="note" hidden></div><div class="actions"><button id="exportHtml">下载验收 HTML</button><button id="exportJson">下载结构化 JSON（含批次清单）</button></div><p class="note" id="scope"></p></section>
<footer><small>CHECKED 仅代表规则未发现阻断或复核项，不代表翻译、母版或最终上线获批；原始字幕不写入报告，但路径和哈希可能敏感，请检查后分享。</small></footer></main>
<script nonce="__NONCE__">
"use strict";
const $=x=>document.getElementById(x), TOKEN="__TOKEN__", header="path,episode,locale,track,declared_cut,action,note";
let demoData=null, confirmed=null, output=null, working=false;
function msg(text,error=false){$("status").hidden=false;$("status").className=error?"error":"";$("status").textContent=text}
function lock(on){working=on;for(const id of ["demo","demoFix","demoFixHere","real","preview","baseTemplate","newTemplate"])$(id).disabled=on;$("reconcile").disabled=on||!confirmed;for(const x of document.querySelectorAll("input,select,textarea"))x.disabled=on||Boolean(demoData&&x.type==="file")}
function stale() {confirmed=null;output=null;$("reconcile").disabled=true;$("reportPanel").hidden=true;$("previewPanel").hidden=true}
function b64(arr){let chunks=[];const b=new Uint8Array(arr);for(let i=0;i<b.length;i+=8192)chunks.push(String.fromCharCode(...b.subarray(i,i+8192)));return btoa(chunks.join(""))}
const encode=s=>b64(new TextEncoder().encode(s)), decode=s=>new TextDecoder().decode(Uint8Array.from(atob(s),x=>x.charCodeAt(0)));
function items(id){return [...$(id).files].filter(f=>f.name.toLowerCase().endsWith(".srt"))}
function relative(f){return f.webkitRelativePath.split("/").slice(1).join("/")}
function csv(v){return '"'+String(v).replaceAll('"','""')+'"'}
function template(folder,map){stale();$(map).value=header+"\n"+items(folder).map(f=>[relative(f),"","","subtitles","","include",""].map(csv).join(",")).join("\n")}
async function build(){let meta={cut:$("cut").value.trim(),baseline_id:$("baseId").value.trim(),incoming_id:$("newId").value.trim(),mode:$("mode").value};
if(demoData)return {...demoData.payload,...meta,baseline:{...demoData.payload.baseline,mapping:encode($("baseMap").value)},incoming:{...demoData.payload.incoming,mapping:encode($("newMap").value)}};
let c=$("contract").files[0];if(!c||c.size>1000000)throw Error("请选择不超过 1 MB 的合同 JSON");
let total=c.size;let batches=[];for(const [folder,mapping] of [["baseFiles","baseMap"],["newFiles","newMap"]]){let fs=items(folder), m=$ (mapping).value,size=new TextEncoder().encode(m).length;if(!fs.length||fs.length>3000||!size||size>1000000)throw Error("请选择两批次文件并填写不超过 1 MB 的映射 CSV");total+=size;for(const f of fs){if(f.size>4000000)throw Error("单个字幕超过 4 MB");total+=f.size}
if(total>20*1024*1024)throw Error("合计超过 20 MB");batches.push({fs,m})}
async function pack(b){let files=[];for(const f of b.fs)files.push({path:relative(f),data:b64(await f.arrayBuffer())});return {files,mapping:encode(b.m)}}
return {contract:b64(await c.arrayBuffer()),...meta,baseline:await pack(batches[0]),incoming:await pack(batches[1])}}
async function post(route,value){const r=await fetch(route,{method:"POST",headers:{"Content-Type":"application/json","X-ReelQC-Token":TOKEN},body:JSON.stringify(value),credentials:"same-origin",cache:"no-store"});const data=await r.json();if(!r.ok)throw Error(data.error||"请求失败");return data}
function tr(values,kind=""){const row=document.createElement("tr");for(const val of values){const cell=document.createElement("td");cell.textContent=val??"—";row.append(cell)}if(kind)row.lastChild.className=kind.toLowerCase();return row}
const issueNames={duplicate_slot:"重复轨",exact_locale_required:"需确认精确语种",declared_cut_mismatch:"声明剪辑版本不符",unknown_episode:"未知集数",file_not_found:"文件不存在",unmapped_input:"未映射文件",duplicate_mapping:"重复映射",exclusion_needs_reason:"排除原因缺失",unsupported_track:"不支持的轨道类型",explicit_action_required:"需明确采用或排除"};
const transitionNames={fixed:"已解除检测问题",missing:"仍缺失",unchanged:"未变化",newly_supplied:"补交",rechecked_clear:"重检无问题",replaced_clear:"已替换",needs_review:"需复核",rechecked_changed:"重检结果变化"};
function showPreview(r){$("previewPanel").hidden=false;$("demoFixHere").hidden=!demoData||r.status==="MAPPED";$("previewRows").replaceChildren();for(const [side,name] of [["baseline","初交"],["incoming","复交"]])for(const t of r[side].rows){let row=tr([name,t.path,[t.episode,t.locale].filter(Boolean).join(" / "),t.declared_cut,t.status,[...(t.issues||[]).map(x=>issueNames[x]||x),t.note].filter(Boolean).join("；")]);row.children[4].className=t.status.toLowerCase();$("previewRows").append(row)}$("previewSummary").textContent=r.status==="MAPPED"?"映射已清楚，可以确认并复查。":"映射待确认，不能进行复交比较。请修正冲突或明确排除原因。";confirmed=r.status==="MAPPED"?r.fingerprint:null;$("previewPanel").scrollIntoView({block:"start",behavior:"smooth"})}
function showReport(r){output=r;const sem=r.report.semantic_review,semErr=r.report.semantic_error;$("semanticResult").hidden=!sem&&!semErr;
if(sem){const s=sem.summary;$("semanticResult").textContent="附加本地 AI 复核：评分 "+s.model_scored+" / "+s.total_windows+" 窗口，待人工复核 "+s.review_windows+"；跳过轨对 "+s.skipped_track_pairs+"，因上限未扫描 "+s.omitted_by_limit+"。查看导出验收单获取时间定位和依据。"}
else if(semErr)$("semanticResult").textContent="AI 复核未完成；规则验收结果保持不变。请检查模型配置。";
$("reportPanel").hidden=false;const s=r.report.summary;$("reportSummary").textContent=(demoData?"合成示例 · ":"")+r.report.base_batch+" → "+r.report.incoming_batch+" ｜ "+(r.report.mode==="patch"?"增量复交":"全量复交");$("decision").textContent=r.report.status;$("decision").className=r.report.status.toLowerCase();$("presence").textContent=s.effective_present+" / "+s.slots;$("fixed").textContent=s.transitions.fixed||0;$("blocking").textContent=s.blockers;$("scope").textContent="仅技术复查；映射与剪辑版本均为操作员声明。未验证翻译、实际画面版本或最终上线；清单不是认证凭证。";$("changes").replaceChildren();for(const t of r.report.changes){let row=tr([t.episode,t.language,transitionNames[t.transition]||t.transition,t.previous_status,t.current_status,t.prior_findings.map(f=>f.code).join(", "),t.current_findings.map(f=>f.code).join(", ")]);row.children[4].className=t.current_status.toLowerCase();$("changes").append(row)}$("reportPanel").scrollIntoView({block:"start",behavior:"smooth"})}
async function preview(){stale();lock(true);try{msg("在本机读取文件并预览映射…");showPreview(await post("/intake-preview",await build()));msg(confirmed?"映射可确认。":"有未解决冲突，请先修正。",!confirmed)}catch(e){msg(e.message,true)}finally{lock(false)}}
$("preview").onclick=preview;
$("reconcile").onclick=async()=>{if(!confirmed)return;lock(true);try{msg("正在重新校验已确认的映射与复交文件…");const payload=await build();showReport(await post("/intake-compare",{...payload,fingerprint:confirmed,semantic:$("semanticOpt").checked}));msg("复交复查完成；请查看仍未解除的阻断。")}catch(e){stale();msg(e.message,true)}finally{lock(false)}};
$("demo").onclick=async()=>{lock(true);try{demoData=await post("/intake-demo",{});const p=demoData.payload;$("cut").value=p.cut;$("baseId").value=p.baseline_id;$("newId").value=p.incoming_id;$("mode").value=p.mode;$("baseCount").textContent="合成示例 · "+p.baseline.files.length+" 个文件";$("newCount").textContent="合成示例 · "+p.incoming.files.length+" 个文件";$("baseMap").value=decode(p.baseline.mapping);$("newMap").value=decode(p.incoming.mapping);$("demoFix").hidden=false;await preview()}catch(e){msg(e.message,true)}finally{lock(false)}};
$("demoFixHere").onclick=$("demoFix").onclick=async()=>{if(!demoData)return;$("baseMap").value=decode(demoData.confirmed_mapping);await preview()};
$("editMapping").onclick=()=>{$("inputs").scrollIntoView({block:"start",behavior:"smooth"});$("baseMap").focus({preventScroll:true})};
$("real").onclick=()=>{demoData=null;for(const id of ["contract","baseFiles","newFiles","baseCsv","newCsv"])$(id).value="";$("baseMap").value=header+"\n";$("newMap").value=header+"\n";$("baseCount").textContent="尚未选择";$("newCount").textContent="尚未选择";$("demoFix").hidden=true;stale();lock(false);msg("请选择实际合同和两个交付目录。")};
for(const [folder,map,count,csvFile,button] of [["baseFiles","baseMap","baseCount","baseCsv","baseTemplate"],["newFiles","newMap","newCount","newCsv","newTemplate"]]){$(folder).onchange=()=>{stale();$(count).textContent=items(folder).length+" 个 SRT 文件";template(folder,map)};$(button).onclick=()=>{if(demoData){msg("切换实际文件后生成空映射。");return}template(folder,map)};$(csvFile).onchange=async()=>{stale();let f=$(csvFile).files[0];if(f&&f.size<=1000000)$(map).value=await f.text();else msg("CSV 超出 1 MB 或未选择。",true)}}
for(const id of ["contract","cut","baseId","newId","mode","baseMap","newMap"])$(id).addEventListener("input",stale);
function save(name,mime,data){if(!output)return;let a=document.createElement("a"),u=URL.createObjectURL(new Blob([data],{type:mime}));a.href=u;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),1000)}
$("exportHtml").onclick=()=>save("reelqc-intake-receipt.html","text/html;charset=utf-8",output.html);
$("exportJson").onclick=()=>save("reelqc-intake-receipt.json","application/json;charset=utf-8",JSON.stringify(output.report,null,2));
$("baseMap").value=header+"\n";$("newMap").value=header+"\n";
</script></body></html>"""
