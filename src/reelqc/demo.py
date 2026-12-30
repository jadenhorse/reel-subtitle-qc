"""Entirely invented multilingual delivery; no real drama or script."""
from pathlib import Path
import hashlib
import json
from .core import audit
from .report import write_reports


def srt(cues):
    def ts(ms):
        s,m=divmod(ms,1000);minute,sec=divmod(s,60);h,minute=divmod(minute,60)
        return f"{h:02}:{minute:02}:{sec:02},{m:03}"
    return "\n\n".join(f"{i}\n{ts(a)} --> {ts(b)}\n{text}" for i,(a,b,text) in enumerate(cues,1))+"\n"


def create_demo(out):
    out=Path(out)
    out.mkdir(parents=True,exist_ok=False)
    root=out/"delivery"; root.mkdir()
    contract={"schema":"reelqc-contract-1","series_id":"synthetic-moonlight",
              "episodes":["EP001","EP002","EP003","EP004"],
              "source_language":"zh","expected_revision":"v2",
              "languages":{"zh":{"max_cps":12,"max_line_chars":18},"en":{"max_cps":20,"max_line_chars":42},"ja":{"max_cps":12,"max_line_chars":20}},
              "episode_duration_ms":{"EP001":10000,"EP002":10000,"EP003":10000,"EP004":10000},
              "min_source_coverage":0.65,
              "glossary":[{"id":"character-lin","source":"林遥","targets":{"en":["Lin Yao"],"ja":["リン・ヤオ","林遥"]}}]}
    # Simple original dialogue. Insert distinct faults at known tracks.
    dialog={
      "EP001":{"zh": [(0,3000,"林遥，今晚见。"),(4000,7000,"我会带钥匙。")],
               "en": [(0,3000,"Lin Yao, see you tonight."),(4000,7000,"I'll bring the key.")],
               "ja": [(0,3000,"リン・ヤオ、今夜会おう。"),(4000,7000,"鍵を持っていく。")]},
      "EP002":{"zh": [(0,3000,"林遥，快看。"),(4000,7000,"窗外下雨了。")],
               "en": [(0,3000,"Leo, look!"),(4000,7000,"It is raining outside.")]},
      "EP003":{"zh": [(0,3000,"林遥，你到了吗？"),(4000,7000,"我们去车站。")],
               "en": [(0,3000,"Lin Yao, are you here?")],
               "ja": [(0,3000,"リン・ヤオ、着いた？"),(2500,6000,"駅へ行こう。")]},
      "EP004":{"zh": [(0,3000,"等一下。"),(4000,7000,"门开了。")],
               "en": [(0,500,"Wait a moment because I need to check every single item on this exceptionally long list."),(4000,7000,"The door is open.")],
               "ja": [(0,3000,"少し待って。"),(4000,11000,"ドアが開いた。")]}
    }
    receipt={"schema":"reelqc-receipt-1","series_id":contract["series_id"],"tracks":[]}
    for ep,languages in dialog.items():
        folder=root/ep;folder.mkdir()
        for lang,cues in languages.items():
            raw=srt(cues).encode("utf-8")
            (folder/(lang+".srt")).write_bytes(raw)
            receipt["tracks"].append({"episode":ep,"language":lang,
                                      "revision":"v1" if (ep,lang)==("EP002","en") else "v2",
                                      "sha256":hashlib.sha256(raw).hexdigest()})
    (out/"contract.json").write_text(json.dumps(contract,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    (out/"receipt.json").write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    report=audit(root,contract,receipt)
    report["scope"]="SYNTHETIC DEMO ONLY. "+report["scope"]
    write_reports(report,out/"report")
    return report
