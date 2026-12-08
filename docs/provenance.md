# Method lineage and reproduction

The researcher chose the study question, built the measurement environment and conducted the experiments with graduate mentoring and faculty communication. PicoScenes and its parser supply capture and decoding. NumPy, OpenCV and FFmpeg supply numerical, image-processing and media primitives.

| Origin | Implementation here |
| --- | --- |
| Linux capture orchestration and MATLAB PHY comparison | Readiness, subprocess ownership, per-run output discovery and validation in a newly written offline supervisor. The original comparison expanded scalar or per-frame metadata against bundled hardware timestamps. |
| Executed MATLAB command sections | Per-packet PHY checks, signed receiver metadata, median-centered motion profiles and within-session quiet/sham evaluation. The basic packet adapter preserves decoder shapes. |
| Archived Python channel analysis | Log-amplitude shape, complex curvature, static references, GI/time-matched differences, disjoint-pair covariance, equal-size draws and equal-time bins. The MATLAB curvature function is a new counterpart to this Python method. |
| Video extraction transcription and stored feature tables | Presentation-order sampling, exact rational time base, background correction, desk displacement and lagged ROI features. The portable decoder checks scaled dimensions and supports bounded local clips. |
| Historical aggregate reanalysis | Archived decoder data and stored outputs supplied the figures and tables. The 17 motion-calibration medians agree with historical printed values within 0.000005 dB. |
| Synthetic examples | Generated CSVs, mock workers, hand-derived MATLAB packets and a variable-PTS clip exercise the interfaces independently of the research data. |

The original event scheduler and early phase unwrap/detrend/alignment code were unavailable. The offline scheduler and phase-curvature calculation have their own documented clock and signal contracts.

The [offline check](../checks/offline.py) verifies the environment, runs the unittest suite once and requires zero skips, then runs all three demo entrypoints into fresh directories. Hosted CI targets Ubuntu and Python 3.12 with headless OpenCV. Local execution used the existing OpenCV distribution. The MATLAB example has been inspected statically and still awaits execution in MATLAB. [Workflow](../.github/workflows/ci.yml) · [Offline commands](../README.md)

Two portable CSVs join ordered decoder tones to frame metadata by ID. Re-running the [generator](../examples/make_fixture.py) writes the same synthetic input on the tested environment. Expected counts and timestamp comparisons are exact. Floating-point features can differ slightly across library builds. [Measurement contracts](methods.md)
