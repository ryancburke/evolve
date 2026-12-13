"""Opt-in local Colima drill. Never run this module in CI or via discovery."""

import json
import subprocess
import sys
import time
from pathlib import Path

from evolve.accounting import recover
from evolve.isolation import verify


def drill():
    # The child has a fixed target and takes no source, image or command arguments.
    before = set(Path("runs").glob("*/events.jsonl"))
    with subprocess.Popen([sys.executable, "-E", "-S", "-B", "-m", "evolve.isolation"]) as child:
        try:
            end = time.monotonic() + 30
            while time.monotonic() < end and child.poll() is None:
                new = set(Path("runs").glob("*/events.jsonl")) - before
                if len(new) == 1:
                    log, = new
                    lines = log.read_text().splitlines()
                    if (len(lines) >= 2 and '"probe": "deadline"' in lines[-2]
                            and '"inspected":' in lines[-1]):
                        time.sleep(0.15)
                        child.kill()
                        break
                time.sleep(0.01)
            else:
                raise RuntimeError("missed interruption window")
        finally:
            if child.poll() is None:
                child.kill()
    if child.returncode != -9:
        raise RuntimeError("unexpected child termination")
    next_run = Path("runs") / str(time.time_ns())
    verify(next_run)
    report = recover(log.parent / "budget.db")
    if report["incomplete"] != "deadline" or report["held"]["launches"] != 1:
        raise RuntimeError("missing held reservation")
    events = [json.loads(line) for line in (next_run / "events.jsonl").read_text().splitlines()]
    first = next(event for event in events if "empty" in event)
    if not first["empty"] or not first["removed"]:
        raise RuntimeError("missing stale container removal")
    print("Interrupted deadline held. Stale fixture removed. Fresh suite completed.")


if __name__ == "__main__":
    drill()
