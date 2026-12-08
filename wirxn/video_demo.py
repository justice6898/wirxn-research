"""Generate and measure a short synthetic variable-PTS clip locally."""
import argparse
import csv
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from .decode import decode
from .demo import FIXTURE
from .quality import audit, read_frames
from .video import attach_times, measure, shared_coverage


def run(out):
    with TemporaryDirectory() as tmp:
        clip = Path(tmp)/"synthetic.mkv"
        subprocess.run(["ffmpeg","-nostdin","-v","error","-n","-f","lavfi","-i",
                        "testsrc2=size=64x48:rate=10","-frames:v","7","-vf",
                        "setpts=N+floor(N/3)","-fps_mode","passthrough","-c:v","ffv1",
                        str(clip)],check=True,timeout=30)
        images, stamps, declared = decode(clip,2,64,48,8)
        boxes = {"sample":(0,0,32,24),"desk":(32,0,64,24),"background":(0,24,32,48)}
        rows = attach_times(measure(images,stamps,2,boxes,"background","desk"),stamps,2)
    timestamps = [dict(frame_index=s.frame_index,source_frame_index=s.source_frame_index,
                       pts=s.pts,time_base=str(s.time_base),video_time_s=str(float(s.seconds)))
                  for s in stamps]
    out = Path(out)
    out.mkdir()
    selected, _ = audit(read_frames(FIXTURE))
    coverage = shared_coverage([f.time_ns for f in selected], 0, stamps, 2,
                               [("fixture_start", stamps[0].pts)], "fixture_start",
                               range(0,3_000_000_001,500_000_000))
    for name, table in (("features",rows),("timestamps",timestamps),("coverage",coverage)):
        with (out/(name+".csv")).open("x",newline="") as f:
            writer = csv.DictWriter(f,fieldnames=["dataset",*table[0]])
            writer.writeheader()
            writer.writerows(dict(row,dataset="synthetic") for row in table)
    return len(stamps), len(rows), declared


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-dir", required=True, type=Path)
    frames, rows, declared = run(p.parse_args().output_dir)
    print(f"Synthetic video: {frames} sampled frames, {rows} feature rows, declared frames {declared}.")
