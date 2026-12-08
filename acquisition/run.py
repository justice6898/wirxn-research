"""Supervise two local synthetic workers and write a timing and cleanup receipt."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import time

from .plan import plan, positive, validate_capture_receipt

WORKER = Path(__file__).with_name("mock_worker.py").resolve()


def spawn(role, directory, interval_ms):
    # A fixed local Python script is the only executable payload.
    return subprocess.Popen([sys.executable, "-I", "-B", str(WORKER), role, str(interval_ms)],
                            cwd=directory, stdin=subprocess.DEVNULL, start_new_session=True)


def stop_child(child):
    if child.poll() is not None:
        return "exited_early"
    for sig, wait in ((signal.SIGINT, .5), (signal.SIGTERM, .5), (signal.SIGKILL, 1)):
        child.send_signal(sig)
        try:
            child.wait(timeout=wait)
            return sig.name
        except subprocess.TimeoutExpired:
            continue
    return "unreaped"


def inspect_outputs(captures, original_names):
    outputs = []
    directory_fd = os.open(captures, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        for name in sorted(set(os.listdir(directory_fd)) - original_names):
            info = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
            if not stat.S_ISREG(info.st_mode) or Path(name).suffix != ".synthetic":
                raise ValueError("unexpected capture entry")
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            with os.fdopen(os.open(name, flags, dir_fd=directory_fd), "rb") as f:
                st = os.fstat(f.fileno())
                if not stat.S_ISREG(st.st_mode) or not os.path.samestat(st, info):
                    raise ValueError("capture entry changed during discovery")
                outputs.append(dict(name=name, bytes=st.st_size,
                                    sha256=hashlib.file_digest(f, "sha256").hexdigest()))
    finally:
        os.close(directory_fd)
    return outputs


def supervise(output_dir, run_id, durations_ms, interval_ms, ready_ms=3000):
    schedule = plan(run_id, "offline", durations_ms, interval_ms)
    if schedule["duration_ms"] > 60_000 or interval_ms > 60_000 or positive(ready_ms) > 30_000:
        raise ValueError("run and cadence limit 60 s; readiness limit 30 s")
    directory = Path(output_dir).absolute()
    directory.mkdir(mode=0o700)
    captures = directory/"captures"
    captures.mkdir()
    (directory/"start.marker").touch(exist_ok=False)
    original_names = {p.name for p in captures.iterdir()}
    receipt = dict(kind="synthetic", run_id=run_id, status="FAIL", interval_ms=interval_ms,
                   planned_events=schedule["events"], events=[], children={}, outputs=[], errors=[])
    children = {}
    cancelled = []
    started = time.monotonic_ns()

    def cancel(signum, frame):
        cancelled.append(signal.Signals(signum).name)

    def check():
        if cancelled:
            raise RuntimeError("interrupted by "+cancelled[0])
        for name, proc in children.items():
            if proc.poll() is not None:
                raise RuntimeError(f"{name} exited early with {proc.returncode}")

    previous = {sig: signal.signal(sig, cancel) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        try:
            for role in ("probe", "logger"):
                check()
                children[role] = spawn(role, directory, interval_ms)
            limit = time.monotonic_ns() + ready_ms*1_000_000
            while True:
                check()
                if time.monotonic_ns() >= limit:
                    raise TimeoutError("worker readiness deadline")
                if all((directory/(role+".ready")).is_file() for role in children):
                    break
                time.sleep(.005)
            with (directory/"events.tsv").open("x", newline="") as f:
                writer = csv.writer(f, delimiter="\t", lineterminator="\n")
                writer.writerow(("epoch_ns", "event"))
                origin = time.monotonic_ns()
                receipt["ready_elapsed_ns"] = origin-started
                for event in schedule["events"]:
                    offset = event["offset_ms"]*1_000_000
                    deadline = origin + offset
                    while True:
                        check()
                        now = time.monotonic_ns()
                        if now >= deadline:
                            break
                        time.sleep(min(.01, (deadline-now)/1e9))
                    if now-deadline > 1_000_000_000:
                        raise TimeoutError("event deadline exceeded by more than one second")
                    wall = time.time_ns()
                    writer.writerow((wall, event["id"]))
                    f.flush()
                    receipt["events"].append(dict(event=event["id"], epoch_ns=wall,
                                                  offset_ns=offset, actual_offset_ns=now-origin,
                                                  lateness_ns=now-deadline))
            check()
        except (Exception, KeyboardInterrupt) as exc:
            receipt["errors"].append(f"{type(exc).__name__}: {exc}")
        finally:
            for role, proc in reversed(children.items()):
                step = stop_child(proc)
                ack = (directory/(role+".stopped")).is_file()
                receipt["children"][role] = dict(pid=proc.pid, stop=step, exit_code=proc.returncode,
                                                 acknowledged=ack)
                if step != "SIGINT" or proc.returncode != 0 or not ack:
                    receipt["errors"].append(role+" did not acknowledge a normal stop")
        receipt["cleanup_complete"] = all(p.poll() is not None for p in children.values())
        try:
            receipt["outputs"] = inspect_outputs(captures, original_names)
            validate_capture_receipt([o["bytes"] for o in receipt["outputs"]])
            receipt["capture_valid"] = True
        except (OSError, ValueError) as exc:
            receipt["capture_valid"] = False
            receipt["errors"].append(str(exc))
        if cancelled:
            receipt["errors"].append("received "+cancelled[0])
        if (not receipt["errors"] and receipt["cleanup_complete"] and receipt["capture_valid"]
                and len(children) == 2 and len(receipt["events"]) == len(schedule["events"])):
            receipt["status"] = "PASS"
        receipt["duration_ns"] = time.monotonic_ns()-started
        with (directory/"manifest.json").open("x") as f:
            json.dump(receipt, f, indent=2)
            f.write("\n")
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--durations-ms", nargs=3, type=int, default=[250, 100, 250])
    parser.add_argument("--interval-ms", type=int, default=200)
    args = parser.parse_args()
    try:
        r = supervise(args.output_dir, args.run_id, args.durations_ms, args.interval_ms)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(dict(status=r["status"], kind=r["kind"], duration_ms=r["duration_ns"]/1e6,
                          events=len(r["events"]), output_bytes=[o["bytes"] for o in r["outputs"]],
                          exit_codes={key:c["exit_code"] for key,c in r["children"].items()},
                          cleanup_complete=r["cleanup_complete"], errors=r["errors"])))
    return int(r["status"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
