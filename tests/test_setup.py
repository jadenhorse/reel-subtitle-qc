import json
import tempfile
import unittest
from pathlib import Path
from reelqc.setup import starter_contract, draft_receipt
from reelqc.core import QCError, audit
from reelqc.demo import srt
from reelqc.cli import main


class SetupTests(unittest.TestCase):
    def test_init_and_supplier_receipt(self):
        c=starter_contract("test",2,"zh","zh,en","v3")
        self.assertEqual(c["episodes"],["EP001","EP002"])
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"tracks";root.mkdir()
            for ep in c["episodes"]:
                (root/ep).mkdir()
                for lang,t in [("zh","你好"),("en","Hello")]:
                    (root/ep/(lang+".srt")).write_text(srt([(0,2000,t)]))
            r=draft_receipt(root,c,"v3")
            self.assertEqual(audit(root,c,r)["status"],"CHECKED")
            self.assertIn("not authenticated",r["scope"])
    def test_missing_track_fails_draft(self):
        c=starter_contract("test",1,"zh","zh,en","v2")
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(QCError): draft_receipt(d,c,"v2")
    def test_init_cli_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"contract.json"
            args=["init","--series","test","--episodes","60","--source","zh","--languages","zh,en,ja,ko","--out",str(path)]
            self.assertEqual(main(args),0)
            self.assertEqual(len(json.loads(path.read_text())["episodes"]),60)
            self.assertEqual(main(args),2)
    def test_duplicate_lang_fails(self):
        with self.assertRaises(QCError): starter_contract("test",1,"zh","zh,en,en")
    def test_source_not_in_languages(self):
        with self.assertRaises(QCError): starter_contract("test",1,"zh","en,ja")
    def test_limit(self):
        with self.assertRaises(QCError): starter_contract("test",5000,"zh","zh,en")
