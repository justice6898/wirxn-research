import csv
import json
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from wirxn.demo import FIXTURE, run
from wirxn.quality import audit, eligible_pairs, exclusions, gap_stats, occupancy, read_frames, relative_ns


class FrameQualityTests(unittest.TestCase):
    def test_fixture_selection_and_coverage(self):
        selected, s = audit(read_frames(FIXTURE))
        self.assertEqual([f.time_ns//1_000_000 for f in selected],[0,200,400,1800,2000,2200])
        self.assertEqual(s["rejected"],{1:["wrong_MCS"],3:["missing_NumRx"],5:["complex_vector"],6:["tone_index"]})
        self.assertEqual((s["decoded"],s["selected"],s["selected_gi"]),(10,6,{"400":5,"800":1}))
        self.assertEqual(s["selected_gaps"]["max_ns"],1_400_000_000)
        self.assertEqual(s["all_gaps"]["max_ns"],700_000_000)
        self.assertEqual(s["gi400_pair_frame_ids"],[[0,2],[2,4]])
        self.assertLess(s["max_reported_vs_complex_db"],1e-8)

    def test_reported_mag_and_complex_vector_are_independent(self):
        f = read_frames(FIXTURE)[0]
        _, s = audit([replace(f,magnitude=2*np.abs(f.channel))])
        self.assertAlmostEqual(s["max_reported_vs_complex_db"],20*np.log10(2))
        self.assertIn("reported_magnitude",exclusions(replace(f,magnitude=np.full(57,np.nan))))
        self.assertIn("complex_vector",exclusions(replace(f,channel=f.channel[:,None])))
        self.assertIn("wrong_NumRx",exclusions(replace(f,meta={**f.meta,"NumRx":[1,1]})))
        missing_gi = replace(f,meta={k:v for k,v in f.meta.items() if k!="GI"})
        self.assertEqual(audit([missing_gi])[1]["selected_gi"],{"missing":1})

    def test_exact_epoch_and_invalid_order(self):
        t = 2_000_000_000_000_000_000
        np.testing.assert_array_equal(relative_ns([t-1,t,t+1],t),[-1,0,1])
        for times in ([t,t],[t+1,t],[float(t)], [True], [2**70]):
            with self.subTest(times=times), self.assertRaises(ValueError):
                relative_ns(times,0)
        self.assertIsNone(gap_stats([])["max_ns"])
        self.assertIsNone(gap_stats([1])["median_ns"])

    def test_pair_boundaries_and_empty_bins(self):
        intervals = [99_999_999,100_000_000,350_000_000,350_000_001,100_000_000]
        t = np.r_[0,np.cumsum(intervals)]
        np.testing.assert_array_equal(eligible_pairs(t,[400]*5+[800]),[1,2])
        self.assertEqual(occupancy([-1,0,10,32,35],0,35,10),[1,1,0,1])
        with self.assertRaises(ValueError):
            eligible_pairs(t,[400])

    def test_fixture_join_and_nonoverwriting_demo(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/"demo"
            run(out)
            before = {p.name:p.read_bytes() for p in out.iterdir()}
            self.assertEqual(set(before),{"summary.json","features.csv"})
            with self.assertRaises(FileExistsError):
                run(out)
            self.assertEqual(before,{p.name:p.read_bytes() for p in out.iterdir()})
            self.assertEqual(json.loads(before["summary.json"])["selected_per_second"],[3,1,2,0])
            with (out/"features.csv").open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(sum(bool(r["next_pair_amp_rms_db"]) for r in rows),2)
            self.assertTrue(all(r["dataset"]=="synthetic" for r in rows))
            (out/"frames.csv").write_bytes((FIXTURE/"frames.csv").read_bytes())
            with (out/"tones.csv").open("w") as f:
                f.write("frame_id,tone_index,real,imag,reported_mag\n999,0,1,0,1\n")
            with self.assertRaisesRegex(ValueError,"unmatched"):
                read_frames(out)
