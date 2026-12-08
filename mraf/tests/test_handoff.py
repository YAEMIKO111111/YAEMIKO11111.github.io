import tempfile
import unittest
from pathlib import Path

import mraf_trial as m


class HandoffTests(unittest.TestCase):
    def test_end_to_end_and_pin(self):
        with tempfile.TemporaryDirectory() as d:
            dst=Path(d)/"trial"
            a=m.trial(dst)
            b=m.check_bundle(dst,a["manifest_sha256"])
            self.assertTrue(b["external_pin_checked"])
            self.assertEqual(b["human_approval"],"not_recorded")
            with self.assertRaisesRegex(ValueError,"receipt"):
                m.check_bundle(dst,"0"*64)
            with self.assertRaises(FileExistsError):
                m.trial(dst)
            self.assertEqual(m.check_bundle(dst)["manifest_sha256"],a["manifest_sha256"])

    def test_changed_evidence_and_unlisted_file(self):
        with tempfile.TemporaryDirectory() as d:
            dst=Path(d)/"trial"
            m.trial(dst)
            x=dst/"extra.txt"
            x.write_text("not a deliverable")
            with self.assertRaisesRegex(ValueError,"unexpected"):
                m.check_bundle(dst)
            x.unlink()
            p=dst/"reviews/tourism.json"
            p.write_text(p.read_text()+" ")
            with self.assertRaisesRegex(ValueError,"file changed"):
                m.check_bundle(dst)
