"""Loopback-only browser UI for Reel Subtitle QC (standard library)."""

from __future__ import annotations

import argparse
import base64
import binascii
import csv
import hmac
import io
import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import re
import secrets
import tempfile

from .core import MAX_BYTES, MAX_TRACKS, QCError, audit, load_json, parse_contract
from .demo import create_demo
from .report import html_report, spreadsheet_safe


HOST = "127.0.0.1"
DEFAULT_PORT = 8765
MAX_BODY_BYTES = 30 * 1024 * 1024
MAX_TOTAL_BYTES = 20 * 1024 * 1024
MAX_JSON_BYTES = 1_000_000
TRACK_PATH = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}/[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.srt\Z")
CSV_FIELDS = ["severity", "episode", "language", "cue", "start_ms", "code", "detail"]


PAGE = """<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ReelQC · 短剧字幕交付质检</title>
<style>
:root{--bg:#f2f5f9;--ink:#182b3f;--muted:#62748b;--border:#dce5ef;--navy:#142b41;--accent:#1866b9;--alert:#a33244;--warn:#9a5c12;--pass:#167555}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC",sans-serif}button,input,select{font:inherit}button{cursor:pointer}
header{background:var(--navy);color:white}header>div{max-width:1200px;margin:auto;padding:22px 28px;display:flex;gap:20px;align-items:center;justify-content:space-between}.brand{font-size:20px;font-weight:780;letter-spacing:.025em}small{font-size:12px;color:var(--muted)}.tag{font-size:12px;color:#c4d8ea;border:1px solid #49627a;border-radius:20px;padding:5px 12px}
main{max-width:1200px;margin:auto;padding:32px 28px 64px}.eyebrow{font-size:12px;font-weight:800;letter-spacing:.13em;color:var(--accent)}h1{font-size:33px;line-height:1.3;letter-spacing:-.04em;margin:7px 0}h2{font-size:19px;margin:0 0 14px}p{color:var(--muted);margin:8px 0 15px}
.workspace{display:grid;grid-template-columns:1.12fr .88fr;gap:18px;margin:25px 0}.panel,.card,section{background:white;border:1px solid var(--border);border-radius:15px;padding:20px;box-shadow:0 3px 12px #2e405010}.field{display:block;margin:12px 0 18px}.field span{display:block;margin-bottom:7px;font-weight:650}input[type=file]{width:100%;background:#f8fafc;border:1px dashed #b9c9dc;padding:10px;border-radius:8px;color:#45566b}input::file-selector-button{background:#e5edf8;color:#184b83;border:0;border-radius:5px;padding:7px 12px;margin-right:12px;font-weight:600;cursor:pointer}
.actions{display:flex;align-items:center;flex-wrap:wrap;gap:9px}.primary,.secondary{padding:10px 15px;border-radius:8px;border:1px solid var(--accent);font-weight:650}.primary{background:var(--accent);color:white}.secondary{background:white;color:var(--accent);border-color:#c2d5ec}button:hover{filter:brightness(.96)}button:disabled{opacity:.45;cursor:wait}.note{padding:14px;border-radius:10px;background:#edf4fc;color:#315978;font-size:13px}.example{background:#182b3f;color:#edf5ff;margin:14px 0;padding:12px 16px;border-radius:10px;font:13px/1.6 ui-monospace,SFMono-Regular,Consolas,monospace;white-space:pre-wrap}.muted{color:var(--muted);font-size:13px}
#status{padding:12px 15px;background:#e9f2fa;border-radius:10px;margin:18px 0;white-space:pre-wrap}#status.error{background:#fae9ea;color:var(--alert)}[hidden]{display:none!important}
.result-head{display:flex;gap:16px;justify-content:space-between;align-items:center;flex-wrap:wrap}.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:16px 0}.card{padding:16px}.card span{color:var(--muted);font-size:13px}.card strong{display:block;font-size:29px;line-height:1.4;margin-top:5px}.hold,.blocker{color:var(--alert)}.review,.warning{color:var(--warn)}.checked{color:var(--pass)}
section{margin:15px 0;overflow:hidden}.scroll{overflow:auto;max-height:450px}table{border-collapse:collapse;width:100%;min-width:690px}th,td{padding:10px 9px;border-bottom:1px solid #ebf0f5;text-align:left;vertical-align:top;overflow-wrap:anywhere}th{position:sticky;top:0;background:#f6f9fc;color:var(--muted);font-size:12px}tr:last-child td{border:0}.toolbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:10px 0}.toolbar input,.toolbar select{border:1px solid var(--border);border-radius:8px;background:white;padding:7px 9px}#search{min-width:180px}.empty{text-align:center;color:var(--muted);padding:24px}footer{margin-top:20px;color:var(--muted);font-size:13px}
@media(max-width:720px){.workspace{grid-template-columns:1fr}.cards{grid-template-columns:repeat(2,1fr)}header>div,main{padding-left:16px;padding-right:16px}h1{font-size:27px}}
</style>
</head><body>
<header><div><div class="brand">REELQC <span style="font-weight:400;color:#9dbbd6">/ Subtitle QC</span></div><div><a href="/intake" style="color:#c4d8ea;margin-right:12px">复交验收 ↗</a><a href="/semantic" style="color:#c4d8ea;margin-right:12px">AI 语义复核 ↗</a><span class="tag">● 仅本地 · 无 API 密钥</span></div></div></header>
<main>
<div class="eyebrow">MULTILINGUAL DELIVERY CONTROL</div>
<div class="rq-title"><div><h1>单批质检</h1><p>检查字幕交付完整性、版本与时间轴规则。</p></div><div class="rq-btns"><button class="rq-btn outline" id="demo">__ICON_PLAY__ 合成演示</button><button class="primary rq-btn" id="audit">__ICON_RUN__ 运行质检</button></div></div>
<div class="rq-file-grid rq-audit-grid">
<label><span>字幕目录</span><span class="rq-picker">__ICON_FOLDER__<span class="rq-file-name" id="folderHint">选择标准字幕目录</span>__ICON_FOLDER_END__<input id="folder" type="file" webkitdirectory multiple aria-label="字幕目录"></span></label>
<label><span>交付合同 JSON</span><span class="rq-picker">__ICON_FILE__<span class="rq-file-name" id="auditContractName">选择合同文件</span>__ICON_FOLDER_END__<input id="contract" type="file" accept=".json,application/json" aria-label="交付合同 JSON"></span></label>
<label><span>供应商收据（选填）</span><span class="rq-picker">__ICON_FILE__<span class="rq-file-name" id="auditReceiptName">选择收据文件</span>__ICON_FOLDER_END__<input id="receipt" type="file" accept=".json,application/json" aria-label="供应商收据 JSON"></span></label>
<button class="secondary rq-btn" id="template">__ICON_DOWNLOAD__ 下载合同模板</button>
</div>
<details class="rq-rule-details"><summary>__ICON_INFO__ 查看文件结构与规则</summary><div class="rq-rule-content"><div class="example">delivery/
  EP001/
    zh.srt
    en.srt
    ja.srt
  EP002/
    zh.srt
    en.srt
    ja.srt</div><div><p><b>阻断：</b>缺轨、格式错误、时间轴重叠、版本矛盾、文件完整性错误。</p><p><b>复核：</b>阅读速度、行长、原文时间覆盖率、词表候选问题。</p><p class="muted">合同有 expected_revision 时需提供收据。仅处理本地目录中 SRT 文件；总计 20 MB，单轨 4 MB，上限 3,000 轨。</p></div></div></details>
<div id="auditEmpty" class="rq-blank">__ICON_AI__<h2>尚未运行质检</h2><p>选择字幕目录、合同与可选收据，或加载合成演示，查看缺交与规则问题。</p><button id="auditStartDemo" class="rq-btn outline">__ICON_PLAY__ 体验合成案例</button></div>
<div id="status" role="status" aria-live="polite" hidden></div>
<div id="result" hidden>
<div class="result-head"><div><h2 style="margin-bottom:2px">03 / 验收结果</h2><p id="series" style="margin:0"></p></div><div class="actions"><button class="secondary" id="exportHTML">导出 HTML</button><button class="secondary" id="exportJSON">导出 JSON</button><button class="secondary" id="exportCSV">导出 CSV</button></div></div>
<div class="cards"><div class="card"><span>交付状态</span><strong id="decision"></strong></div><div class="card"><span>实收 / 应交轨数</span><strong id="tracksCount"></strong></div><div class="card"><span>阻断项</span><strong id="blockers" class="hold"></strong></div><div class="card"><span>复核项</span><strong id="warnings" class="review"></strong></div></div>
<section><h2>剧集 × 语言交付矩阵</h2><div class="scroll"><table><thead><tr><th>集数</th><th>语种</th><th>版本</th><th>字幕条数</th><th>阻断</th><th>复核</th><th>状态</th></tr></thead><tbody id="matrix"></tbody></table></div></section>
<section><h2>问题复核队列</h2><div class="toolbar"><label>级别 <select id="severity"><option value="">全部</option><option value="blocker">阻断</option><option value="warning">复核</option></select></label><label>搜索 <input id="search" placeholder="集数、语种、问题代码"></label><span class="muted" id="findCount"></span></div><div class="scroll"><table><thead><tr><th>级别</th><th>集数</th><th>语种</th><th>时间</th><th>问题代码</th><th>说明</th></tr></thead><tbody id="findings"></tbody></table></div></section>
<div class="note" id="scope"></div>
</div>
<footer>ReelQC · 仅结构与启发式质检；CHECKED 不代表翻译质量、音画同步或最终人工验收通过。报告不含字幕原文，但可能包含项目标识及哈希，分享前请检查。</footer>
</main>
<script nonce="__NONCE__">
"use strict";
const TOKEN="__TOKEN__", MAX_RAW=20*1024*1024, MAX_TRACK=4000000, MAX_JSON=1000000;
const $=id=>document.getElementById(id);
let current=null;
function notice(text,error=false){$("status").hidden=false;$("status").className=error?"error":"";$("status").textContent=text}
function busy(on){$("audit").disabled=on;$("demo").disabled=on;$("auditStartDemo").disabled=on}
function download(name,type,text){const url=URL.createObjectURL(new Blob([text],{type}));const a=document.createElement("a");a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1500)}
function b64(buf){const bytes=new Uint8Array(buf);let chunks=[];for(let i=0;i<bytes.length;i+=8192)chunks.push(String.fromCharCode(...bytes.subarray(i,i+8192)));return btoa(chunks.join(""))}
async function encoded(file){return b64(await file.arrayBuffer())}
function tc(row,values){for(const val of values){const td=document.createElement("td");td.textContent=val===null||val===undefined?"—":String(val);row.append(td)}}
function time(ms){if(ms===null||ms===undefined)return "—";let n=ms/1000,h=Math.floor(n/3600),m=Math.floor(n/60)%60,s=Math.floor(n)%60;return [h,m,s].map(v=>String(v).padStart(2,"0")).join(":")+"."+String(ms%1000).padStart(3,"0")}
function display(data){current=data;const r=data.report,s=r.summary;
$("result").hidden=false;$("auditEmpty").hidden=true;$("series").textContent=r.series_id+" · "+s.episodes+" 集 / "+s.languages+" 语种";
$("decision").textContent=r.status;$("decision").className=r.status.toLowerCase();$("tracksCount").textContent=s.present_tracks+" / "+s.expected_tracks;$("blockers").textContent=s.blockers;$("warnings").textContent=s.warnings;$("scope").textContent=r.scope;
$("matrix").replaceChildren();for(const t of r.tracks){const tr=document.createElement("tr");tc(tr,[t.episode,t.language,t.revision,t.cue_count,t.blockers,t.warnings,t.status]);tr.lastChild.className=t.status.toLowerCase();$("matrix").append(tr)}
$("findings").replaceChildren();for(const f of r.findings){const tr=document.createElement("tr");tr.dataset.severity=f.severity;tc(tr,[f.severity,f.episode,f.language,time(f.start_ms),f.code,f.detail]);tr.firstChild.className=f.severity;$("findings").append(tr)}
$("severity").value="";$("search").value="";filter();}
function filter(){const s=$("severity").value,q=$("search").value.trim().toLowerCase();let n=0;for(const tr of $("findings").children){tr.hidden=Boolean((s&&s!==tr.dataset.severity)||(q&&!tr.textContent.toLowerCase().includes(q)));if(!tr.hidden)n++}$("findCount").textContent=n+" 项"}
async function request(endpoint,payload){busy(true);$("result").hidden=true;$("auditEmpty").hidden=true;current=null;notice("正在本机运行，请稍候…");try{
const response=await fetch(endpoint,{method:"POST",headers:{"Content-Type":"application/json","X-ReelQC-Token":TOKEN},body:JSON.stringify(payload),credentials:"same-origin",cache:"no-store"});
const data=await response.json();if(!response.ok)throw new Error(data.error||"质检失败");display(data);if(endpoint==="/demo"){$("folderHint").textContent="合成示例 / 11 条字幕轨";$("auditContractName").textContent="合成合同";$("auditReceiptName").textContent="合成收据"}notice(endpoint==="/demo"?"合成演示已完成；示例数据不是实际客户素材。":"质检完成。请按问题列表复核后再决定是否验收。");
}catch(err){$("auditEmpty").hidden=false;notice("未完成："+err.message,true)}finally{busy(false)}}
$("folder").addEventListener("change",()=>{const count=[...$("folder").files].filter(f=>f.name.toLowerCase().endsWith(".srt")).length;$("folderHint").textContent="已选 "+count+" 个 SRT 文件";});
$("audit").addEventListener("click",async()=>{const files=[...$("folder").files].filter(f=>f.name.toLowerCase().endsWith(".srt")),contract=$("contract").files[0],receipt=$("receipt").files[0];try{
if(!files.length||!contract)throw new Error("请选择含 SRT 文件的目录与合同 JSON");
if(files.length>3000)throw new Error("SRT 文件数超过 3000");if(contract.size>MAX_JSON||(receipt&&receipt.size>MAX_JSON))throw new Error("JSON 文件超过 1 MB");
let bytes=contract.size+(receipt?receipt.size:0);for(const f of files){if(f.size>MAX_TRACK)throw new Error("有 SRT 文件超过 4 MB");bytes+=f.size}if(bytes>MAX_RAW)throw new Error("总数据超过 20 MB");
busy(true);notice("正在读取选中的文件…");
let tracks=[];for(const f of files){const parts=f.webkitRelativePath.split("/");if(parts.length!==3)throw new Error("文件夹结构必须是 delivery/EP001/en.srt，不能多嵌套或少一层");tracks.push({path:parts.slice(1).join("/"),data:await encoded(f)})}
await request("/audit",{tracks,contract:await encoded(contract),receipt:receipt?await encoded(receipt):null});
}catch(err){notice("未完成："+err.message,true);busy(false)}});
$("demo").addEventListener("click",()=>request("/demo",{}));$("auditStartDemo").addEventListener("click",()=>request("/demo",{}));
$("contract").onchange=()=>{$("auditContractName").textContent=$("contract").files[0]?.name||"选择合同文件"};$("receipt").onchange=()=>{$("auditReceiptName").textContent=$("receipt").files[0]?.name||"选择收据文件"};
$("template").addEventListener("click",()=>download("contract-template.json","application/json;charset=utf-8",JSON.stringify({schema:"reelqc-contract-1",series_id:"my-series",episodes:["EP001","EP002"],source_language:"zh",expected_revision:null,languages:{zh:{max_cps:12,max_lines:2,max_line_chars:18},en:{max_cps:20,max_lines:2,max_line_chars:42},ja:{max_cps:12,max_lines:2,max_line_chars:20}},episode_duration_ms:{},min_source_coverage:0.65,glossary:[]},null,2)));
$("severity").addEventListener("change",filter);$("search").addEventListener("input",filter);
$("exportHTML").addEventListener("click",()=>download("reelqc-report.html","text/html;charset=utf-8",current.html));
$("exportJSON").addEventListener("click",()=>download("reelqc-report.json","application/json;charset=utf-8",JSON.stringify(current.report,null,2)));
$("exportCSV").addEventListener("click",()=>download("reelqc-findings.csv","text/csv;charset=utf-8",current.csv));
</script></body></html>"""


def decode_upload(value: object, max_size: int) -> bytes:
    if not isinstance(value, str) or len(value) > 4 * ((max_size + 2) // 3):
        raise QCError("Upload is missing or exceeds its size limit.")
    try:
        raw = base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise QCError("Invalid base64 upload.") from exc
    if len(raw) > max_size:
        raise QCError("Upload exceeds its size limit.")
    return raw


def parse_body(raw: bytes) -> dict:
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise QCError("Duplicate JSON key.")
            result[key] = value
        return result
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise QCError("Invalid request JSON.") from exc
    if not isinstance(value, dict):
        raise QCError("Expected a JSON object.")
    return value


def run_upload(payload: dict, *, semantic_engine=None, threshold=0.48, limit=500) -> dict:
    if set(payload) != {"contract", "receipt", "tracks"}:
        raise QCError("Expected contract, receipt and tracks fields.")
    tracks = payload["tracks"]
    if not isinstance(tracks, list) or not tracks or len(tracks) > MAX_TRACKS:
        raise QCError("Select 1–3000 subtitle files.")
    contract_raw = decode_upload(payload["contract"], MAX_JSON_BYTES)
    receipt_raw = decode_upload(payload["receipt"], MAX_JSON_BYTES) if payload["receipt"] is not None else None
    total = len(contract_raw) + (len(receipt_raw) if receipt_raw is not None else 0)
    seen = set()
    # All paths are derived from validated relative IDs, never client filesystem paths.
    with tempfile.TemporaryDirectory(prefix="reelqc-local-") as temp:
        base = Path(temp)
        delivery = base / "delivery"
        delivery.mkdir()
        (base / "contract.json").write_bytes(contract_raw)
        contract = load_json(base / "contract.json")
        parsed_contract = parse_contract(contract)
        expected_folders = {name.casefold(): name for name in parsed_contract["episodes"]}
        expected_languages = {name.casefold(): name for name in parsed_contract["languages"]}
        if (len(expected_folders) != len(parsed_contract["episodes"])
                or len(expected_languages) != len(parsed_contract["languages"])):
            raise QCError("Contract IDs cannot differ only in letter case.")
        folder_spelling = dict(expected_folders)
        if receipt_raw is not None:
            (base / "receipt.json").write_bytes(receipt_raw)
            receipt = load_json(base / "receipt.json")
        else:
            receipt = None
        for entry in tracks:
            if not isinstance(entry, dict) or set(entry) != {"path", "data"}:
                raise QCError("Invalid track entry.")
            path = entry["path"]
            if not isinstance(path, str) or not TRACK_PATH.fullmatch(path):
                raise QCError("Tracks must use EP001/en.srt-style relative paths.")
            folder, filename = path.split("/")
            canonical = folder_spelling.setdefault(folder.casefold(), folder)
            lang = filename[:-4]
            if canonical != folder or expected_languages.get(lang.casefold(), lang) != lang:
                raise QCError("Track spelling must match contract IDs exactly.")
            # Case-fold to avoid aliasing files on a case-insensitive filesystem.
            if path.casefold() in seen:
                raise QCError("Duplicate track path.")
            seen.add(path.casefold())
            data = decode_upload(entry["data"], MAX_BYTES)
            total += len(data)
            if total > MAX_TOTAL_BYTES:
                raise QCError("Total upload exceeds 20 MB.")
            dest = delivery / path
            dest.parent.mkdir(exist_ok=True)
            # Exclusive creation prevents overwrites even on case-insensitive systems.
            with dest.open("xb") as target:
                target.write(data)
        report = audit(delivery, contract, receipt)
        if semantic_engine is not None:
            from .semantic import semantic_audit
            return {"structural":report,"semantic":semantic_audit(delivery,contract,semantic_engine,
                      threshold,limit,structural_report=report)}
        return report


def report_bundle(report: dict) -> dict:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS, lineterminator="\n")
    writer.writeheader()
    for row in report["findings"]:
        writer.writerow({field: spreadsheet_safe(row[field]) for field in CSV_FIELDS})
    return {"report": report, "html": html_report(report), "csv": "\ufeff" + stream.getvalue()}


class LocalServer(HTTPServer):
    allow_reuse_address = True

    def __init__(self, port: int = DEFAULT_PORT, model_dir=Path(".models/minilm")):
        self.model_dir = Path(model_dir).resolve()
        self.semantic_engine = None
        self.token = secrets.token_urlsafe(32)
        super().__init__((HOST, port), Handler)
        self.origin = f"http://{HOST}:{self.server_port}"
        self.host_header = f"{HOST}:{self.server_port}"

    def get_semantic_engine(self):
        if self.semantic_engine is None:
            from .semantic import LocalMiniLM
            self.semantic_engine = LocalMiniLM(self.model_dir)
        return self.semantic_engine

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(15)
        return connection, address


class Handler(BaseHTTPRequestHandler):
    server_version = "ReelQC"
    sys_version = ""
    protocol_version = "HTTP/1.0"

    def log_message(self, *_):
        # Never log filenames or request content.
        pass

    def send_data(self, status, mime, body, csp="default-src 'none'; frame-ancestors 'none'"):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", csp)
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass

    def reply_json(self, status, obj):
        body = json.dumps(obj, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_data(status, "application/json; charset=utf-8", body)

    def error_json(self, status, text):
        self.reply_json(status, {"error": text})

    def allowed_host(self):
        return self.headers.get_all("Host") == [self.server.host_header]

    def do_GET(self):
        if not self.allowed_host():
            return self.error_json(HTTPStatus.FORBIDDEN, "Use the printed loopback URL.")
        route, _, query = self.path.partition("?")
        if route not in ("/", "/intake", "/semantic", "/radar"):
            return self.error_json(HTTPStatus.NOT_FOUND, "Not found.")
        if query and query not in ("lang=en", "lang=zh"):
            return self.error_json(HTTPStatus.BAD_REQUEST, "Unsupported language query.")
        # Explicit query wins, otherwise preserve Chinese browsers and use English for other browser locales.
        preferred = self.headers.get("Accept-Language", "").split(",", 1)[0].lower()
        language = query[-2:] if query else ("zh" if not preferred or preferred.startswith("zh") else "en")
        nonce = secrets.token_urlsafe(18)
        from .intake_web import PAGE as INTAKE_PAGE
        from .semantic_web import PAGE as SEMANTIC_PAGE
        from .radar_web import PAGE as RADAR_PAGE
        template = {"/":PAGE,"/intake":INTAKE_PAGE,"/semantic":SEMANTIC_PAGE,"/radar":RADAR_PAGE}[route]
        from .ui_theme import render_shell
        page = render_shell(template,route,language).replace("__TOKEN__", self.server.token).replace("__NONCE__", nonce)
        csp = f"default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-{nonce}'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
        self.send_data(HTTPStatus.OK, "text/html; charset=utf-8", page.encode("utf-8"), csp)

    def do_POST(self):
        if not self.allowed_host() or self.headers.get_all("Origin") != [self.server.origin]:
            return self.error_json(HTTPStatus.FORBIDDEN, "Loopback origin required.")
        tokens = self.headers.get_all("X-ReelQC-Token")
        if not tokens or len(tokens) != 1 or not hmac.compare_digest(tokens[0].encode("utf-8"), self.server.token.encode("utf-8")):
            return self.error_json(HTTPStatus.FORBIDDEN, "Reload the local page.")
        if self.path not in ("/audit", "/demo", "/intake-preview", "/intake-compare", "/intake-demo", "/semantic-demo", "/semantic-audit", "/semantic-status", "/radar-market", "/radar-script"):
            return self.error_json(HTTPStatus.NOT_FOUND, "Not found.")
        if self.headers.get_all("Content-Type") != ["application/json"] or self.headers.get("Transfer-Encoding"):
            return self.error_json(HTTPStatus.BAD_REQUEST, "Expected JSON with a bounded Content-Length.")
        lengths = self.headers.get_all("Content-Length")
        if not lengths or len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,9}", lengths[0]):
            return self.error_json(HTTPStatus.BAD_REQUEST, "Invalid Content-Length.")
        length = int(lengths[0])
        if length > MAX_BODY_BYTES:
            return self.error_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Request exceeds 30 MB.")
        try:
            raw = self.rfile.read(length)
            if len(raw) != length:
                raise QCError("Incomplete request.")
            payload = parse_body(raw)
            if self.path.startswith("/radar-"):
                from .radar_web import handle_radar
                self.reply_json(HTTPStatus.OK, handle_radar(self.server,self.path,payload))
                return
            if self.path.startswith("/semantic-"):
                from .semantic_web import handle_semantic
                self.reply_json(HTTPStatus.OK, handle_semantic(self.server,self.path,payload))
                return
            if self.path.startswith("/intake-"):
                from .intake_web import run_intake, synthetic_payload
                if self.path == "/intake-demo":
                    if payload: raise QCError("Demo accepts an empty object.")
                    self.reply_json(HTTPStatus.OK, synthetic_payload())
                else:
                    self.reply_json(HTTPStatus.OK, run_intake(payload, compare_now=self.path == "/intake-compare", semantic_engine_factory=self.server.get_semantic_engine))
                return
            if self.path == "/demo":
                if payload:
                    raise QCError("Demo accepts an empty object.")
                with tempfile.TemporaryDirectory(prefix="reelqc-demo-") as temp:
                    report = create_demo(Path(temp) / "synthetic")
            else:
                report = run_upload(payload)
            self.reply_json(HTTPStatus.OK, report_bundle(report))
        except QCError as exc:
            self.error_json(HTTPStatus.BAD_REQUEST, str(exc))
        except (ValueError, OSError, TypeError, KeyError, RecursionError):
            # No traceback, private file paths or malformed request data in responses.
            self.error_json(HTTPStatus.BAD_REQUEST, "Invalid, unreadable or unsupported input.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local browser-based Reel Subtitle QC")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Loopback port (0 selects an available port)")
    parser.add_argument("--model-dir", type=Path, default=Path(".models/minilm"), help="Local pinned MiniLM weights directory")
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("port must be between 0 and 65535")
    try:
        with LocalServer(args.port,args.model_dir) as server:
            print(f"ReelQC local workbench: {server.origin}/ (Ctrl-C to stop)", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
    except OSError:
        parser.exit(2, "Unable to bind the loopback port. Choose a different --port.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
