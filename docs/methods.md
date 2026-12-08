# Measurement contracts

## Decoded tables and quality

`frames.csv` has one unique `frame_id` per decoded observation, in strictly increasing `time_ns` order. This field is integer nanoseconds relative to the supplied event origin. Subtract epoch integers on their original clock before conversion to seconds. Duplicate or decreasing times raise an error. `tones.csv` has `frame_id,tone_index,real,imag,reported_mag`, in decoder order within each frame. An unmatched parent key is an error. Missing vectors, missing required metadata and malformed grids count as frame exclusions. A blank metadata field means unavailable. The fixture was generated independently of laboratory observations. [Generator](../examples/make_fixture.py) · [Metadata](../examples/synthetic/frames.csv) · [Tones](../examples/synthetic/tones.csv)

| Field | Meaning and strict selection |
| --- | --- |
| PacketFormat, MCS | Decoder format 1 (HT), modulation/coding index 7 |
| NumSTS, NumRx | One space-time stream and one receive dimension |
| CenterFreq, PacketCBW | 5180 MHz and 20 MHz |
| SubcarrierIndex, CSI, Mag | Exactly 57 ordered indices −28 through 28, finite nonzero complex vector, finite positive reported magnitude |
| GI | Guard interval in ns. Selection retains all GI categories. Pair eligibility compares both endpoints with 400 ns. |

The December source recorded index validity after selection. The portable gate requires the exact index grid up front. Its amplitude agreement diagnostic compares reported `20 log10(Mag)` with `20 log10(abs(H))` independently of that gate. A discrepancy remains visible. Decoder DC can be interpolated. MATLAB expects column vectors at its per-frame interface. RSSI1/RSSI2 use signed-byte conversion for values 128 through 255, then a −127 sentinel to describe which metadata fields are present. Unknown stays unknown. Physical antenna identity cannot be inferred from these categories.

`phyOccupancy` expands scalar metadata to each timestamp, checks matched array lengths and groups six-field configurations. It counts all frames and HT20 1×1 MCS0–7 frames per second from the first tick, retaining empty bins. Gap summaries use positive adjacent intervals, the median, nearest-rank 95th percentile and maximum. Python reports all and selected gaps separately. Selection exclusions measure decoded-row validity. Estimating RF packet loss would require a transmission denominator.

## Two amplitude policies

The October precheck required format 1, MCS7, one STS, one Rx and 57 magnitude rows. Calibration further required a 57-element column with at least 40 finite positive values. It retained valid DC, mapped invalid amplitudes to missing, converted to dB and subtracted the per-frame median. In each one-second bin, two or more packets support a per-tone median profile. Adjacent supported seconds yield the median absolute per-tone change. Gaps leave activity missing. The portable time window includes its start and excludes its stop, including in a final partial second. [Historical motion port](../matlab/motionProfile.m)

The executable quiet evaluation trims two seconds from both edges of each labeled segment. Bin centers in the resulting half-open interval contribute only when the count is at least two and activity is finite. MATLAB's `prctile(x,99)` on the first four chronological quiet segments supplies the threshold. Later quiet segments of the same session test strictly greater activity. Each segment reports eligible and supported bins, median activity and fraction above threshold. Sham summaries compare the preceding quiet segment with supported bins at [2,9) and [12,18) seconds after sham start, clipped to the sham segment. An empty denominator leaves the rate undefined. [Evaluation](../matlab/evaluateCalibration.m)

## Complex channel structure

For each strict row, `features` mean-centers dB amplitude over the 56 non-DC indices. For unit channel `U = H / abs(H)` it forms `U[k−1] U[k+1] conj(U[k])²` at centers −27…−2 and 2…27. Each triplet stays on one side of DC. A uniform gain cancels from amplitude shape, and global phase and a linear phase ramp cancel from curvature. Other receiver and propagation effects remain.

A specified half-open GI400 reference window supplies the mean amplitude shape and the normalized mean unit curvature at each center. A missing reference leaves static distances undefined. A curvature resultant at or below 1e−12 makes the whole curvature-reference RMS undefined. The amplitude reference remains usable. Each frame can be described against this reference. Window summaries restrict comparison frames to GI400. Baseline windows fitted to themselves have an in-sample interpretation. `split_baseline` fits each specified half and measures the other.

Dynamic RMS uses `sqrt(mean(abs(delta)²))` across tones, with amplitude differences and complex curvature chord differences. A pair must be adjacent in the **selected** stream, have GI400 at both ends and span 100,000,000 through 350,000,000 ns inclusive. Rejected decoded rows may intervene. Descriptive adjacent pairs can share an endpoint. For covariance, greedy chronological selection makes pair endpoints disjoint within the requested window.

Covariance uses real amplitude differences or wrapped angular differences `angle(Q₂ conj(Q₁))`. Center the delta rows and square their singular values divided by `n−1`. For eigenvalues λ, covariance RMS is `sqrt(sum(λ)/dimension)`, participation ratio is `sum(λ)²/sum(λ²)`, and top share is `max(λ)/sum(λ)`. Fewer than two rows gives undefined statistics. Constant deltas give zero RMS and undefined shares/rank. Equal-n draws sample disjoint pairs without replacement within each draw and return the median statistic over a bounded, seeded set of draws. Draws can overlap. Equal-time comparisons take medians in full half-open bins only when frame and wholly-contained pair minima are met. Each supported bin can then carry equal weight. [Implementation](../wirxn/structure.py)

## Video

FFmpeg automatically applies display rotation. The portable adapter selects every nth presented frame, scales to explicit output geometry, converts to grayscale, then reads `showinfo` for the scaled geometry, output ordinal, integer PTS and time base. Supply dimensions that preserve the intended display aspect ratio. Counts and geometry must agree with raw byte lengths. Missing declared source count remains unknown. A preview seek specifies a requested location and supplies no exact decoded timestamp. The adapter processes short local clips and limits requested pixel storage to 32 MiB.

Each named rectangle uses integer `[x1,y1,x2,y2)` bounds. For each sampled lag of one or two, take the signed background median of current minus previous intensities. Subtract it from each ROI's signed pixel difference, then report mean and P90 absolute corrected difference and the fraction at least five gray levels. Mean gray, mean absolute Laplacian and raw absolute difference expose texture and exposure effects. Hanning-window phase correlation on the desk estimates a diagnostic shift when each tile has standard deviation at least 0.5. Its output is a measurement of displacement.

Lag one uses OpenCV Farnebäck flow (0.5, 3, 15, 3, 5, 1.2, 0), discards eight pixels at every edge, then reports magnitude median/P90/mean, median horizontal/vertical components and fractions with vertical flow below −0.5 or above +0.5. Positive image y points down. Flow is pixels per sampled interval. Small crops and lag two leave flow fields empty. Compression, noise, exposure and refraction can all change these measurements. Each representation is processed independently. Ordinal correspondence and PTS comparisons alone do not establish pixel equivalence. [ROI and timestamp code](../wirxn/video.py)
