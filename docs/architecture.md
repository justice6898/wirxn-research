# From acquisition to decoded frames

The working acquisition environment paired an Intel AX210 on a Dell OptiPlex 7050 running Linux 6.5.0-15-generic with an OpenWrt access point on channel 36, 5.18 GHz, HT20. The researcher integrated the custom driver and PicoScenes logger. Earlier work with an AX200, a TP-Link setup and a 6.8-era kernel belongs to a different stage of the project. Scheduled ICMP probes at a nominal 200 ms interval provided traffic. Decoded-frame timing and coverage must be measured from the capture.

### Acquisition lifecycle

The historical comparison script checked its kernel, took a per-run marker, associated probe and logger logs with the run, and bounded logger time using an interrupt followed by a kill grace period. It expected exactly one new capture above 10,000 bytes. Its experimental branch requested a temporary AP rate mask and included immediate cleanup on exit or interruption plus a delayed restore safeguard. Evidence for this script is static. Actual rate locking and restoration have no verified execution receipt.

One historical startup receipt shows about 21 seconds between loading and logger readiness. The new supervisor waits for explicit readiness from both synthetic children before anchoring its monotonic deadlines. Each event gets its own integer wall-clock nanosecond stamp in the two-column TSV. The manifest preserves the planned offset, actual monotonic offset and lateness separately. A scheduled clear records the scheduler's action. A physical clear would need an observation.

The supervisor creates a fresh private run directory, marks its start and inventories the empty capture directory. It monitors both children during readiness and scheduling, interrupts and waits for its own processes, and escalates only for a child that fails to stop. A passing run requires all four events, two normal acknowledged exits and exactly one new regular synthetic file over 10,000 bytes. The suffix and payload identify the dummy output. The size check exercises the historical receipt rule and cannot establish parsability. SIGINT, TERM, timeouts and early exits leave failure evidence. [Supervisor](../acquisition/run.py) · [Process tests](../tests/test_acquisition.py)

The historical launcher passed one quoted argument to PicoScenes. The observed interactive launch included `--plot`; the bounded capture source omitted it. These are hardware-dependent templates, reproduced here as text. The nominal probe cadence is independent of the decoded CSI rate.

```text
PicoScenes "-d debug -i <receiver-id> --mode logger"
ping -I <connected-interface> -i 0.2 <target>
```

The portable entrypoint can start only its two local Python workers. The separate `capture_argv` function validates inputs and returns the historical argument lists as data. Live acquisition would additionally require an authorized Linux setup, connected link, driver, external logger and observed readiness. [Planner and argument builder](../acquisition/plan.py)

### Decoder boundary

PicoScenes and the MATLAB parser are third-party components. Early `opencsi` outputs could bundle many observations into a single cell, or return basic per-packet cells. Cell count alone cannot establish the decoded frame count. Later extraction preferred `read_rxs_log` for per-packet decoding and fell back to `opencsi`. The historical archive check compared packet count, selected-mask alignment, exact epoch, complex values, decoder index and magnitude after reconstruction and read-back. Parser identity was recorded with the archive.

The portable pipeline starts after decoding. One reader joins metadata and ordered tones by frame ID. The MATLAB occupancy function also accepts bundled metadata with an explicit clock unit. The older comparison divided hardware `Timestamp` ticks by one million. December `SystemTime` used epoch nanoseconds. The caller must supply the appropriate clock and reference event. [CSV adapter](../matlab/readDecoded.m) · [Bundle occupancy](../matlab/phyOccupancy.m) · [Integer subtraction](../matlab/relativeTicks.m)

### Basic packet records

For basic decoded cells, use the original one-based ordinal to trace a selection or rejection. Missing or non-uint64 epoch values, epochs beyond signed int64 range, and times at or below the last accepted tick are accounted for in the adapter audit. Other timed rows enter the quality check with their original shapes and available fields. The seven historical decoded sets included 53×1, 57×1 and multi-stream arrays. In the motion session 3,147 records had a 57×1 complex shape but only 3,140 passed the historical magnitude/PHY policy. Clockless or bundled data cannot establish per-packet complex measurements by reshaping. A vector hardware clock supports explicitly unit-labeled metadata occupancy. [Decoded adapter](../matlab/adaptDecodedPackets.m) · [Bundled metadata](../matlab/bundledOccupancy.m)

For an already decoded basic cell array in MATLAB, `[frames,audit] = adaptDecodedPackets(packets)` preserves all input ordinals in `audit`. Apply `q = frameQuality(frames,originNs)` with an explicitly supplied int64 origin from the same clock. The raw-file alternative is `[frames,audit,parser] = readCapture(localFile)` in an authorized external toolbox environment. Use `bundledOccupancy(cells,"us")` only for a hardware Timestamp known to count microseconds.

### Camera time

Camera measurements retain the presentation ordinal, integer PTS and rational time base. The synthetic video demo pairs a known event in its generated clip with an explicitly supplied origin in the synthetic CSI clock. The shared report counts observations in half-open bins, including bins where one modality has no coverage. The historical original/compressed PTS comparison paired known corresponding source ordinals within a recording. Absolute camera-to-CSI alignment would require additional clock evidence. [Coverage and alignment](../wirxn/video.py) · [Executable synthetic example](../wirxn/video_demo.py)
