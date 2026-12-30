import base64
import copy
import unittest
from reelqc.core import QCError
from reelqc.intake_demo import synthetic_payload
from reelqc.intake_web import run_intake
from reelqc.intake import read_mapping, write_mapping


def b64(raw): return base64.b64encode(raw).decode()
def modify(payload, side, fn):
    rows = read_mapping(base64.b64decode(payload[side]["mapping"]))
    fn(rows)
    payload[side]["mapping"] = b64(write_mapping(rows))


class IntakeTests(unittest.TestCase):
    def setUp(self):
        self.demo = synthetic_payload()
        self.p = self.demo["payload"]

    def ready(self):
        self.p["baseline"]["mapping"] = self.demo["confirmed_mapping"]
        return run_intake(self.p)

    def compare(self, pre):
        return run_intake({**self.p, "fingerprint": pre["fingerprint"]}, compare_now=True)

    def test_ambiguity_before_qc(self):
        r = run_intake(self.p)
        self.assertEqual(r["status"], "HOLD")
        self.assertEqual(r["baseline"]["conflicts"], 3)
        all_issues = [x for row in r["baseline"]["rows"] for x in row["issues"]]
        self.assertEqual(all_issues.count("duplicate_slot"), 2)
        self.assertIn("exact_locale_required", all_issues)
        with self.assertRaises(QCError): self.compare(r)

    def test_partial_patch_still_holds_missing(self):
        pre = self.ready()
        self.assertEqual(pre["status"], "MAPPED")
        result = self.compare(pre)
        r = result["report"]
        self.assertEqual(r["status"], "HOLD")
        self.assertEqual(r["summary"]["transitions"], {"fixed": 1, "missing": 1, "unchanged": 2})
        self.assertEqual(r["summary"]["blockers"], 1)
        self.assertEqual(r["intake"]["baseline"]["excluded"], 2)
        self.assertIn("incoming_manifest", r)
        self.assertIn("导入映射", result["html"])
        self.assertNotIn("Come in.", result["html"])

    def test_full_package_does_not_retain_omitted(self):
        self.ready()
        self.p["mode"] = "full"
        r = self.compare(run_intake(self.p))["report"]
        self.assertEqual(r["summary"]["effective_present"], 1)
        self.assertEqual(r["summary"]["transitions"]["missing"], 3)

    def test_changed_metadata_requires_repreview(self):
        pre = self.ready()
        self.p["incoming_id"] = "BATCH-NEW"
        with self.assertRaises(QCError): self.compare(pre)

    def test_changed_bytes_requires_repreview(self):
        pre = self.ready()
        self.p["incoming"]["files"][0]["data"] = b64(b"changed")
        with self.assertRaises(QCError): self.compare(pre)

    def test_changed_mapping_requires_repreview(self):
        pre = self.ready()
        modify(self.p, "baseline", lambda r:r[3].update(note="Another reason"))
        with self.assertRaises(QCError): self.compare(pre)

    def test_cut_mismatch_blocks(self):
        self.ready()
        modify(self.p, "incoming", lambda r:r[0].update(declared_cut="cut-08"))
        r = run_intake(self.p)
        self.assertEqual(r["status"], "HOLD")
        self.assertIn("declared_cut_mismatch", r["incoming"]["rows"][0]["issues"])

    def test_exclude_requires_reason(self):
        self.ready()
        modify(self.p, "baseline", lambda r:r[4].update(note=""))
        r = run_intake(self.p)
        self.assertEqual(r["status"], "HOLD")
        self.assertIn("exclusion_needs_reason", r["baseline"]["rows"][4]["issues"])

    def test_unlisted_file_holds(self):
        self.ready()
        modify(self.p, "baseline", lambda r:r.pop())
        self.assertIn("unmapped_input", run_intake(self.p)["baseline"]["rows"][-1]["issues"])

    def test_missing_file_holds(self):
        self.ready()
        self.p["baseline"]["files"].pop()
        self.assertIn("file_not_found", run_intake(self.p)["baseline"]["rows"][-1]["issues"])

    def test_traversal_rejected_even_opaque(self):
        self.ready()
        self.p["incoming"]["files"][0]["path"] = "../a.srt"
        with self.assertRaises(QCError): run_intake(self.p)

    def test_case_collision_rejected(self):
        self.ready()
        item = copy.deepcopy(self.p["incoming"]["files"][0])
        item["path"] = item["path"].upper()
        self.p["incoming"]["files"].append(item)
        with self.assertRaises(QCError): run_intake(self.p)

    def test_mapping_note_is_escaped(self):
        self.ready()
        modify(self.p, "baseline", lambda r:r[3].update(note="<script>alert(1)</script>"))
        html = self.compare(run_intake(self.p))["html"]
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_zero_selected_stops(self):
        self.ready()
        modify(self.p, "incoming", lambda r:r[0].update(action="exclude", note="Cancelled"))
        self.assertEqual(run_intake(self.p)["status"], "HOLD")

    def test_wrong_fields_rejected(self):
        self.p["secret_root"] = "/private"
        with self.assertRaises(QCError): run_intake(self.p)


if __name__ == "__main__":
    unittest.main()
