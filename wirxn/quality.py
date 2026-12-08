"""Quality accounting on decoded records with integer nanosecond clocks."""
from collections import Counter
import csv
from dataclasses import dataclass
from numbers import Integral, Real
from pathlib import Path

import numpy as np

TONES = np.arange(-28, 29)
PHY = {"PacketFormat": 1, "MCS": 7, "NumSTS": 1, "NumRx": 1,
       "CenterFreq": 5180, "PacketCBW": 20}
SECOND = 1_000_000_000


@dataclass
class Frame:
    frame_id: int
    time_ns: int
    meta: dict
    index: np.ndarray
    channel: np.ndarray
    magnitude: np.ndarray


def integer(value):
    if not isinstance(value, Integral) or isinstance(value, (bool, np.bool_)):
        raise ValueError("clock and count inputs require integers")
    return int(value)


def relative_ns(times, origin_ns):
    """Subtract with Python integers before narrowing to signed relative ns."""
    origin = integer(origin_ns)
    rel = [integer(t) - origin for t in times]
    if any(b <= a for a, b in zip(rel, rel[1:])):
        raise ValueError("timestamps must increase strictly in presentation order")
    if any(abs(t) > 2**63 - 1 for t in rel) or (rel and rel[-1]-rel[0] > 2**63-1):
        raise ValueError("relative clock span exceeds int64")
    return np.asarray(rel, dtype=np.int64)


def read_frames(directory):
    """Read the two-table decoded schema. Preserve row and tone order."""
    directory = Path(directory)
    with (directory / "frames.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    ids = [int(r["frame_id"]) for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate frame key")
    groups = {key: [] for key in ids}
    with (directory / "tones.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            key = int(row["frame_id"])
            if key not in groups:
                raise ValueError("unmatched tone frame key")
            groups[key].append(row)
    frames = []
    for key, row in zip(ids, rows):
        tones = groups[key]
        metadata = {name: int(row[name]) if row[name] else None for name in (*PHY, "GI")}
        frames.append(Frame(key, int(row["time_ns"]), metadata,
                            np.array([int(t["tone_index"]) for t in tones]),
                            np.array([complex(float(t["real"]), float(t["imag"]))
                                      for t in tones], dtype=complex),
                            np.array([float(t["reported_mag"]) for t in tones])))
    relative_ns([f.time_ns for f in frames], 0)
    return frames


def exclusions(frame):
    reasons = []
    for key, expected in PHY.items():
        value = frame.meta.get(key)
        if value is None:
            reasons.append("missing_" + key)
        elif (not isinstance(value, Real) or isinstance(value,(bool,np.bool_))
              or value != expected):
            reasons.append("wrong_" + key)
    if not np.array_equal(frame.index, TONES):
        reasons.append("tone_index")
    h, mag = np.asarray(frame.channel), np.asarray(frame.magnitude)
    if (h.shape != (57,) or not np.iscomplexobj(h) or not np.all(np.isfinite(h))
            or not np.all(np.abs(h) > 0)):
        reasons.append("complex_vector")
    if (mag.shape != (57,) or not np.issubdtype(mag.dtype, np.number)
            or np.iscomplexobj(mag) or not np.all(np.isfinite(mag) & (mag > 0))):
        reasons.append("reported_magnitude")
    return reasons


def eligible_pairs(times_ns, gi, target=400):
    times = relative_ns(times_ns, 0)
    gi = np.asarray(gi)
    if gi.shape != times.shape:
        raise ValueError("one guard interval required per selected frame")
    dt = np.diff(times)
    return np.flatnonzero((gi[:-1] == target) & (gi[1:] == target)
                          & (dt >= 100_000_000) & (dt <= 350_000_000))


def gap_stats(times_ns):
    gaps = np.diff(relative_ns(times_ns, 0))
    if not gaps.size:
        return {"max_ns": None, "median_ns": None, "p95_ns": None, "over_1s": 0}
    return {"max_ns": int(gaps.max()), "median_ns": float(np.median(gaps)),
            "p95_ns": int(np.sort(gaps)[(95*len(gaps)+99)//100-1]),
            "over_1s": int(np.sum(gaps > SECOND))}


def occupancy(times_ns, start_ns, stop_ns, width_ns=SECOND):
    """Half-open bins on an explicit observation interval, including empty bins."""
    start, stop, width = map(integer, (start_ns, stop_ns, width_ns))
    if stop <= start or width <= 0:
        raise ValueError("invalid occupancy interval")
    times = relative_ns(times_ns, 0)
    counts = Counter((int(t)-start)//width for t in times if start <= t < stop)
    return [counts[i] for i in range((stop-start+width-1)//width)]


def audit(frames):
    times = [f.time_ns for f in frames]
    relative_ns(times, 0)
    if len({f.frame_id for f in frames}) != len(frames):
        raise ValueError("duplicate frame key")
    selected, rejected = [], {}
    for frame in frames:
        why = exclusions(frame)
        if why:
            rejected[frame.frame_id] = why
        else:
            selected.append(frame)
    sel_time = [f.time_ns for f in selected]
    gi = [f.meta.get("GI") for f in selected]
    pairs = eligible_pairs(sel_time, gi)
    errors = [np.max(np.abs(20*np.log10(f.magnitude) - 20*np.log10(np.abs(f.channel))))
              for f in selected]
    return selected, {"decoded": len(frames), "selected": len(selected), "rejected": rejected,
                      "selected_gi": dict(Counter(str(g) if g is not None else "missing" for g in gi)),
                      "all_gaps": gap_stats(times), "selected_gaps": gap_stats(sel_time),
                      "gi400_pair_frame_ids": [[selected[i].frame_id, selected[i+1].frame_id]
                                               for i in pairs],
                      "max_reported_vs_complex_db": float(max(errors)) if errors else None}
