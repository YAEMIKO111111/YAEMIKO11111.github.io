import csv
import json
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
import mraf_cli as m


class MRAFTests(unittest.TestCase):
    def cli(self,*args):
        return subprocess.run([sys.executable,str(m.ROOT/"mraf_cli.py"),*map(str,args)],capture_output=True,text=True)

    def test_three_end_to_end_and_immutable_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            for case in m.CASES:
                with self.subTest(case=case):
                    path=Path(tmp)/(case+".json")
                    self.assertEqual(self.cli("run",case,"--out",path).returncode,0)
                    before=m.digest(path)
                    ok=self.cli("review",case,"--candidate",path)
                    self.assertEqual(ok.returncode,0,ok.stderr)
                    self.assertEqual(json.loads(ok.stdout)["human_approval"],"not_recorded")
                    self.assertEqual(self.cli("run",case,"--out",path).returncode,2)
                    self.assertEqual(m.digest(path),before)

    def test_wrong_units_and_missing_values(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"raw.csv"
            p.write_text(m.CASES["tourism"][0].replace("people_per_day","people_per_hour")+"\nx,2,1,1,1\n")
            with self.assertRaisesRegex(ValueError,"units"):
                m.read_case("tourism",p)
            p.write_text(m.CASES["tourism"][0]+"\nx,2,1,,1\n")
            with self.assertRaisesRegex(ValueError,"missing"):
                m.read_case("tourism",p)

    def test_tampered_result_and_fake_approval_blocked(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"candidate.json"
            m.make_candidate("tourism",p)
            rec=json.loads(p.read_text())
            rec["metrics"][0]["people_per_day"]+=1
            p.write_text(json.dumps(rec))
            self.assertIn("recomputation disagrees", self.cli("review","tourism","--candidate",p).stderr)
            rec["state"]="approved"
            p.write_text(json.dumps(rec))
            rejection=self.cli("review","tourism","--candidate",p)
            self.assertEqual(rejection.returncode,2)
            self.assertIn("invalid candidate state",rejection.stderr)

    def test_explicit_handoff_pin_and_extra_markers(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)/"candidate.json"
            m.make_candidate("tourism", p)
            pin = m.digest(p)
            self.assertEqual(self.cli("review","tourism","--candidate",p,"--expected-sha256",pin).returncode,0)
            p.write_text(p.read_text()+" ")
            self.assertIn("handed-off SHA-256",self.cli("review","tourism","--candidate",p,"--expected-sha256",pin).stderr)
            rec=json.loads(p.read_text())
            rec["human_approval"]="approved"
            p.write_text(json.dumps(rec))
            self.assertIn("candidate fields",self.cli("review","tourism","--candidate",p).stderr)

    def test_duplicate_fields_and_nontext_disclosure_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)/"log.jsonl"
            p.write_text('{"tool":"Demo","tool":"Replacement"}\n')
            self.assertIn("duplicate JSON key",self.cli("disclosure",p).stderr)
            rec=dict(tool="Demo",model="Demo",purpose="Testing",task_id="T",artifact="test",
                     kind="chat",human_verification="pending",timestamp_utc="2026-12-08T00:00Z",input=None,output="result")
            p.write_text(json.dumps(rec))
            self.assertIn("missing chat evidence",self.cli("disclosure",p).stderr)

    def test_stale_input_blocked(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"candidate.json"
            m.make_candidate("tourism",p)
            rec=json.loads(p.read_text())
            rec["input_sha256"]="f"*64
            p.write_text(json.dumps(rec))
            self.assertIn("version mismatch",self.cli("review","tourism","--candidate",p).stderr)

    def test_cap_and_tie_break(self):
        for independent in (True,False):
            v=m.tourism([["tie","2","3","1","0"],["cap","1","5","1","0"]],independent)
            self.assertEqual([r["people_per_day"] for r in v],[1,1])

    def test_held_out_points_do_not_change_fit(self):
        rows=m.read_case("tennis",m.raw_path("tennis"))
        a=m.tennis(rows)
        swapped=[(x,split,s if split=="train" else "01"*10) for x,split,s in rows]
        b=m.tennis(swapped)
        self.assertEqual(a["p_next_1"],b["p_next_1"])
        self.assertNotEqual(a["brier"],b["brier"])

    def test_duplicate_match_id_blocked(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"raw.csv"
            p.write_text(m.CASES["tennis"][0]+"\nT1,train,01\nT1,test,10\n")
            with self.assertRaisesRegex(ValueError,"duplicate"):
                m.read_case("tennis",p)

    def test_prediction_and_evaluation_have_known_bounds(self):
        a=m.result("tennis",False)
        self.assertLess(Fraction(a["brier"]),Fraction(a["baseline_brier"]))
        v=m.result("evaluation",False)
        self.assertNotEqual(v["1/5"][0][0],v["4/5"][0][0])
        self.assertTrue(all(0<=Fraction(score)<=1 for items in v.values() for _,score in items))

    def test_disclosure_refuses_missing_evidence(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"log.jsonl"
            rec=dict(tool="Demo tool",model="Demo version",purpose="Testing",task_id="T",
                     artifact="training",kind="chat",human_verification="pending",timestamp_utc="2026-12-08T00:00Z")
            p.write_text(json.dumps(rec))
            self.assertIn("missing chat evidence",self.cli("disclosure",p).stderr)
            rec.update(input="fixture question",output="fixture output")
            p.write_text(json.dumps(rec))
            self.assertIn("fixture output",self.cli("disclosure",p).stdout)


if __name__=="__main__":
    unittest.main()
