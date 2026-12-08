"""Sample identity, rational PTS alignment and grayscale region measurements."""
from dataclasses import dataclass
from fractions import Fraction
from numbers import Integral

import numpy as np


@dataclass(frozen=True)
class Stamp:
    frame_index: int
    source_frame_index: int
    pts: int
    time_base: Fraction

    @property
    def seconds(self):
        return self.pts * self.time_base


def validate_stamps(stamps, stride):
    if type(stride) is not int or stride < 1:
        raise ValueError("stride must be a positive integer")
    for i, s in enumerate(stamps):
        if (type(s.frame_index) is not int or type(s.source_frame_index) is not int
                or s.frame_index != i or s.source_frame_index != i*stride
                or type(s.pts) is not int or not isinstance(s.time_base, Fraction)
                or s.time_base <= 0 or (i and s.time_base != stamps[0].time_base)
                or (i and s.seconds <= stamps[i-1].seconds)):
            raise ValueError("invalid sample identity, time base or PTS order")


def event_relative(stamps, stride, events, label, unit):
    """Events are (label, integer timestamp) on the explicitly related VIDEO clock."""
    validate_stamps(stamps, stride)
    scale = {"ns": Fraction(1,10**9), "pts": stamps[0].time_base if stamps else None}
    if unit not in scale or scale[unit] is None:
        raise ValueError("expected ns or ticks of a known video time base")
    by_name = {}
    for name, value in events:
        if not name or name in by_name or type(value) is not int:
            raise ValueError("event names must be unique and timestamps integral")
        by_name[name] = value*scale[unit]
    if label not in by_name:
        raise ValueError("missing video-clock event")
    return [s.seconds-by_name[label] for s in stamps]


def shared_coverage(csi_ns, csi_origin_ns, stamps, stride, video_events, label, edges_ns):
    """Count observations against exact event-relative edges on both clocks."""
    from .quality import integer, relative_ns
    edges = [integer(e) for e in edges_ns]
    if len(edges) < 2 or any(b <= a for a,b in zip(edges, edges[1:])):
        raise ValueError("coverage edges must strictly increase")
    csi = relative_ns(csi_ns, csi_origin_ns)
    video = [t*10**9 for t in event_relative(stamps,stride,video_events,label,"pts")]
    return [dict(start_ns=a, stop_ns=b, selected_csi_frames=int(((csi>=a) & (csi<b)).sum()),
                 sampled_video_frames=sum(a <= t < b for t in video))
            for a,b in zip(edges,edges[1:])]


def regions(image, boxes):
    if not isinstance(image, np.ndarray) or image.ndim != 2 or image.dtype != np.uint8:
        raise ValueError("expected a grayscale uint8 frame")
    if not boxes:
        raise ValueError("expected named regions")
    out = {}
    for name, box in boxes.items():
        if (not isinstance(name, str) or not name.strip() or len(box) != 4
                or not all(isinstance(v, Integral) and not isinstance(v,bool) for v in box)):
            raise ValueError("expected a named integer rectangle")
        x1,y1,x2,y2 = box
        if not (0 <= x1 < x2 <= image.shape[1] and 0 <= y1 < y2 <= image.shape[0]):
            raise ValueError("region outside frame")
        out[name] = image[y1:y2, x1:x2].copy()
    return out


def desk_shift(a, b):
    import cv2
    if min(a.shape) < 2 or min(a.std(), b.std()) < 0.5:
        return None, None, None
    win = cv2.createHanningWindow((a.shape[1],a.shape[0]), cv2.CV_32F)
    (dx,dy), response = cv2.phaseCorrelate(a.astype(np.float32), b.astype(np.float32), win)
    return dx, dy, response


FLOW = ("flow_median","flow_p90","flow_mean","flow_dx_median","flow_dy_median",
        "flow_up_fraction","flow_down_fraction")


def flow_features(a, b, lag):
    import cv2
    if lag != 1 or min(a.shape) <= 16:
        return dict.fromkeys(FLOW)
    field = cv2.calcOpticalFlowFarneback(a,b,None,0.5,3,15,3,5,1.2,0)[8:-8,8:-8]
    dx, dy = field[...,0], field[...,1]
    mag = np.hypot(dx, dy)
    return dict(zip(FLOW, map(float, (np.median(mag),np.percentile(mag,90),mag.mean(),
                                     np.median(dx),np.median(dy),(dy < -0.5).mean(),
                                     (dy > 0.5).mean()))))


def measure(images, stamps, stride, boxes, background, desk):
    import cv2
    validate_stamps(stamps, stride)
    if len(images) != len(stamps) or background not in boxes or desk not in boxes:
        raise ValueError("unmatched timestamps or missing reference regions")
    rows, history = [], []
    for i, image in enumerate(images):
        current = regions(image, boxes)
        if image.shape != images[0].shape:
            raise ValueError("image dimensions changed")
        for lag, previous in enumerate(reversed(history), start=1):
            shift = float(np.median(current[background].astype(np.int16)-previous[background]))
            dx, dy, response = desk_shift(previous[desk],current[desk])
            for name, tile in current.items():
                old = previous[name]
                diff = tile.astype(np.int16)-old
                corrected = np.abs(diff-shift)
                rows.append(dict(frame_index=i, previous_frame_index=i-lag, lag_samples=lag,
                                 roi=name, mean_gray=float(tile.mean()),
                                 spatial_laplacian=float(np.abs(cv2.Laplacian(tile, cv2.CV_32F)).mean()),
                                 raw_abs_difference=float(np.abs(diff).mean()),
                                 brightness_corrected_difference=float(corrected.mean()),
                                 corrected_difference_p90=float(np.percentile(corrected,90)),
                                 changed_fraction_ge5=float((corrected >= 5).mean()),
                                 background_signed_shift=shift, desk_dx=dx, desk_dy=dy,
                                 desk_shift_response=response, **flow_features(old,tile,lag)))
        history = (history+[current])[-2:]
    return rows


def attach_times(rows, stamps, stride):
    """Exact relational join by sampled presentation ordinals within one representation."""
    validate_stamps(stamps, stride)
    seen, out = set(), []
    for row in rows:
        i, j, lag = (row[k] for k in ("frame_index","previous_frame_index","lag_samples"))
        key = i, lag, row["roi"]
        if (any(type(x) is not int for x in (i,j,lag)) or not 0 <= j < i < len(stamps)
                or not key[2] or lag not in (1,2) or i-j != lag or key in seen):
            raise ValueError("duplicate or unmatched feature key")
        seen.add(key)
        out.append(dict(row, pts=stamps[i].pts, previous_pts=stamps[j].pts,
                        time_base=str(stamps[i].time_base)))
    return out
