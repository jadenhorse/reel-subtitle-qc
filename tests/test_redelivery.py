import copy
import json
import tempfile
import unittest
from pathlib import Path
from reelqc.redelivery import snapshot,compare,QCError
from reelqc.redelivery_demo import create_redelivery_demo
from reelqc.demo import srt
from reelqc.cli import main


class RedeliveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/"demo"
        self.demo=create_redelivery_demo(self.root)
        self.c=json.loads((self.root/"contract.json").read_text())
        self.a=self.root/"baseline";self.b=self.root/"incoming"
        self.ma=json.loads((self.root/"baseline.json").read_text())
        self.mb=json.loads((self.root/"incoming.json").read_text())
    def compare(self,m=None):
        return compare(self.a,self.ma,self.b,self.mb if m is None else m,self.c)
    def test_patch_fixes_and_supplies(self):
        r=self.compare()
        self.assertEqual(r["status"],"CHECKED")
        self.assertEqual(r["summary"]["transitions"],{"fixed":1,"newly_supplied":1,"unchanged":2})
        fixed=next(t for t in r["changes"] if t["transition"]=="fixed")
        self.assertEqual(fixed["prior_findings"][0]["code"],"overlap")
        self.assertEqual(fixed["current_findings"],[])
    def test_partial_patch_preserves_missing_slot(self):
        (self.b/"E02/es-419.srt").unlink()
        m=snapshot(self.b,self.c,"B2","patch",self.ma)
        r=self.compare(m)
        self.assertEqual(r["status"],"HOLD")
        self.assertEqual(r["summary"]["transitions"],{"fixed":1,"missing":1,"unchanged":2})
    def test_full_omits_unchanged_source(self):
        m=snapshot(self.b,self.c,"B-full","full",self.ma)
        r=self.compare(m)
        self.assertEqual(r["status"],"HOLD")
        self.assertEqual(r["summary"]["effective_present"],2)
        self.assertEqual(r["summary"]["transitions"]["missing"],2)
    def test_stale_id_rejected(self):
        m=copy.deepcopy(self.mb);m["parent_id"]="OLD"
        with self.assertRaises(QCError):self.compare(m)
    def test_stale_manifest_digest_rejected(self):
        m=copy.deepcopy(self.mb);m["parent_sha256"]="0"*64
        with self.assertRaises(QCError):self.compare(m)
    def test_changed_bytes_rejected(self):
        (self.b/"E01/es-419.srt").write_text("modified")
        with self.assertRaises(QCError):self.compare()
    def test_duplicate_slot_rejected(self):
        m=copy.deepcopy(self.mb);m["tracks"].append(m["tracks"][0])
        with self.assertRaises(QCError):self.compare(m)
    def test_contract_changed(self):
        self.c["languages"]["es-419"]["max_cps"]=10
        with self.assertRaises(QCError):self.compare()
    def test_same_bytes_not_fix(self):
        (self.b/"E01/es-419.srt").write_bytes((self.a/"E01/es-419.srt").read_bytes())
        m=snapshot(self.b,self.c,"B2","patch",self.ma)
        r=self.compare(m)
        slot=next(t for t in r["changes"] if (t["episode"],t["language"])==("E01","es-419"))
        self.assertEqual(slot["transition"],"unchanged")
        self.assertEqual(slot["current_status"],"HOLD")
    def test_source_change_rechecks_untouched_target(self):
        # Start with all slots valid; then extend the source cue beyond target coverage.
        a=self.root/"fullbase";a.mkdir()
        for source in [self.a,self.b]:
            for p in source.glob("*/*.srt"):
                dest=a/p.relative_to(source);dest.parent.mkdir(exist_ok=True);dest.write_bytes(p.read_bytes())
        ma=snapshot(a,self.c,"A2")
        patch=self.root/"source-only";(patch/"E01").mkdir(parents=True)
        (patch/"E01/en-US.srt").write_text(srt([(0,2500,"Hello."),(3000,9000,"Come in.")]))
        mb=snapshot(patch,self.c,"B2","patch",ma)
        r=compare(a,ma,patch,mb,self.c)
        slot=next(t for t in r["changes"] if (t["episode"],t["language"])==("E01","es-419"))
        self.assertEqual(slot["content"],"unchanged")
        self.assertEqual(slot["transition"],"rechecked_changed")
        self.assertIn("source_coverage",[x["code"] for x in slot["newly_detected"]])
    def test_mixed_global_revision_rejected(self):
        c=copy.deepcopy(self.c);c["expected_revision"]="v2"
        with self.assertRaises(QCError):snapshot(self.a,c,"A")
    def test_unexpected_file_rejected(self):
        (self.b/"E02/fr.srt").write_text("extra")
        with self.assertRaises(QCError):snapshot(self.b,self.c,"B2","patch",self.ma)
    def test_cli_demo(self):
        out=self.root/"another"
        self.assertEqual(main(["redelivery-demo","--out",str(out)]),0)
        self.assertTrue((out/"report/receipt.html").is_file())


    def test_cli_snapshot_and_compare(self):
        baseline=self.root/"cli-base.json";incoming=self.root/"cli-patch.json"
        contract=self.root/"contract.json"
        self.assertEqual(main(["snapshot","--root",str(self.a),"--contract",str(contract),
                               "--batch","CLI-A","--out",str(baseline)]),0)
        self.assertEqual(main(["snapshot","--root",str(self.b),"--contract",str(contract),
                               "--batch","CLI-B","--mode","patch","--parent",str(baseline),"--out",str(incoming)]),0)
        out=self.root/"cli-report"
        self.assertEqual(main(["compare","--base-root",str(self.a),"--base-manifest",str(baseline),
                               "--incoming-root",str(self.b),"--incoming-manifest",str(incoming),
                               "--contract",str(contract),"--out",str(out)]),0)
        self.assertEqual(json.loads((out/"comparison.json").read_text())["status"],"CHECKED")
