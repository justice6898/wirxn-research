import csv
from fractions import Fraction
import importlib.util
from pathlib import Path
import shutil
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from wirxn.decode import decode
from wirxn.video import (FLOW, Stamp, attach_times, event_relative, measure, regions,
                         shared_coverage, validate_stamps)
from wirxn.video_demo import run


def example_stamps():
    return [Stamp(i,3*i,t,Fraction(1,90)) for i,t in enumerate([1,3,8])]


HAS_CV = importlib.util.find_spec("cv2") is not None
HAS_CODEC = shutil.which("ffmpeg") and shutil.which("ffprobe")


class TimingTests(unittest.TestCase):
    def test_rational_origin_and_bin_boundaries(self):
        s = example_stamps()
        values = event_relative(s,3,[("mark",3)],"mark","pts")
        self.assertEqual(values,[Fraction(-2,90),0,Fraction(5,90)])
        rows = shared_coverage([98,100,101],100,s,3,[("mark",3)],"mark",[-2,0,1,100_000_000])
        self.assertEqual([(r["selected_csi_frames"],r["sampled_video_frames"]) for r in rows],
                         [(1,0),(1,1),(1,1)])
        for events,unit in [([],"pts"),([("mark",0),("mark",1)],"ns"),
                            ([("mark",0.1)],"ns"),([("mark",0)],"ms")]:
            with self.assertRaises(ValueError):
                event_relative(s,3,events,"mark",unit)

    def test_keys_and_order(self):
        s = example_stamps()
        good = dict(frame_index=2,previous_frame_index=0,lag_samples=2,roi="sample")
        self.assertEqual(attach_times([good],s,3)[0]["previous_pts"],1)
        for rows in [[good,good],[dict(good,frame_index=3)],[dict(good,previous_frame_index=1)]]:
            with self.assertRaises(ValueError):
                attach_times(rows,s,3)
        for bad in [Stamp(1,3,1,Fraction(1,90)), Stamp(1,2,8,Fraction(1,90)),
                    Stamp(1,3,12,Fraction(1,1000))]:
            with self.assertRaises(ValueError):
                validate_stamps([s[0],bad],3)

    def test_failed_or_incomplete_decode(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"synthetic"
            path.touch()
            with patch("wirxn.decode.probe_count",return_value=None), \
                    patch("wirxn.decode.subprocess.run",return_value=CompletedProcess([],0,b"abc")):
                with self.assertRaisesRegex(ValueError,"incomplete"):
                    decode(path,1,2,2,2)
            with patch("wirxn.decode.probe_count",return_value=None), \
                    patch("wirxn.decode.subprocess.run",return_value=CompletedProcess([],1,b"")):
                with self.assertRaisesRegex(RuntimeError,"status 1"):
                    decode(path,1,2,2,2)

    def test_invalid_regions(self):
        image = np.zeros((20,20),np.uint8)
        for boxes in ({},{"a":(0,0,21,1)},{"":(0,0,1,1)},{"a":(2,2,2,3)}):
            with self.assertRaises(ValueError):
                regions(image,boxes)
        with self.assertRaises(ValueError):
            regions(image.astype(float),{"a":(0,0,1,1)})


@unittest.skipUnless(HAS_CV,"optional OpenCV unavailable")
class RegionTests(unittest.TestCase):
    def test_brightness_background_texture_and_lags(self):
        a = np.full((48,48),30,np.uint8)
        b = a+7
        c = b.copy()
        c[:24,:24] += 9
        boxes = {"sample":(0,0,24,24),"desk":(24,0,48,24),"bg":(0,24,24,48)}
        rows = attach_times(measure([a,b,c],example_stamps(),3,boxes,"bg","desk"),example_stamps(),3)
        self.assertEqual(len(rows),9)
        sample = [r for r in rows if r["roi"]=="sample"]
        self.assertEqual([(r["pts"],r["previous_pts"]) for r in sample],[(3,1),(8,3),(8,1)])
        self.assertEqual([r["brightness_corrected_difference"] for r in sample],[0,9,9])
        self.assertEqual([r["changed_fraction_ge5"] for r in sample],[0,1,1])
        self.assertEqual(sample[0]["raw_abs_difference"],7)
        self.assertEqual(sample[0]["spatial_laplacian"],0)
        self.assertIsNone(sample[0]["desk_dx"])
        self.assertTrue(all(sample[2][k] is None for k in FLOW))
        self.assertEqual(sample[0]["flow_median"],0)
        with self.assertRaisesRegex(ValueError,"unmatched"):
            measure([a,b],example_stamps(),3,boxes,"bg","desk")

    def test_textured_reference_translation(self):
        a = np.random.default_rng(5).integers(0,255,(64,64),dtype=np.uint8)
        b = np.roll(a,2,axis=1)
        boxes = {"desk":(0,0,64,64),"bg":(0,0,5,5)}
        rows = measure([a,b],example_stamps()[:2],3,boxes,"bg","desk")
        self.assertAlmostEqual(rows[0]["desk_dx"],2,delta=.3)
        self.assertGreater(rows[0]["desk_shift_response"],0.7)
        self.assertGreater(rows[0]["flow_dx_median"],1)
        self.assertIsNone(rows[1]["flow_p90"])

    @unittest.skipUnless(HAS_CODEC,"optional FFmpeg and ffprobe unavailable")
    def test_synthetic_clip_to_csv(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/"output"
            count, n, declared = run(out)
            self.assertEqual((count,n),(4,15))
            self.assertIn(declared,(None,7))
            with (out/"timestamps.csv").open() as f:
                ts = list(csv.DictReader(f))
            self.assertEqual([int(r["source_frame_index"]) for r in ts],[0,2,4,6])
            times = [int(r["pts"])*Fraction(r["time_base"]) for r in ts]
            self.assertEqual(times,[0,Fraction(1,5),Fraction(1,2),Fraction(4,5)])
            with (out/"features.csv").open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len({(r["frame_index"],r["lag_samples"],r["roi"]) for r in rows}),15)
            self.assertTrue(all(r["dataset"]=="synthetic" for r in rows))
            with (out/"coverage.csv").open() as f:
                coverage = list(csv.DictReader(f))
            self.assertEqual([int(r["sampled_video_frames"]) for r in coverage],[2,2,0,0,0,0])
            self.assertEqual([int(r["selected_csi_frames"]) for r in coverage],[3,0,0,1,2,0])
            with self.assertRaises(FileExistsError):
                run(out)
