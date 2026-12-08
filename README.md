# WiRxn — Wireless Sensing Research

I lead an independent wireless sensing study as an Undergraduate Researcher in The Ohio State University's Wireless Networking Lab. I designed the experiments, built the measurement environment, and developed a CSI and video analysis workflow to investigate whether commodity Wi-Fi can sense subtle physical changes during chemical reactions without contact with the vessel.

The system combines an Intel AX210 Linux receiver, OpenWrt, PicoScenes, MATLAB, Python, OpenCV and FFmpeg. I use controlled quiet, motion, sham and reaction measurements to separate changes in the wireless channel from measurement and environmental effects.

| Historical measurement and processing scope | Count |
| --- | ---: |
| Decoded CSI frames across nine archived datasets | **25,209** |
| Selected CSI frames in two December recordings | **4,994 / 7,785** |
| Sampled video frames across four representations of two recordings | **15,358** |
| ROI/lag feature records | **184,224** |

[Measurement scope and evidence](evidence/README.md) · [System and clock architecture](docs/architecture.md)

## Engineering highlights

- **Wireless acquisition and Linux systems:** integrated the AX210 receiver, OpenWrt access point and PicoScenes capture workflow at 5.18 GHz / HT20. The portable [acquisition supervisor](acquisition/run.py) exercises readiness barriers, monotonic event scheduling, child-process cleanup, bounded signal escalation and hashed output receipts with local synthetic workers. The [argument builder](acquisition/plan.py) documents the historical Linux capture invocation without changing the network.
- **MATLAB CSI pipeline:** [adapt basic decoded packet cells](matlab/adaptDecodedPackets.m), [inspect bundled PHY metadata](matlab/bundledOccupancy.m), preserve complex array shapes and decoder ordinals, and [filter frames](matlab/frameQuality.m) by radio configuration, magnitude validity and tone indices. [Motion profiles](matlab/motionProfile.m) and [quiet/sham calibration](matlab/evaluateCalibration.m) handle gaps, threshold fitting and later quiet evaluation.
- **Complex signal processing:** [channel structure analysis](wirxn/structure.py) calculates 56 non-DC log-amplitude features and 52 phase-curvature features, cancelling uniform gain and common/linear phase effects in their respective representations. It implements GI/time-matched frame differences, split-baseline comparisons, disjoint-pair covariance spectra, participation ratio, equal-size draws and equal-time bins.
- **Computer vision and timing:** [FFmpeg decoding](wirxn/decode.py) preserves sampled frame ordinals and rational presentation timestamps; [OpenCV analysis](wirxn/video.py) measures brightness-corrected ROI changes, image texture, phase-correlation displacement and Farnebäck optical flow. Explicit clock anchors and coverage bins connect video features with CSI observations without silently filling gaps.

## What the measurements show

### PHY selection changes temporal coverage

In two December recordings, the maximum interval between decoded frames was below 0.65 s. After matching PHY and CSI quality conditions, the maximum gaps grew to **11.16 s and 13.45 s**. This motivates checking both guard intervals and elapsed time at the endpoints of each channel-change measurement. [Aggregate counts and gap durations](evidence/capture-quality.csv)

![Stacked counts of selected and excluded frames in two recordings, alongside maximum gaps before and after selection](figures/capture-quality.png)

### Motion and sham calibration

In one historical session, 3,140 of 4,114 decoded packets met the earlier PHY and amplitude-quality policy. Using median-centered dB profiles and adjacent supported one-second bins, **all eight motion/sham segment medians exceeded all nine quiet segment medians** in that session. The 17 reported medians were independently recalculated from archived measurements within 0.000005 dB of the original rounded MATLAB output. [Segment values and coverage](evidence/motion-calibration.csv)

![Median amplitude-profile change across the 17 quiet, movement and sham segments of one historical session](figures/motion-calibration.png)

The original/compressed video comparison also checked 7,679 corresponding sampled-frame pairs; the maximum representation-to-representation PTS difference was 8.33 ms (not camera-to-CSI synchronization accuracy). [Evidence definitions](evidence/README.md)

## Run the offline workflow

The offline examples exercise the processing and validation contracts without laboratory hardware or private measurements. The full Python suite contains 30 tests, including actual FFmpeg generation/decoding and acquisition failure-path tests. It passed locally on macOS and Linux; the hosted workflow is configured in [GitHub Actions](.github/workflows/ci.yml).

From the repository root, use Python 3.12 or newer with NumPy, OpenCV and FFmpeg/ffprobe. The [CI dependency list](requirements-ci.txt) selects headless OpenCV. For a fresh virtual environment, install the Python dependencies with `python -m pip install -r requirements-ci.txt` and provide FFmpeg/ffprobe on PATH. If using an existing interpreter with these dependencies, skip installation and set `PYTHON` to its path.

```sh
export PYTHON="${PYTHON:-python3}"
export PYTHONDONTWRITEBYTECODE=1
work=$(mktemp -d "${TMPDIR:-/tmp}/wirxn-demo.XXXXXXXX")
"$PYTHON" -m checks.offline --output-dir "$work/offline"
```

| Demo output | Expected result |
| --- | --- |
| `acquisition/` | Four event timestamps, two acknowledged child exits, one validated synthetic capture and a manifest |
| `csi/` | 6 of 10 frames selected, four distinct rejection reasons, two eligible GI400 pairs, 1.4 s maximum selected gap |
| `video/` | Four sampled presentation timestamps, 15 ROI/lag rows and six shared-coverage bins |

[Full numerical methods](docs/methods.md) · [Method lineage and reproduction](docs/provenance.md)

With MATLAB available, run the [synthetic example](matlab/demoSynthetic.m) from the same project root. It exercises packet adaptation, PHY quality checks, complex channel invariants, quiet/sham calibration and plotting. The optional [raw capture adapter](matlab/readCapture.m) uses an externally installed PicoScenes parser.

```matlab
addpath('matlab')
demoSynthetic(tempname)
```

## Research status

The study is ongoing. Historical measurements establish acquisition, processing and within-session calibration results; chemistry-specific detection remains under investigation. The published offline acquisition example uses synthetic processes, and the new MATLAB example awaits runtime verification. Historical aggregates and synthetic examples are explicitly separated; the counts above are processing totals, not independent experiments or detection accuracy.

[Rights and third-party attribution](LICENSE-NOTICE.md)
