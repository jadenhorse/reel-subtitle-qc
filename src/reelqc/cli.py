import argparse
import sys
from pathlib import Path
from .core import audit,load_json,QCError
from .demo import create_demo
from .report import write_reports
from .setup import starter_contract, draft_receipt, save_json


def main(argv=None):
    p=argparse.ArgumentParser(description="Offline multilingual subtitle delivery QC")
    from . import __version__
    p.add_argument("--version", action="version", version=f"ReelQC {__version__}")
    sub=p.add_subparsers(dest="command",required=True)
    demo=sub.add_parser("demo",help="Generate an original synthetic delivery + reports")
    demo.add_argument("--out",type=Path,required=True)
    run=sub.add_parser("audit",help="Check local subtitle directory against a delivery contract")
    run.add_argument("--root",type=Path,required=True)
    run.add_argument("--contract",type=Path,required=True)
    run.add_argument("--receipt",type=Path)
    run.add_argument("--out",type=Path,required=True)
    init=sub.add_parser("init",help="Create an editable example contract")
    init.add_argument("--series",required=True)
    init.add_argument("--episodes",type=int,required=True)
    init.add_argument("--source",required=True)
    init.add_argument("--languages",required=True,help="comma-separated language codes")
    init.add_argument("--revision")
    init.add_argument("--out",type=Path,required=True)
    rec=sub.add_parser("receipt",help="Supplier-side receipt draft (not provenance verification)")
    rec.add_argument("--root",type=Path,required=True)
    rec.add_argument("--contract",type=Path,required=True)
    rec.add_argument("--revision",required=True,help="supplier-declared revision")
    rec.add_argument("--out",type=Path,required=True)
    web=sub.add_parser("web",help="Launch the local browser workbench")
    web.add_argument("--port",type=int,default=8765)
    web.add_argument("--model-dir",type=Path,default=Path(".models/minilm"))
    snap=sub.add_parser("snapshot",help="Create a named batch manifest from local subtitle files")
    snap.add_argument("--root",type=Path,required=True)
    snap.add_argument("--contract",type=Path,required=True)
    snap.add_argument("--batch",required=True)
    snap.add_argument("--mode",choices=["baseline","patch","full"],default="baseline")
    snap.add_argument("--parent",type=Path)
    snap.add_argument("--out",type=Path,required=True)
    red=sub.add_parser("compare",help="Re-audit named baseline plus partial or full redelivery")
    red.add_argument("--base-root",type=Path,required=True)
    red.add_argument("--base-manifest",type=Path,required=True)
    red.add_argument("--incoming-root",type=Path,required=True)
    red.add_argument("--incoming-manifest",type=Path,required=True)
    red.add_argument("--contract",type=Path,required=True)
    red.add_argument("--out",type=Path,required=True)
    red_demo=sub.add_parser("redelivery-demo",help="Create synthetic redelivery examples")
    red_demo.add_argument("--out",type=Path,required=True)
    sem=sub.add_parser("semantic-audit",help="Optional offline MiniLM review of aligned subtitle windows")
    sem.add_argument("--root",type=Path,required=True)
    sem.add_argument("--contract",type=Path,required=True)
    sem.add_argument("--receipt",type=Path)
    sem.add_argument("--out",type=Path,required=True)
    sd=sub.add_parser("semantic-demo",help="Run local multilingual model on original synthetic data")
    sd.add_argument("--out",type=Path,required=True)
    for command in (sem,sd):
        command.add_argument("--model-dir",type=Path,default=Path(".models/minilm"))
        command.add_argument("--threshold",type=float,default=0.48)
        command.add_argument("--limit",type=int,default=500)
    radar=sub.add_parser("radar-market",help="Analyze fictional demo or authorized imported snapshots")
    radar.add_argument("--csv",type=Path)
    radar.add_argument("--out",type=Path,required=True)
    script=sub.add_parser("radar-script",help="Screen narrative signals in local text/SRT, optional model")
    script.add_argument("--file",type=Path,required=True)
    script.add_argument("--kind",choices=["srt","text"],required=True)
    script.add_argument("--out",type=Path,required=True)
    script.add_argument("--use-model",action="store_true")
    script.add_argument("--model-dir",type=Path,default=Path(".models/minilm"))
    args=p.parse_args(argv)
    try:
        if args.command=="radar-market":
            from .radar_web import market_bundle
            from .radar import MAX_CSV
            if args.csv and args.csv.stat().st_size>MAX_CSV: raise QCError("CSV exceeds 1 MB.")
            result=market_bundle(args.csv.read_text(encoding="utf-8-sig") if args.csv else None)
            result.pop("demo_script",None); result.pop("demo_script_en",None)
            save_json(args.out,result)
            print(f"{result['observations']} observations, {len(result['cohorts'])} cohorts; no hit prediction")
            return 0
        if args.command=="radar-script":
            from .radar import analyze_script,MAX_SCRIPT
            if args.file.stat().st_size>MAX_SCRIPT: raise QCError("Script exceeds 250 KB.")
            engine=None
            if args.use_model:
                from .semantic import LocalMiniLM
                engine=LocalMiniLM(args.model_dir)
            result=analyze_script(args.file.read_text(encoding="utf-8-sig"),args.kind,engine)
            save_json(args.out,result)
            print(f"{result['units']} units; {len(result['signals'])} narrative markers; no hit prediction")
            return 0
        if args.command in ("semantic-audit","semantic-demo"):
            from .semantic import LocalMiniLM,semantic_audit,semantic_html,validate_options
            validate_options(args.threshold,args.limit)
            engine=LocalMiniLM(args.model_dir)
            if args.command=="semantic-demo":
                from .semantic_demo import create_semantic_demo
                result=create_semantic_demo(args.out,engine,args.threshold,args.limit)
            else:
                result=semantic_audit(args.root,load_json(args.contract),engine,args.threshold,args.limit,
                                      receipt=load_json(args.receipt) if args.receipt else None)
                args.out.mkdir(parents=True,exist_ok=False)
                save_json(args.out/"semantic.json",result)
                (args.out/"semantic.html").write_text(semantic_html(result),encoding="utf-8")
            print(result["summary"])
            return 0
        if args.command=="snapshot":
            from .redelivery import snapshot
            save_json(args.out,snapshot(args.root,load_json(args.contract),args.batch,args.mode,
                                        load_json(args.parent) if args.parent else None))
            return 0
        if args.command=="compare":
            from .redelivery import compare,write_comparison
            report=compare(args.base_root,load_json(args.base_manifest),args.incoming_root,
                           load_json(args.incoming_manifest),load_json(args.contract))
            write_comparison(report,args.out)
            print(f'{report["status"]} | {report["summary"]}')
            return 0 if report["status"]=="CHECKED" else 1
        if args.command=="redelivery-demo":
            from .redelivery_demo import create_redelivery_demo
            r=create_redelivery_demo(args.out)
            print(f'{r["status"]} | {r["summary"]}')
            return 0
        if args.command=="web":
            from .web import main as web_main
            return web_main(["--port",str(args.port),"--model-dir",str(args.model_dir)])
        if args.command=="init":
            save_json(args.out,starter_contract(args.series,args.episodes,args.source,args.languages,args.revision))
            print("Starter contract created; edit the illustrative criteria before review.")
            return 0
        if args.command=="receipt":
            save_json(args.out,draft_receipt(args.root,load_json(args.contract),args.revision))
            print("Supplier receipt draft created; declared revision is not independently verified.")
            return 0
        if args.command=="demo":
            report=create_demo(args.out)
        else:
            report=audit(args.root,load_json(args.contract),load_json(args.receipt) if args.receipt else None)
            write_reports(report,args.out)
        s=report["summary"]
        print(f'{report["status"]} | tracks {s["present_tracks"]}/{s["expected_tracks"]} | blockers {s["blockers"]} | warnings {s["warnings"]}')
        if args.command=="demo": return 0
        return 1 if report["status"] in ("HOLD","REVIEW") else 0
    except (QCError,OSError,ValueError,TypeError,KeyError) as exc:
        print(f"reelqc: {exc}",file=sys.stderr)
        return 2
