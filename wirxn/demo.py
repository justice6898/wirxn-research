"""Run the decoded-channel example on the shipped synthetic fixture."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np

from .quality import SECOND, audit, occupancy, read_frames
from .structure import compare

FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "synthetic"


def run(output_dir):
    frames = read_frames(FIXTURE)
    selected, summary = audit(frames)
    t = [f.time_ns for f in selected]
    fit = compare(t, [f.meta["GI"] for f in selected],
                  np.stack([f.channel for f in selected]), (0, SECOND//2))
    counts = occupancy(t, 0, 4*SECOND)
    summary.update(dataset="synthetic", reference_window_ns=[0, SECOND//2],
                   reference_frames=fit["reference_count"], selected_per_second=counts)
    out = Path(output_dir)
    out.mkdir()
    with (out/"summary.json").open("x") as f:
        json.dump(summary, f, indent=2, allow_nan=False)
        f.write("\n")
    with (out/"features.csv").open("x", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["dataset","frame_id","relative_ns","gi_ns","amp_reference_rms_db",
                         "curvature_reference_chord_rms","next_pair_amp_rms_db","next_pair_chord_rms"])
        dynamic = dict(zip(fit["left"],fit["dynamic"]))
        for i, frame in enumerate(selected):
            writer.writerow(["synthetic",frame.frame_id,frame.time_ns,frame.meta["GI"],
                             *fit["static"][i],*dynamic.get(i,("", ""))])
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    summary = run(parser.parse_args().output_dir)
    print(f"Synthetic CSI: {summary['selected']}/{summary['decoded']} selected, "
          f"{len(summary['gi400_pair_frame_ids'])} supported GI400 pairs.")
