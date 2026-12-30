import json
import os
from pathlib import Path
import tempfile
import unittest
from reelqc.core import Cue, QCError
from reelqc.semantic import (LocalMiniLM, align_windows, coverage, review_tracks, semantic_audit,
                             semantic_html, cosine)
from reelqc.semantic_demo import create_fixture
from reelqc.intake_demo import synthetic_payload
from reelqc.intake_web import run_intake
from reelqc.semantic_web import handle_semantic


def q(n,a,b,text): return Cue(n,a,b,text)


class DeterministicFake:
    """Unit-test stand-in only; production and demonstrations never use it."""
    name="TEST-ONLY fake"
    def __init__(self): self.calls=[]
    def encode(self,texts):
        self.calls.append(list(texts))
        return [[0.,1.] if "unrelated" in t else [1.,0.] for t in texts]


class SemanticTests(unittest.TestCase):
    def setUp(self):
        self.c={"schema":"reelqc-contract-1","series_id":"unit","episodes":["E01"],
                "source_language":"en","languages":{"en":{},"zh":{}}}
        self.engine=DeterministicFake()

    def report(self,s,t,**kw):
        return review_tracks({("E01","en"):s,("E01","zh"):t},self.c,self.engine,**kw)

    def test_split_target(self):
        s=[q(1,0,4000,"Meet me tomorrow morning.")]
        t=[q(2,0,2000,"See you"),q(3,2000,4000,"tomorrow morning")]
        windows=align_windows(s,t)
        self.assertEqual(len(windows),1)
        self.assertEqual(coverage(windows[0]),1.)
        r=self.report(s,t)
        self.assertEqual(r["windows"][0]["target_cues"],[2,3])
        self.assertEqual(r["summary"]["model_scored"],1)

    def test_merge_two_source_cues(self):
        s=[q(1,0,1500,"Meet at station"),q(2,1500,3000,"tomorrow morning")]
        t=[q(3,0,3000,"See you tomorrow morning")]
        r=self.report(s,t)
        self.assertEqual(r["windows"][0]["source_cues"],[1,2])
        self.assertEqual(r["summary"]["model_scored"],1)

    def test_no_target_is_explicit_and_unscored(self):
        r=self.report([q(1,0,2000,"Call the doctor")],[])
        self.assertIn("no_aligned_target",r["windows"][0]["reasons"])
        self.assertEqual(r["summary"]["model_scored"],0)
        self.assertEqual(self.engine.calls,[])

    def test_mismatch_and_number_candidates(self):
        r=self.report([q(1,0,3000,"Pay 500 dollars")],[q(1,0,3000,"unrelated 50")])
        self.assertEqual(r["windows"][0]["similarity"],0.)
        self.assertEqual(set(r["windows"][0]["reasons"]),{"numeric_change_candidate","semantic_mismatch_candidate"})
        self.assertNotIn("Pay 500 dollars",json.dumps(r))

    def test_same_meaning_no_signal_not_pass(self):
        r=self.report([q(1,0,2000,"Call the doctor")],[q(1,0,2000,"See the doctor")])
        self.assertEqual(r["windows"][0]["state"],"NO_SIGNAL")
        self.assertIn("not approval",r["scope"])

    def test_partial_coverage(self):
        r=self.report([q(1,0,4000,"Send the money")],[q(1,0,1000,"Send it")])
        self.assertEqual(r["windows"][0]["coverage"],0.25)
        self.assertIn("low_time_coverage",r["windows"][0]["reasons"])

    def test_broad_window_unscored(self):
        r=self.report([q(1,0,20000,"Long source sentence")],[q(1,0,20000,"Long target sentence")])
        self.assertIn("alignment_too_broad",r["windows"][0]["reasons"])
        self.assertIsNone(r["windows"][0]["similarity"])

    def test_short_window_unscored(self):
        r=self.report([q(1,0,1000,"Hi")],[q(1,0,1000,"好")])
        self.assertEqual(r["windows"][0]["reasons"],["short_text_unscored"])

    def test_tiny_incidental_overlap_does_not_merge(self):
        s=[q(1,0,2000,"Call the doctor"),q(2,2000,4000,"Send the money")]
        t=[q(1,0,1950,"See the doctor"),q(2,1990,4000,"Send the money")]
        w=align_windows(s,t)
        self.assertEqual(len(w),2)

    def test_limit_records_omitted(self):
        s=[q(i,i*3000,i*3000+2000,"hello there") for i in range(1,6)]
        r=self.report(s,s,limit=2)
        self.assertEqual(r["summary"]["model_scored"],2)
        self.assertEqual(r["summary"]["omitted_by_limit"],3)

    def test_invalid_track_pairs_are_reported(self):
        r=review_tracks({("E01","en"):[q(1,0,3000,"Hello there")]},self.c,self.engine)
        self.assertEqual(r["summary"]["skipped_track_pairs"],1)

    def test_non_finite_and_wrong_shapes_fail(self):
        for a,b in [([float("nan"),1],[0,1]),([1],[1,2]),([0,0],[1,2])]:
            with self.assertRaises(QCError): cosine(a,b)

    def test_unpaired_target_is_review_candidate(self):
        r=self.report([q(1,0,2000,"Original text")],
                      [q(1,0,2000,"Translated text"),q(2,3000,4000,"Extra dialogue")])
        self.assertIn("no_aligned_source",r["windows"][-1]["reasons"])
        self.assertEqual(r["windows"][-1]["source_cues"],[])
        self.assertIsNone(r["windows"][-1]["similarity"])

    def test_source_copy_is_not_no_signal(self):
        r=self.report([q(1,0,3000,"The office is closed")],[q(1,0,3000,"The office is closed")])
        self.assertIn("source_text_copied_candidate",r["windows"][0]["reasons"])

    def test_threshold_invalid(self):
        with self.assertRaises(QCError): self.report([],[],threshold=float("nan"))

    def test_model_token_overflow_is_not_a_score(self):
        class Overflow(DeterministicFake):
            def encode(self,texts): return [None,[1.,0.]]
        self.engine=Overflow()
        r=self.report([q(1,0,2000,"Hello there")],[q(1,0,2000,"See you")])
        self.assertIn("model_token_limit",r["windows"][0]["reasons"])
        self.assertEqual(r["summary"]["model_scored"],0)

    def test_structural_result_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            root,c=create_fixture(Path(tmp)/"sample")
            (root/"E01"/"pt-BR.srt").unlink()
            r=semantic_audit(root,c,self.engine)
            self.assertEqual(r["structural_status"],"HOLD")
            self.assertEqual(r["screening_state"],"HOLD")
            self.assertEqual(len(r["tracks"]),3)
            self.assertEqual(r["summary"]["skipped_track_pairs"],1)
            self.assertNotIn("The police",semantic_html(r))

    def test_local_model_missing_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(QCError): LocalMiniLM(d)

    def test_intake_optional_semantic_preserves_rules(self):
        d=synthetic_payload();p=d["payload"];p["baseline"]["mapping"]=d["confirmed_mapping"]
        pre=run_intake(p)
        data=run_intake({**p,"fingerprint":pre["fingerprint"],"semantic":True},compare_now=True,
                        semantic_engine_factory=lambda:self.engine)
        self.assertEqual(data["report"]["status"],"HOLD")
        self.assertEqual(data["report"]["semantic_review"]["summary"]["skipped_track_pairs"],1)

    def test_intake_model_failure_does_not_erase_rule_receipt(self):
        d=synthetic_payload();p=d["payload"];p["baseline"]["mapping"]=d["confirmed_mapping"]
        pre=run_intake(p)
        def fail(): raise QCError("Unavailable")
        data=run_intake({**p,"fingerprint":pre["fingerprint"],"semantic":True},compare_now=True,
                        semantic_engine_factory=fail)
        self.assertEqual(data["report"]["status"],"HOLD")
        self.assertIn("semantic_error",data["report"])


@unittest.skipUnless(os.environ.get("REELQC_TEST_MODEL"),"Pinned local model not requested in unit CI")
class RealModelTests(unittest.TestCase):
    def test_original_synthetic_scenario(self):
        engine=LocalMiniLM(os.environ["REELQC_TEST_MODEL"])
        with tempfile.TemporaryDirectory() as tmp:
            root,c=create_fixture(Path(tmp)/"sample")
            r=semantic_audit(root,c,engine)
            self.assertEqual(r["summary"]["total_windows"],12)
            self.assertEqual(r["summary"]["model_scored"],11)
            self.assertEqual(r["summary"]["review_windows"],3)
            correct=next(w for w in r["windows"] if w["language"]=="zh-CN" and w["source_cues"]==[1])
            mismatch=next(w for w in r["windows"] if w["language"]=="zh-CN" and w["source_cues"]==[3])
            self.assertGreater(correct["similarity"],mismatch["similarity"]+0.5)
            self.assertEqual(mismatch["reasons"],["semantic_mismatch_candidate"])


if __name__=="__main__": unittest.main()
