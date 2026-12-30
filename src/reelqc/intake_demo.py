"""Original fictional user flow for the browser intake workbench."""
import base64
import json
from .demo import srt
from .intake import FIELDS, write_mapping


def synthetic_payload():
    def enc(raw): return base64.b64encode(raw).decode("ascii")
    def track(path, cues): return {"path": path, "data": enc(srt(cues).encode())}
    def row(path, ep, locale, action="include", note=""):
        return dict(zip(FIELDS, (path, ep, locale, "subtitles", "cut-07", action, note)))
    a = [
        track("Supplier A/01_eng_FINAL.srt", [(0, 2000, "Hi."), (3000, 5000, "Come in.")]),
        track("Supplier A/Episode 2 - EN.srt", [(0, 2000, "Wait here.")]),
        track("Supplier B/episode1 br delivered.srt", [(0, 3500, "Oi."), (3000, 5000, "Entre.")]),
        track("Supplier B/ep1_pt_alt.srt", [(0, 2000, "Olá.")]),
        track("Supplier B/ep02_PT.srt", [(0, 2000, "Espere.")]),
    ]
    b = [track("Supplier B/E1_fix_final2.srt", [(0, 2000, "Oi."), (3000, 5000, "Entre.")])]
    rows = [row(a[0]["path"], "E01", "en-US"), row(a[1]["path"], "E02", "en-US"),
            row(a[2]["path"], "E01", "pt-BR"), row(a[3]["path"], "E01", "pt-BR"),
            row(a[4]["path"], "E02", "pt")]
    fixed = rows[:3] + [row(a[3]["path"], "E01", "pt-BR", "exclude", "Buyer confirms authoritative file"),
                        row(a[4]["path"], "E02", "pt", "exclude", "Unconfirmed locale; await replacement")]
    c = {"schema": "reelqc-contract-1", "series_id": "synthetic-supplier-reconciliation",
         "episodes": ["E01", "E02"], "source_language": "en-US",
         "languages": {"en-US": {}, "pt-BR": {}}}
    return {
        "payload": {"contract": enc(json.dumps(c).encode()), "cut": "cut-07", "baseline_id": "BATCH-01",
                    "incoming_id": "BATCH-02", "mode": "patch",
                    "baseline": {"files": a, "mapping": enc(write_mapping(rows))},
                    "incoming": {"files": b, "mapping": enc(write_mapping([row(b[0]["path"], "E01", "pt-BR")]))}},
        "confirmed_mapping": enc(write_mapping(fixed))
    }
