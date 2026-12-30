import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from reelqc.core import audit, parse_contract, parse_receipt, parse_srt, evaluate_alignment, Cue, QCError, load_json
from reelqc.demo import create_demo,srt
from reelqc.report import html_report, spreadsheet_safe
from reelqc.cli import main


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/"delivery"
        self.root.mkdir()
        (self.root/"EP001").mkdir()
        self.contract={"schema":"reelqc-contract-1","series_id":"synthetic","episodes":["EP001"],"source_language":"zh",
                       "languages":{"zh":{"max_cps":12,"max_line_chars":20},"en":{"max_cps":20,"max_line_chars":42}},
                       "glossary":[{"id":"hero","source":"林遥","targets":{"en":["Lin Yao"]}}]}
        self.write("zh",[(0,3000,"林遥，你好。"),(4000,7000,"我们走吧。")])
        self.write("en",[(0,3000,"Hello, Lin Yao."),(4000,7000,"Let's go.")])
    def write(self,lang,cues):
        (self.root/"EP001"/(lang+".srt")).write_text(srt(cues),encoding="utf-8")
    def run_audit(self,receipt=None):
        return audit(self.root,self.contract,receipt)
    def codes(self,receipt=None):
        return [f["code"] for f in self.run_audit(receipt)["findings"]]
    def receipt(self):
        return {"schema":"reelqc-receipt-1","series_id":"synthetic","tracks":[
            {"episode":"EP001","language":lang,"revision":"v2","sha256":hashlib.sha256((self.root/"EP001"/(lang+".srt")).read_bytes()).hexdigest()}
            for lang in ("zh","en")]}
    def test_clean(self):
        r=self.run_audit()
        self.assertEqual(r["status"],"CHECKED")
        self.assertEqual(r["summary"]["present_tracks"],2)
    def test_missing(self):
        (self.root/"EP001/en.srt").unlink()
        self.assertIn("missing_track",self.codes())
        self.assertEqual(self.run_audit()["status"],"HOLD")
    def test_wrong_receipt_version(self):
        self.contract["expected_revision"]="v3"
        self.assertEqual(self.codes(self.receipt()).count("revision_mismatch"),2)
    def test_receipt_hash_mismatch(self):
        rec=self.receipt(); self.write("en",[(0,3000,"Hello, Lin Yao.")])
        self.assertIn("receipt_hash_mismatch",self.codes(rec))
    def test_receipt_required(self):
        self.contract["expected_revision"]="v2"
        self.assertEqual(self.codes().count("missing_receipt"),2)
    def test_correct_receipt(self):
        self.contract["expected_revision"]="v2"
        self.assertEqual(self.run_audit(self.receipt())["status"],"CHECKED")
    def test_duplicate_receipt(self):
        r=self.receipt();r["tracks"].append(r["tracks"][0])
        with self.assertRaises(QCError): self.run_audit(r)
    def test_receipt_other_series(self):
        r=self.receipt();r["series_id"]="other"
        with self.assertRaises(QCError): self.run_audit(r)
    def test_overlap(self):
        self.write("en",[(0,3000,"Lin Yao."),(2500,6000,"Let's go.")])
        self.assertIn("overlap",self.codes())
    def test_duration(self):
        self.contract["episode_duration_ms"]={"EP001":6000}
        self.assertIn("past_episode_end",self.codes())
    def test_empty(self):
        self.write("en",[(0,3000,""),(4000,7000,"Let's go.")])
        self.assertIn("empty_cue",self.codes())
    def test_unreadable_encoding(self):
        (self.root/"EP001/en.srt").write_bytes(b"\xff\xfe")
        self.assertIn("encoding",self.codes())
    def test_glossary_missing(self):
        self.write("en",[(0,3000,"Hello, Leo."),(4000,7000,"Let's go.")])
        self.assertIn("glossary_review",self.codes())
        self.assertEqual(self.run_audit()["status"],"REVIEW")
    def test_glossary_word_boundary(self):
        self.write("en",[(0,3000,"Hello, Lin Yaoxin."),(4000,7000,"Let's go.")])
        self.assertIn("glossary_review",self.codes())
    def test_coverage(self):
        self.write("en",[(0,3000,"Lin Yao.")])
        self.assertIn("source_coverage",self.codes())
    def test_retimed_split_is_not_false_missing(self):
        self.write("en",[(0,1500,"Hello,"),(1500,3000,"Lin Yao."),(4000,7000,"Let's go.")])
        self.assertNotIn("source_coverage",self.codes())
        self.assertNotIn("glossary_review",self.codes())
    def test_reading_speed_and_length(self):
        self.write("en",[(0,200,"Lin Yao "+"a"*50),(4000,7000,"Let's go.")])
        self.assertIn("reading_speed",self.codes())
        self.assertIn("line_length",self.codes())
    def test_source_invalid_alignment_unverified(self):
        (self.root/"EP001/zh.srt").write_text("bad")
        self.assertIn("alignment_not_checked",self.codes())
    def test_symlink_is_not_followed(self):
        track=self.root/"EP001/en.srt";track.unlink()
        outside=Path(self.tmp.name)/"outside.srt";outside.write_text("private")
        try:
            track.symlink_to(outside)
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314:
                self.skipTest("Symbolic link privileges unavailable on this Windows runner")
            raise
        self.assertIn("unreadable_track",self.codes())
        self.assertNotIn("private",json.dumps(self.run_audit()))
    def test_unexpected_track(self):
        self.write("fr",[(0,1000,"Salut.")])
        self.assertIn("unexpected_track",self.codes())
    def test_report_omits_dialogue(self):
        report=self.run_audit()
        self.assertNotIn("Hello, Lin Yao",json.dumps(report))
        self.assertNotIn("Hello, Lin Yao",html_report(report))
    def test_deterministic(self):
        self.assertEqual(self.run_audit(),self.run_audit())
    def test_bad_contract_id(self):
        self.contract["episodes"]=["../bad"]
        with self.assertRaises(QCError): self.run_audit()
    def test_bad_contract_duplicate(self):
        self.contract["episodes"]=["EP001","EP001"]
        with self.assertRaises(QCError): self.run_audit()
    def test_case_aliases_rejected(self):
        self.contract["episodes"]=["EP001","ep001"]
        with self.assertRaises(QCError): self.run_audit()
        self.contract["episodes"]=["EP001"];self.contract["languages"]["EN"]={}
        with self.assertRaises(QCError): self.run_audit()
    def test_invalid_integer_profile(self):
        self.contract["languages"]["en"]["max_lines"]=1.5
        with self.assertRaises(QCError): self.run_audit()


class ParserTests(unittest.TestCase):
    def test_utf8_bom_crlf(self):
        raw=b"\xef\xbb\xbf1\r\n00:00:01,000 --> 00:00:02,100\r\nHello\r\n"
        cues,issues=parse_srt(raw,"EP","en")
        self.assertEqual((cues[0].start,cues[0].end),(1000,2100));self.assertEqual(issues,[])
    def test_decimal_period(self):
        cues,issues=parse_srt(b"1\n00:00:00.000 --> 00:00:01.000\nHello", "EP","en")
        self.assertEqual(len(cues),1)
    def test_malformed_timestamp(self):
        _,issues=parse_srt(b"1\n00:76:00,000 --> 00:76:01,000\nHello","EP","en")
        self.assertIn("malformed_timing",[x["code"] for x in issues])
    def test_negative_duration(self):
        _,issues=parse_srt(b"1\n00:00:02,000 --> 00:00:01,000\nHello","EP","en")
        self.assertIn("nonpositive_duration",[x["code"] for x in issues])
    def test_duplicate_json_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"x.json";path.write_text('{"a":1,"a":2}')
            with self.assertRaises(QCError):load_json(path)
    def test_no_coverage_double_count(self):
        c={"min_source_coverage":0.75,"glossary":[]}
        result=evaluate_alignment([Cue(1,0,4000,"source")],[Cue(1,0,2000,"a"),Cue(2,0,2000,"b")],"EP","en",c)
        self.assertIn("source_coverage",[x["code"] for x in result])
    def test_report_escaping(self):
        f={"series_id":"<script>alert(1)</script>","expected_revision":None,"scope":"<img src=x>","status":"HOLD","summary":{"expected_tracks":0,"present_tracks":0,"blockers":0,"warnings":0,"episodes":0,"languages":0},"tracks":[],"findings":[]}
        h=html_report(f);self.assertIn("&lt;script&gt;alert",h);self.assertNotIn("<img src=x>",h)
    def test_csv_formula(self):
        self.assertEqual(spreadsheet_safe("=1+1"),"'=1+1")


class DemoTests(unittest.TestCase):
    def test_demo_and_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"demo"
            self.assertEqual(main(["demo","--out",str(p)]),0)
            r=json.loads((p/"report/report.json").read_text())
            self.assertEqual(r["summary"],{"episodes":4,"languages":3,"expected_tracks":12,"present_tracks":11,"blockers":4,"warnings":5})
            self.assertTrue((p/"report/report.html").is_file())
            out=Path(tmp)/"audit"
            args=["audit","--root",str(p/"delivery"),"--contract",str(p/"contract.json"),"--receipt",str(p/"receipt.json"),"--out",str(out)]
            self.assertEqual(main(args),1)
            self.assertEqual(main(args),2)
            self.assertEqual(json.loads((out/"report.json").read_text())["summary"],r["summary"])


class ScaleTests(unittest.TestCase):
    def test_sixty_episodes_four_languages(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            langs={"zh":"你好。","en":"Hello.","ja":"こんにちは。","ko":"안녕하세요."}
            eps=[f"EP{i:03}" for i in range(1,61)]
            contract={"schema":"reelqc-contract-1","series_id":"synthetic-scale","episodes":eps,
                      "languages":{lang:{} for lang in langs},"source_language":"zh"}
            for ep in eps:
                folder=root/ep;folder.mkdir()
                for lang,text in langs.items():
                    (folder/(lang+".srt")).write_text(srt([(i*3000,i*3000+2500,text) for i in range(80)]),encoding="utf-8")
            r=audit(root,contract)
            self.assertEqual(r["status"],"CHECKED")
            self.assertEqual(r["summary"]["expected_tracks"],240)
            self.assertEqual(sum(x["cue_count"] for x in r["tracks"]),19200)


if __name__=="__main__": unittest.main()
