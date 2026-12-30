"""Synthetic multilingual examples; no customer content and no accuracy benchmark."""
from pathlib import Path

from .demo import srt
from .semantic import semantic_audit, semantic_html
from .setup import save_json


def create_fixture(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    root = out / "delivery"
    ep = root / "E01"
    ep.mkdir(parents=True)
    c = {"schema":"reelqc-contract-1","series_id":"synthetic-semantic-review",
         "episodes":["E01"],"source_language":"en-US",
         "languages":{k:{"max_cps":30,"max_lines":3,"max_line_chars":100} for k in ("en-US","zh-CN","pt-BR")},
         "min_source_coverage":0.65}
    tracks = {
        "en-US":[(0,3000,"The police are looking for my brother."),
                 (4000,7000,"I left the keys under the kitchen table."),
                 (8000,11000,"The company has frozen our bank account."),
                 (12000,15000,"Please call the doctor immediately."),
                 (16000,20000,"Meet me at the station tomorrow morning."),
                 (21000,24000,"Pay me 500 dollars before Friday.")],
        "zh-CN":[(0,3000,"警察正在寻找我的哥哥。"),
                 (4000,7000,"我把钥匙放在厨房的桌子下面。"),
                 (8000,11000,"我昨天买了一辆蓝色自行车。"),
                 (16000,18000,"在车站等我。"),
                 (18000,20000,"明天上午。"),
                 (21000,24000,"周五前付给我50美元。")],
        "pt-BR":[(0,3000,"A polícia está procurando meu irmão."),
                 (4000,7000,"Deixei as chaves embaixo da mesa da cozinha."),
                 (8000,11000,"A empresa congelou nossa conta bancária."),
                 (12000,15000,"Por favor, chame o médico imediatamente."),
                 (16000,20000,"Encontre-me na estação amanhã de manhã."),
                 (21000,24000,"Pague-me 500 dólares antes de sexta-feira.")]
    }
    for language,cues in tracks.items():
        (ep / (language+".srt")).write_text(srt(cues),encoding="utf-8")
    save_json(out / "contract.json", c)
    return root, c


def create_semantic_demo(out, embedder, threshold, limit):
    out=Path(out)
    root,c=create_fixture(out)
    report=semantic_audit(root,c,embedder,threshold,limit)
    report["scope"]="SYNTHETIC EXAMPLE ONLY. "+report["scope"]
    save_json(out/"semantic.json",report)
    (out/"semantic.html").write_text(semantic_html(report),encoding="utf-8")
    return report
