"""Build an inert experiment manifest. This module only writes JSON to stdout."""
import argparse
import ipaddress
import json
import re

STAGES = ("baseline_start", "cue_scheduled", "clear_scheduled", "end_scheduled")


def capture_argv(interface, target, receiver, interval_ms):
    """Describe the historical Linux invocation. Return data only."""
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,14}", interface):
        raise ValueError("invalid interface")
    address = ipaddress.IPv4Address(target)
    if address.is_multicast or address.is_unspecified or int(address) == 2**32-1:
        raise ValueError("expected a unicast target")
    if type(receiver) is not int or receiver < 1 or receiver > 65535:
        raise ValueError("invalid receiver selection")
    seconds = positive(interval_ms) / 1000
    return {"probe": ["ping", "-I", interface, "-i", f"{seconds:g}", str(address)],
            "logger": ["PicoScenes", f"-d debug -i {receiver} --mode logger"]}


def positive(value):
    if type(value) is not int or value <= 0:
        raise ValueError("intervals must be positive integer milliseconds")
    return value


def label(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", value):
        raise ValueError("use a short logical label starting with a lowercase letter")
    return value


def validate_schedule(events):
    if [e["id"] for e in events] != list(STAGES):
        raise ValueError("expected one event of each kind in lifecycle order")
    offsets = [e["offset_ms"] for e in events]
    if (any(type(t) is not int for t in offsets) or offsets[0] != 0
            or any(b <= a for a, b in zip(offsets, offsets[1:]))):
        raise ValueError("events must increase from zero")


def validate_capture_receipt(file_sizes):
    """Historical marker-to-manifest rule, applied only to supplied byte counts."""
    if len(file_sizes) != 1 or type(file_sizes[0]) is not int or file_sizes[0] <= 10_000:
        raise ValueError("expected exactly one new capture larger than 10000 bytes")


def plan(run_id, output_label, durations_ms, interval_ms):
    if len(durations_ms) != 3:
        raise ValueError("expected baseline, cue-to-clear and observation durations")
    offsets = [0]
    for duration in durations_ms:
        offsets.append(offsets[-1]+positive(duration))
    events = [dict(id=stage, offset_ms=t) for stage, t in zip(STAGES, offsets)]
    validate_schedule(events)
    return {"kind": "offline_plan", "run_id": label(run_id), "output_label": label(output_label),
            "duration_ms": offsets[-1], "events": events,
            "probe": {"from": "probe_station", "to": "access_point",
                      "nominal_interval_ms": positive(interval_ms)},
            "logger_arguments": ["-d debug -i <receiver> --mode logger"],
            "timeout_signal": "INT", "kill_grace_ms": 5000,
            "expected_receipt_fields": ["run_id", "actual_event_clock", "logger_exit_status",
                                        "marker_file_count", "capture_bytes", "cleanup_status"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--output-label", default="local_example")
    parser.add_argument("--durations-ms", nargs=3, type=int, default=[2000, 500, 3000])
    parser.add_argument("--interval-ms", type=int, default=200)
    args = parser.parse_args()
    try:
        result = plan(args.run_id, args.output_label, args.durations_ms, args.interval_ms)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
