"""Within-session structure of quality-selected complex channel vectors."""
import numpy as np

from .quality import TONES, eligible_pairs, integer, relative_ns


def features(channel):
    h = np.asarray(channel)
    if (h.ndim != 2 or h.shape[1] != len(TONES) or not np.iscomplexobj(h)
            or not np.all(np.isfinite(h) & (np.abs(h) > 0))):
        raise ValueError("expected finite nonzero complex rows on the ordered 57-index grid")
    h = h.astype(np.complex128)
    a = 20 * np.log10(np.abs(h[:, TONES != 0]))
    u = h / np.abs(h)
    k = np.flatnonzero((np.abs(TONES) >= 2) & (np.abs(TONES) <= 27))
    q = u[:, k-1] * u[:, k+1] * np.conj(u[:, k])**2
    return a - a.mean(axis=1, keepdims=True), q


def rms(x):
    return np.sqrt(np.mean(np.abs(x)**2, axis=-1))


def window(bounds):
    lo, hi = map(integer, bounds)
    if hi <= lo:
        raise ValueError("expected positive half-open window in ns")
    return lo, hi


def compare(times_ns, gi, channel, reference_window):
    """Frame RMS to a specified GI400 reference and supported adjacent differences."""
    t = relative_ns(times_ns, 0)
    pairs = eligible_pairs(t, gi)
    a, q = features(channel)
    if len(a) != len(t):
        raise ValueError("channel and clock lengths differ")
    lo, hi = window(reference_window)
    ref = (t >= lo) & (t < hi) & (np.asarray(gi) == 400)
    static = np.full((len(t), 2), np.nan)
    if np.any(ref):
        static[:, 0] = rms(a - a[ref].mean(axis=0))
        qbar = q[ref].mean(axis=0)
        if np.all(np.abs(qbar) > 1e-12):
            static[:, 1] = rms(q - qbar / np.abs(qbar))
    amp_delta = a[pairs+1] - a[pairs]
    chord = q[pairs+1] - q[pairs]
    angle_delta = np.angle(q[pairs+1] * q[pairs].conj())
    return {"reference_count": int(ref.sum()), "static": static, "left": pairs,
            "dynamic": np.column_stack((rms(amp_delta), rms(chord))),
            "amp_delta": amp_delta, "angle_delta": angle_delta}


def covariance_spectrum(deltas):
    """Centered sample covariance via singular values. Return RMS, PR and top share."""
    x = np.asarray(deltas, dtype=float)
    if x.ndim != 2 or x.shape[1] == 0 or not np.isfinite(x).all():
        raise ValueError("expected finite rows of real-valued deltas")
    if len(x) < 2:
        return np.full(3, np.nan)
    centered = x-x[0]
    centered -= centered.mean(axis=0)
    eig = np.linalg.svd(centered, compute_uv=False)**2 / (len(x)-1)
    total = eig.sum()
    if total == 0:
        return np.array([0, np.nan, np.nan])
    weights = eig/total
    return np.array([np.sqrt(total/x.shape[1]), 1/(weights@weights), weights[0]])


def disjoint_positions(left):
    left = [integer(i) for i in left]
    if any(i < 0 for i in left) or any(b <= a for a,b in zip(left, left[1:])):
        raise ValueError("pair starts must be sorted and distinct")
    positions = []
    for pos, start in enumerate(left):
        if not positions or start > left[positions[-1]] + 1:
            positions.append(pos)
    return np.array(positions, dtype=int)


def equal_n(result, times_ns, bounds, n, draws, seed):
    """Median spectrum over bounded disjoint-pair draws in one window."""
    t = relative_ns(times_ns, 0)
    lo, hi = window(bounds)
    left = result["left"]
    inside = np.flatnonzero((t[left] >= lo) & (t[left+1] < hi))
    pool = inside[disjoint_positions(left[inside])]
    n, draws = integer(n), integer(draws)
    if n < 2 or not 1 <= draws <= 1000:
        raise ValueError("require n >= 2 and 1..1000 draws")
    if len(pool) < n:
        return len(pool), np.full((2, 3), np.nan)
    rng = np.random.default_rng(seed)
    samples = []
    for _ in range(draws):
        ids = rng.choice(pool, n, replace=False)
        samples.append([covariance_spectrum(result[key][ids]) for key in ("amp_delta","angle_delta")])
    return len(pool), np.median(samples, axis=0)


def equal_time_bins(result, times_ns, gi, bounds, width_ns, min_frames, min_pairs):
    """Per-bin medians. Full bins only; unsupported rows retain NaN values."""
    t = relative_ns(times_ns, 0)
    gi = np.asarray(gi)
    lo, hi = window(bounds)
    width, nf, npair = map(integer, (width_ns, min_frames, min_pairs))
    if min(width, nf, npair) < 1 or gi.shape != t.shape:
        raise ValueError("invalid bin requirements or metadata length")
    left = result["left"]
    rows = []
    for start in range(lo, hi-width+1, width):
        stop = start+width
        frame = (t >= start) & (t < stop) & (gi == 400)
        pair = (t[left] >= start) & (t[left+1] < stop)
        values = np.full(4, np.nan)
        if frame.sum() >= nf and pair.sum() >= npair:
            values = np.r_[np.median(result["static"][frame], axis=0),
                           np.median(result["dynamic"][pair], axis=0)]
        rows.append((start, int(frame.sum()), int(pair.sum()), values))
    return rows


def split_baseline(times_ns, gi, channel, first, second, min_frames=5):
    """Two same-session fits, each evaluated on the other half."""
    if integer(min_frames) < 1:
        raise ValueError("minimum frame count must be positive")
    if window(first)[1] > window(second)[0]:
        raise ValueError("baseline windows must be ordered and disjoint")
    t = relative_ns(times_ns, 0)
    output = []
    for ref, test in ((first, second), (second, first)):
        fit = compare(t, gi, channel, ref)
        use = (t >= test[0]) & (t < test[1]) & (np.asarray(gi) == 400)
        value = np.full(2, np.nan)
        if fit["reference_count"] >= min_frames and use.sum() >= min_frames:
            value = np.median(fit["static"][use], axis=0)
        output.append((fit["reference_count"], int(use.sum()), value))
    return output
