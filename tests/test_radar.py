import copy
import json
import os
import unittest

from reelqc.core import QCError
from reelqc.radar import (csv_bytes,parse_csv,radar_report,compare_cohorts,analyze_script,
                          canonical,match_terms)
from reelqc.radar_data import synthetic_history_rows,survey_data
from reelqc.radar_web import market_bundle,handle_radar,DEMO_SRT


class FakeEncoder:
    name="TEST ONLY"
    def encode(self,texts):
        return [[1.,0.] if "identity" in text.lower() else [0.,1.] for text in texts]


class RadarTests(unittest.TestCase):
    def test_default_is_original_synthetic_history(self):
        r=market_bundle()
        self.assertEqual(r["origin"],"synthetic_history")
        self.assertEqual(r["observations"],8)
        old,new=r["cohorts"]
        self.assertEqual((old["sample_size"],new["sample_size"]),(4,4))
        self.assertFalse(old["comparison"]["comparable"])
        self.assertTrue(new["comparison"]["comparable"])
        self.assertEqual(new["comparison"]["deltas"][0]["delta_pp"],75.0)
        self.assertTrue(all(c["platform"]=="SYNTHETIC" for c in r["cohorts"]))
        self.assertTrue(all(s["name"].startswith("SYNTHETIC") for s in r["surveys"]))

    def test_english_sample_and_catalog_preserve_canonical_data(self):
        from reelqc.i18n import RADAR_LABELS
        bundle=market_bundle()
        script=bundle["demo_script_en"]
        self.assertIn("I am the heir",script)
        self.assertEqual(analyze_script(script,"srt")["units"],8)
        for cohort in bundle["cohorts"]:
            for theme in cohort["themes"]:
                self.assertIn(theme["tag"],RADAR_LABELS)
        self.assertEqual(bundle["origin"],"synthetic_history")
    def test_round_trip_template(self):
        rows=synthetic_history_rows()
        self.assertEqual(len(parse_csv(csv_bytes(rows))),8)

    def test_duplicate_title_rejected(self):
        rows=synthetic_history_rows();rows.append(copy.copy(rows[0]))
        with self.assertRaises(QCError):radar_report(rows)

    def test_duplicate_rank_rejected(self):
        rows=synthetic_history_rows();rows[1]["position"]=rows[0]["position"]
        with self.assertRaises(QCError):radar_report(rows)

    def test_missing_tag_is_not_fake_evidence(self):
        rows=synthetic_history_rows();rows[0]["tags"]=""
        r=radar_report(rows)
        self.assertEqual(r["cohorts"][0]["tagged_titles"],3)

    def test_synonym_counted_once_per_title(self):
        rows=synthetic_history_rows()[:1];rows[0]["tags"]="Revenge|Comeback|revenge"
        c=radar_report(rows)["cohorts"][0]
        self.assertEqual(c["themes"],[{"tag":"复仇逆袭","count":1,"share":100.0}])
        self.assertEqual(c["combinations"],[])

    def test_compare_same_scope(self):
        old,new=radar_report(synthetic_history_rows())["cohorts"]
        r=new["comparison"]
        self.assertTrue(r["comparable"])
        self.assertEqual(r["common_titles"],2)
        self.assertEqual(r["deltas"][0]["delta_pp"],75.0)

    def test_compare_different_scope_excluded(self):
        rows=synthetic_history_rows()
        for item in rows[4:]: item["market"]="Another fictional market"
        a,b=radar_report(rows)["cohorts"]
        self.assertFalse(compare_cohorts(a,b)["comparable"])

    def test_incomplete_same_scope_excluded(self):
        rows=synthetic_history_rows();rows[-1]["tags"]=""
        new=radar_report(rows)["cohorts"][-1]
        self.assertFalse(new["comparison"]["comparable"])

    def test_different_rank_range_excluded(self):
        rows=synthetic_history_rows();rows[-1]["position"]="9"
        self.assertFalse(radar_report(rows)["cohorts"][-1]["comparison"]["comparable"])

    def test_invalid_source_url_rejected(self):
        rows=synthetic_history_rows();rows[0]["source_url"]="javascript:alert(1)"
        with self.assertRaises(QCError):radar_report(rows)

    def test_synthetic_lower_bounds_preserved(self):
        cn=next(x for x in survey_data() if x["id"]=="synthetic-bound")
        self.assertTrue(all(v[2]=="greater_than" for v in cn["values"]))

    def test_timed_script_flags_and_model(self):
        r=analyze_script(DEMO_SRT,"srt",FakeEncoder())
        self.assertEqual(r["mode"],"timed")
        self.assertEqual(r["units"],8)
        self.assertEqual(r["opening_units"],4)
        self.assertEqual(r["ending_units"],3)
        self.assertGreater(next(s for s in r["signals"] if s["signal"]=="reveal")["units"],0)
        self.assertEqual(r["model"]["status"],"scored")
        self.assertNotIn("这家公司的继承人",json.dumps(r,ensure_ascii=False))

    def test_plain_text_never_claims_seconds(self):
        r=analyze_script("One. Two. Three. Why are you here?","text")
        self.assertEqual(r["mode"],"untimed")
        self.assertEqual(r["opening_units"],3)
        self.assertNotIn("秒",r["opening_label"])

    def test_timed_gap_has_no_fake_hook(self):
        r=analyze_script("1\n00:00:30,000 --> 00:00:32,000\nThe secret", "srt")
        self.assertEqual(r["opening_units"],0)

    def test_invalid_srt_fails_closed(self):
        with self.assertRaises(QCError):analyze_script("not subtitles","srt")

    def test_match_boundaries(self):
        self.assertEqual(match_terms("He believes.","lie".split()),[])
        self.assertEqual(match_terms("为什么？",("？","?")),["？"])

    def test_model_failure_no_fake_score(self):
        class Server:
            def get_semantic_engine(self):raise QCError("Missing")
        r=handle_radar(Server(),"/radar-script",{"text":DEMO_SRT,"kind":"srt","use_model":True})
        self.assertEqual(r["model"]["status"],"unavailable")
        self.assertEqual(r["model"]["candidates"],[])

    def test_synthetic_history_is_explicit(self):
        s=market_bundle(synthetic_history=True)
        self.assertEqual(s["origin"],"synthetic_history")
        self.assertTrue(s["cohorts"][-1]["comparison"]["comparable"])
        self.assertEqual(s["cohorts"][0]["platform"],"SYNTHETIC")

    def test_user_import_not_mislabeled(self):
        r=market_bundle(csv_bytes(synthetic_history_rows()).decode())
        self.assertEqual(r["origin"],"user_csv")
        self.assertEqual(r["sources"][0]["name"],"用户导入快照")

    def test_invalid_payload(self):
        with self.assertRaises(QCError):handle_radar(None,"/radar-market",{"csv":None})


@unittest.skipUnless(os.environ.get("REELQC_TEST_MODEL"),"Real pinned model opt-in")
class RadarRealModelTests(unittest.TestCase):
    def test_actual_demo_model(self):
        from reelqc.semantic import LocalMiniLM
        r=analyze_script(DEMO_SRT,"srt",LocalMiniLM(os.environ["REELQC_TEST_MODEL"]))
        self.assertEqual(r["model"]["status"],"scored")
        self.assertTrue(r["model"]["candidates"])
        self.assertEqual(r["model"]["sampled_units"],8)


if __name__=="__main__":unittest.main()
