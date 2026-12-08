"""Run the full offline suite once, then verify three independent CLI receipts."""
import argparse
import csv
import json
from fractions import Fraction
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

import cv2
import numpy as np


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    output = parser.parse_args().output_dir
    for binary in ("ffmpeg","ffprobe"):
        require(shutil.which(binary), f"{binary} is required")
        version = subprocess.check_output([binary,"-version"],text=True).splitlines()[0]
        print(version,flush=True)
    for listing, names in (("-encoders",["ffv1"]),("-decoders",["ffv1"]),
                           ("-filters",["showinfo","testsrc2","select","scale","setpts"])):
        text = subprocess.check_output(["ffmpeg","-hide_banner",listing],text=True)
        available = {parts[1] for line in text.splitlines() if len(parts:=line.split())>=2}
        require(set(names)<=available, f"missing FFmpeg capability in {listing}")
    print(f"Python {sys.version.split()[0]}, NumPy {np.__version__}, OpenCV {cv2.__version__}",flush=True)
    output.mkdir(mode=0o700)
    tests = unittest.defaultTestLoader.discover("tests")
    result = unittest.TextTestRunner(verbosity=2).run(tests)
    require(result.testsRun>0 and result.wasSuccessful() and not result.skipped,
            "full offline suite requires passing tests and zero skips")

    def invoke(module, name, *extra):
        subprocess.run([sys.executable,"-B","-m",module,"--output-dir",str(output/name),*extra],
                       check=True,timeout=45)
    invoke("wirxn.demo","csi")
    invoke("acquisition.run","acquisition","--run-id","synthetic")
    invoke("wirxn.video_demo","video")
    csi = json.loads((output/"csi/summary.json").read_text())
    require((csi["decoded"],csi["selected"],len(csi["rejected"]),len(csi["gi400_pair_frame_ids"]),
             csi["selected_gaps"]["max_ns"])==(10,6,4,2,1_400_000_000),"CSI contract")
    require(len(read_rows(output/"csi/features.csv"))==6,"CSI output rows")
    acq = json.loads((output/"acquisition/manifest.json").read_text())
    require(acq["status"]=="PASS" and acq["capture_valid"] and acq["cleanup_complete"]
            and len(acq["events"])==4 and len(acq["outputs"])==1 and acq["outputs"][0]["bytes"]>10000
            and set(acq["children"])=={"probe","logger"}
            and all(c["exit_code"]==0 and c["acknowledged"] for c in acq["children"].values()),
            "acquisition lifecycle contract")
    with (output/"acquisition/events.tsv").open() as f:
        events = list(csv.DictReader(f,delimiter="\t"))
    require([r["event"] for r in events]==[r["event"] for r in acq["events"]],"event TSV")
    times = read_rows(output/"video/timestamps.csv")
    require([int(r["pts"])*Fraction(r["time_base"]) for r in times]==
            [0,Fraction(1,5),Fraction(1,2),Fraction(4,5)],"video timestamps")
    require(len(read_rows(output/"video/features.csv"))==15 and
            len(read_rows(output/"video/coverage.csv"))==6,"video feature and coverage rows")
    print(f"{result.testsRun} tests passed, zero skipped. All three CLI receipts verified.")


if __name__ == "__main__":
    main()
