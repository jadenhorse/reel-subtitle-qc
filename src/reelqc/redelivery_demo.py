"""Invented before/after packages for the local buyer workflow."""
from pathlib import Path
from .demo import srt
from .redelivery import snapshot, compare, write_comparison
from .setup import save_json


def create_redelivery_demo(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    a=out/"baseline";a.mkdir()
    b=out/"incoming";b.mkdir()
    c={"schema":"reelqc-contract-1","series_id":"synthetic-redelivery",
       "episodes":["E01","E02"],"source_language":"en-US",
       "languages":{"en-US":{"max_cps":20},"es-419":{"max_cps":20}}}
    def write(root,episode,lang,cues):
        folder=root/episode;folder.mkdir(exist_ok=True)
        (folder/(lang+".srt")).write_text(srt(cues),encoding="utf-8")
    write(a,"E01","en-US",[(0,2000,"Hello."),(3000,5000,"Come in.")])
    write(a,"E01","es-419",[(0,3500,"Hola."),(3000,5000,"Pasa.")])
    write(a,"E02","en-US",[(0,2000,"Wait here.")])
    write(b,"E01","es-419",[(0,2000,"Hola."),(3000,5000,"Pasa.")])
    write(b,"E02","es-419",[(0,2000,"Espera aquí.")])
    ma=snapshot(a,c,"A");mb=snapshot(b,c,"B",mode="patch",parent=ma)
    for name,v in [("contract.json",c),("baseline.json",ma),("incoming.json",mb)]:
        save_json(out/name,v)
    report=compare(a,ma,b,mb,c)
    report["scope"]="SYNTHETIC EXAMPLE ONLY. "+report["scope"]
    write_comparison(report,out/"report")
    return report
