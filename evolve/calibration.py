"""Trusted host-only calibration. No extension points for proposed implementations."""

import hashlib
import json
import os
import platform
import random
import signal
import subprocess
import sys
import time
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
from statistics import median
from time import perf_counter_ns as clock

from .accounting import Budget, Ledger
from .fixtures import CORPUS, development, negatives
from .histogram import PROBLEM, counter, oracle, repeated_count, verdict
from .host_worker import COUNTS, LENGTH, REPLY, TIME, ZERO

SEED = 31001
SIZES = (4096, 65536, 1048576)
PATTERNS = ("uniform", "constant", "periodic", "skew")
BLOCKS = {"selection": 5, "transport": 5, "same": 10, "slow": 5}
LIMIT = Budget(180_000_000_000, evaluations=51)
PAIR_NS = 20_000_000_000
ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "host-pipe/v1"
MAX_FILE = 512 * 1024


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def plan():
    rng = random.Random(SEED)
    for block, count in BLOCKS.items():
        orders = ["AB", "BA"] * (count // 2)
        if count % 2:
            orders.append(rng.choice(["AB", "BA"]))
        rng.shuffle(orders)
        for i, order in enumerate(orders):
            cases = [f"{pattern}-{size}" for size in SIZES for pattern in PATTERNS]
            rng.shuffle(cases)
            yield dict(id=f"{block}-{i}", block=block, order=order, cases=cases,
                       seed=rng.getrandbits(64), warm_seed=rng.getrandbits(64))


def methods(block, locked):
    if block == "selection":
        return {"A": "counter", "B": "count"}
    other = {"same": locked, "slow": "double-" + locked, "transport": "transport"}
    return {"A": locked, "B": other[block]}


def total(row, arm, channel="pipe", size=None, repeat=False):
    values = row["arms"][arm][channel]
    offset = 13 if repeat else 1
    return sum(values[offset + i] for i, name in enumerate(row["cases"])
               if size is None or name.endswith("-" + str(size)))


def winner(rows):
    a, b = [median(total(r, arm) for r in rows[:5]) for arm in "AB"]
    return "counter" if a <= b else "count"


def gates(same, slow):
    checks = {}
    if len(same) == 10:
        ratios = [total(r, "A") / total(r, "B") for r in same]
        midpoints = [(total(r, "A") + total(r, "B")) / 2 for r in same]
        checks["parity"] = 0.95 <= median(ratios) <= 1.05
        checks["stable"] = abs(median(midpoints[5:]) / median(midpoints[:5]) - 1) <= 0.10
    if len(slow) == 5:
        checks["slow"] = median(total(r, "B") / total(r, "A") for r in slow) >= 1.20
    return checks


def timer():
    info = time.get_clock_info("perf_counter")
    ticks = [clock() for _ in range(1001)]
    delta = [b - a for a, b in zip(ticks, ticks[1:])]
    if not info.monotonic or min(delta) < 0 or max(delta) == 0:
        raise RuntimeError("unusable timer")
    return dict(name=info.implementation, resolution_ns=info.resolution * 1e9,
                minimum_ns=min(x for x in delta if x), median_ns=median(delta),
                zero_ticks=delta.count(0))


def environment():
    if sys.platform != "darwin":
        raise RuntimeError("live protocol requires the specified Mac")
    def pmset(arg):
        return subprocess.check_output(["/usr/bin/pmset", "-g", arg], text=True,
                                       timeout=2).splitlines()
    return dict(ac="AC Power" in pmset("batt")[0], load=os.getloadavg()[0],
                thermal=pmset("therm")[:4])


def validation():
    start = clock()
    cases = [data for _, data in development(SEED)]
    cases.extend(bytes([i]) for i in range(256))
    for method in (counter, repeated_count):
        for data in cases + list(reversed(cases[:4])):
            if verdict(data, method(data)) != "pass":
                raise ValueError("baseline validation failed")
        if method(b"abc") != [a + b for a, b in zip(method(b"a"), method(b"bc"))]:
            raise ValueError("additivity")
    for reason, output in negatives():
        if verdict(b"\0", output) != reason:
            raise ValueError("negative fixture accepted")
    return clock() - start


def inputs(spec):
    corpus = dict(development(spec["seed"]))
    warm = next(data for key, data in development(spec["warm_seed"]) if key == "uniform-65536")
    return [warm] + [corpus[name] for name in spec["cases"]]


def exchange(proc, data, expected, transport):
    header = LENGTH.pack(len(data))
    start = clock()
    proc.stdin.write(header)
    proc.stdin.write(data)
    proc.stdin.flush()
    reply = proc.stdout.read(REPLY)
    elapsed = clock() - start
    if len(reply) != REPLY or reply[TIME.size:] != (ZERO if transport else expected):
        raise ValueError("short frame or wrong histogram")
    compute, = TIME.unpack_from(reply)
    if elapsed <= 0 or compute > elapsed or (compute == 0) != transport:
        raise ValueError("invalid elapsed time")
    return elapsed, compute


def measure(mode, cases):
    start = clock()
    proc = subprocess.Popen([sys.executable, "-E", "-S", "-B", "-m", "evolve.host_worker", mode],
                            cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        if proc.stdout.read(1) != b"R":
            raise ValueError("worker startup")
        startup = clock() - start
        times = [exchange(proc, data, expected, mode == "transport")
                 for data, expected in cases + cases[1:]]
        if proc.stdout.read(1) or proc.wait() != 0:
            raise ValueError("worker exit")
        return dict(mode=mode, startup=startup, pipe=[t[0] for t in times],
                    call=[t[1] for t in times])
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=2)
        proc.stdin.close()
        proc.stdout.close()


def pair(spec, locked):
    data = inputs(spec)
    cases = [(d, COUNTS.pack(*oracle(d))) for d in data]
    modes = methods(spec["block"], locked)
    arms = {arm: measure(modes[arm], cases) for arm in spec["order"]}
    return dict(**spec, hashes=[sha(d) for d in data], arms=arms)


@contextmanager
def deadline(seconds):
    def expire(*_):
        raise TimeoutError("calibration deadline")
    previous = signal.signal(signal.SIGALRM, expire)
    try:
        signal.setitimer(signal.ITIMER_REAL, seconds)
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def reserved(ledger, key, evaluations, action, append):
    if not ledger.reserve(key, Budget(PAIR_NS, evaluations=evaluations)):
        return False
    try:
        with deadline(19):
            result = action()
            ref = append(result)
    except BaseException as exc:
        outcome = "timeout" if isinstance(exc, TimeoutError) else (
            "cancelled" if isinstance(exc, KeyboardInterrupt) else "failed")
        ledger.settle(key, outcome)
        raise
    if ledger.settle(key, "completed", observation=ref) != "open":
        raise TimeoutError("budget overrun")
    return True


def run(directory):
    directory.mkdir(mode=0o700, parents=True)
    records, locked = [], None
    digest = hashlib.sha256()
    with (directory / "timings.jsonl").open("xb") as stream:
        def append(record):
            line = canonical(record)
            if stream.tell() + len(line) > MAX_FILE:
                raise ValueError("archive limit")
            stream.write(line)
            stream.flush()
            os.fsync(stream.fileno())
            digest.update(line)
            return sha(line)

        sources = ["evolve/" + name + ".py" for name in
                   ("histogram", "fixtures", "host_worker", "calibration", "accounting", "analysis")]
        hardware = subprocess.check_output(["/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string"],
                                           timeout=2, text=True).strip()
        power = subprocess.check_output(["/usr/bin/pmset", "-g"], timeout=2, text=True)
        append(dict(schema=SCHEMA, cpu=hardware, power_mode=[line.strip() for line in
                    power.splitlines() if "powermode" in line], problem=PROBLEM, corpus=CORPUS, seed=SEED,
                    budget=asdict(LIMIT), clock=timer(), os=platform.platform(),
                    arch=platform.machine(), python=platform.python_version(), cores=os.cpu_count(),
                    started_ns=time.time_ns(), sources={s: sha((ROOT / s).read_bytes()) for s in sources}))
        ledger = Ledger(directory / "budget.db", LIMIT)
        try:
            if not reserved(ledger, "validation", 1, lambda: {"validation_ns": validation()}, append):
                return "exhausted"
            for spec in plan():
                env = environment()
                if not env["ac"] or env["load"] > os.cpu_count():
                    append(dict(stop="environment", env=env))
                    return "unstable"
                if len(records) == 5:
                    locked = winner(records)

                def collect():
                    row = dict(pair(spec, locked), env=env, at_ns=time.time_ns())
                    records.append(row)
                    return row

                if not reserved(ledger, spec["id"], 2, collect, append):
                    return "exhausted"
                checks = gates(records[10:20], records[20:])
                if not all(checks.values()):
                    break
            final = environment()
            ledger.finish()
            status = "complete" if all(checks.values()) else "control_failed"
            if not final["ac"] or final["load"] > os.cpu_count():
                status = "unstable"
            append(dict(end=len(records), sha256=digest.hexdigest(), checks=checks,
                        status=status, final_env=final))
            return status
        finally:
            ledger.close()


if __name__ == "__main__":
    if sys.argv[1:]:
        raise SystemExit("fixed host protocol only")
    path = Path("runs") / ("host-" + str(time.time_ns()))
    print(path, flush=True)
    print(run(path))
