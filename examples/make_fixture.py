"""Create two synthetic decoded tables in a NEW directory."""
import argparse
import cmath
import csv
from pathlib import Path


def generate(directory):
    directory = Path(directory)
    directory.mkdir()
    times_ms = [0, 90, 200, 300, 400, 800, 1500, 1800, 2000, 2200]
    with (directory/"frames.csv").open("x", newline="") as frames, \
         (directory/"tones.csv").open("x", newline="") as tones:
        fw, tw = csv.writer(frames), csv.writer(tones)
        fw.writerow(["frame_id","time_ns","PacketFormat","MCS","NumSTS","NumRx","CenterFreq","PacketCBW","GI"])
        tw.writerow(["frame_id","tone_index","real","imag","reported_mag"])
        for i, t in enumerate(times_ms):
            fw.writerow([i,t*1_000_000,1,2 if i == 1 else 7,1,"" if i == 3 else 1,
                         5180,20,800 if i == 8 else 400])
            for k in range(-28,29):
                amplitude = 1 + (i+1)*(k+30)/1000
                h = amplitude * cmath.exp(1j*(0.02*k + 0.00005*i*k*k))
                if i == 5 and k == 0:
                    h = 0j
                idx = 29 if i == 6 and k == 28 else k
                tw.writerow([i,idx,format(h.real,".12g"),format(h.imag,".12g"),format(amplitude,".12g")])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-dir", type=Path, required=True)
    generate(p.parse_args().output_dir)
