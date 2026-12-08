"""Local synthetic acquisition workers. Both roles use only this run's directory."""
import argparse
from pathlib import Path
import signal
import time


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("role", choices=("logger", "probe"))
    p.add_argument("interval_ms", type=int)
    p.add_argument("--simulate", choices=("no-ready", "exit", "partial", "tiny", "multiple", "missing", "ignore"))
    args = p.parse_args()
    stopping = False

    def stop(signum, frame):
        nonlocal stopping
        stopping = True

    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, signal.SIG_IGN if args.simulate == "ignore" else stop)
    if args.simulate == "exit":
        return 7
    if args.simulate != "no-ready":
        Path(args.role+".ready").touch(exist_ok=False)
    ticks = 0
    next_tick = time.monotonic()
    while not stopping:
        if args.simulate == "partial" and Path("events.tsv").is_file():
            if "baseline_start" in Path("events.tsv").read_text():
                with Path("captures/partial.synthetic").open("xb") as f:
                    f.write(b"SYNTHETIC INCOMPLETE")
                return 9
        now = time.monotonic()
        if now >= next_tick:
            ticks += 1
            next_tick = now + args.interval_ms / 1000
        time.sleep(min(.01, max(0, next_tick-now)))
    if args.role == "logger" and args.simulate != "missing":
        data = b"SYNTHETIC LOGGER OUTPUT - NO CSI\n" * (1 if args.simulate == "tiny" else 400)
        names = ["mock.synthetic", "extra.synthetic"] if args.simulate == "multiple" else ["mock.synthetic"]
        for name in names:
            with (Path("captures")/name).open("xb") as f:
                f.write(data)
    with Path(args.role+".stopped").open("x") as f:
        f.write(str(ticks))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
