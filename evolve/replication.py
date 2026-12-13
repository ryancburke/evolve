"""One fixed host replication session. No new worker, payload type or callable input."""

import hashlib
import json
import os
import platform
import random
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path
from statistics import median

from . import calibration as cal
from .accounting import Budget, Ledger, recover
from .analysis import check_env, require

SCHEMA = "host-replication/v1"
SESSIONS = tuple(f"s{i}" for i in range(1, 6))
RUNS = cal.ROOT / "runs" / "phase-3b"
PUBLIC = cal.ROOT / "docs" / "evidence" / "phase-3b"
MAX_BYTES = 2 * 1024**2
SEGMENTS = ("full", "extra", "control")


def seed(label):
    return int.from_bytes(hashlib.sha256(("evolve-3b-v1/" + label).encode()).digest()[:8])


def blocks(session, qualified):
    if session == "dev":
        return {"dev": 12}
    require(session in SESSIONS)
    trials = ["null", "positive"] if qualified else ["null"]
    random.Random(seed(session + "/blocks")).shuffle(trials)
    return {"same": 10, "slow": 5, **dict.fromkeys(trials, 30)}


def schedule(session, qualified):
    for block, count in blocks(session, qualified).items():
        def stream(key):
            return random.Random(seed(f"{session}/{block}/{key}"))
        order_rng, rng, inputs = stream("order"), stream("shuffle"), stream("data")
        orders = ["AB", "BA"] * (count // 2)
        if count % 2:
            orders.append(order_rng.choice(["AB", "BA"]))
        order_rng.shuffle(orders)
        patterns = list(cal.PATTERNS)
        rng.shuffle(patterns)
        for i, order in enumerate(orders):
            segments = list(SEGMENTS)
            rng.shuffle(segments)
            cases = [f"{p}-{n}" for p in patterns for n in cal.SIZES]
            rng.shuffle(cases)
            sets = {"full": cases}
            for offset, key in ((0, "extra"), (2, "control")):
                sets[key] = [f"{patterns[(i + offset) % 4]}-{n}" for n in cal.SIZES]
                rng.shuffle(sets[key])
            yield dict(id=f"{block}-{i}", block=block, order=order, segments=segments,
                       cases=sets, seed=inputs.getrandbits(64),
                       warm={k: inputs.getrandbits(64) for k in SEGMENTS})


def mode(block, arm, segment):
    double = (block == "slow" and arm == "B") or (
        block in ("dev", "positive") and arm == "A" and segment == "control")
    return "double-counter" if double else "counter"


def batch(spec):
    corpus = dict(cal.development(spec["seed"]))
    warm = {k: next(data for key, data in cal.development(s) if key == "uniform-65536")
            for k, s in spec["warm"].items()}
    digest = cal.sha(cal.canonical({k: cal.sha(v) for k, v in (corpus | warm).items()}))
    return corpus, warm, digest


def measure(spec):
    corpus, warm, digest = batch(spec)
    def checked(data):
        return data, cal.COUNTS.pack(*cal.oracle(data))
    frames = {k: checked(corpus[k]) for k in spec["cases"]["full"]}
    padding = checked(b"")
    inputs = {}
    for key, names in spec["cases"].items():
        inputs[key] = ([checked(warm[key])] + [frames[name] for name in names]
                       + [padding] * (12 - len(names)))
    arms = {}
    for arm in spec["order"]:
        arms[arm] = {k: cal.measure(mode(spec["block"], arm, k), inputs[k])
                     for k in spec["segments"]}
    return dict(plan=spec, input_sha256=digest, arms=arms)


def total(row, arm, size=None, channel="pipe"):
    elapsed = 0
    for key, names in row["plan"]["cases"].items():
        values = row["arms"][arm][key][channel]
        scored = names * 2 if key == "full" else names
        elapsed += sum(values[i] for i, name in enumerate(scored, 1)
                       if not size or name.endswith("-" + str(size)))
    return elapsed


def ratios(rows, size=None, channel="pipe"):
    return [total(r, "A", size, channel) / total(r, "B", size, channel) for r in rows]


def drift(rows):
    mid = [total(r, "A") + total(r, "B") for r in rows]
    half = len(mid) // 2
    return median(mid[half:]) / median(mid[:half]) - 1


def by_order(rows, values):
    return {k: median(v for r, v in zip(rows, values, strict=True) if r["plan"]["order"] == k)
            for k in ("AB", "BA")}


def qualify(rows):
    require(len(rows) == 12 and all(row["plan"]["block"] == "dev" for row in rows))
    values = ratios(rows)
    return (1.075 <= median(values) <= 1.125 and abs(drift(rows)) <= 0.1
            and all(1.05 <= x <= 1.15 for x in by_order(rows, values).values()))


def calibrated(rows):
    same, slow = rows[:10], rows[10:15]
    if len(same) == 10 and (not 0.95 <= median(ratios(same)) <= 1.05 or abs(drift(same)) > 0.1):
        return False
    return len(slow) < 5 or median(1 / x for x in ratios(slow)) >= 1.20


def sources():
    files = ("accounting", "histogram", "fixtures", "calibration", "host_worker", "analysis",
             "replication")
    return {f: cal.sha((cal.ROOT / "evolve" / (f + ".py")).read_bytes()) for f in files}


def budget(session, qualified):
    return Budget((120 if session == "dev" else 180) * 10**9,
                  evaluations=1 + 6 * sum(blocks(session, qualified).values()))


def collect(session, qualified, directory, append):
    limit = budget(session, qualified)
    ledger = Ledger(directory / "budget.db", limit)
    rows = []
    try:
        if not cal.reserved(ledger, "validation", 1, lambda: {"validation_ns": cal.validation()}, append):
            return "exhausted"
        for spec in schedule(session, qualified):
            env = cal.environment()
            if not check_env(env, os.cpu_count()):
                append(dict(stop="environment", env=env))
                return "unstable"

            def sample():
                record = dict(measure(spec), env=env, at_ns=time.time_ns())
                rows.append(record)
                return record

            if not cal.reserved(ledger, spec["id"], 6, sample, append):
                return "exhausted"
            if session != "dev" and len(rows) in (10, 15) and not calibrated(rows):
                return "calibration_failed"
        final = cal.environment()
        append(dict(final_env=final))
        if not check_env(final, os.cpu_count()):
            return "unstable"
        ledger.finish()
        return "complete"
    finally:
        ledger.close()


def run(session):
    require(session in ("dev", *SESSIONS))
    original = sources()
    with (cal.ROOT / "docs/evidence/phase-3a.jsonl").open() as stream:
        reviewed = json.loads(stream.readline())["sources"]
    require(all(original[Path(p).stem] == value for p, value in reviewed.items()))
    decision = None
    if session != "dev":
        decision = json.loads((PUBLIC / "freeze.json").read_text())
        require(decision["sources"] == original and type(decision["qualified"]) is bool)
        require(cal.sha((RUNS / "dev/raw.jsonl").read_bytes()) == decision["dev_sha256"])
    qualified = bool(decision and decision["qualified"])
    limit = budget(session, qualified)
    directory = RUNS / session
    directory.mkdir(parents=True, mode=0o700)
    path = directory / "raw.jsonl"
    digest = hashlib.sha256()
    with path.open("xb") as stream:
        def append(record):
            line = cal.canonical(record)
            require(stream.tell() + len(line) <= MAX_BYTES)
            stream.write(line)
            stream.flush()
            os.fsync(stream.fileno())
            digest.update(line)
            return cal.sha(line)

        cpu = subprocess.check_output(["/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string"],
                                      text=True, timeout=2).strip()
        power = subprocess.check_output(["/usr/bin/pmset", "-g"], text=True, timeout=2)
        append(dict(schema=SCHEMA, session=session, seed=seed(session), freeze=decision,
                    cpu=cpu, cores=os.cpu_count(), os=platform.platform(), clock=cal.timer(),
                    power=[s.strip() for s in power.splitlines() if "powermode" in s],
                    python=platform.python_version(), start_ns=time.time_ns(),
                    budget=asdict(limit), sources=original))
        try:
            status = collect(session, qualified, directory, append)
        except BaseException as exc:
            append(dict(interrupted=type(exc).__name__, at_ns=time.time_ns()))
            raise
        report = recover(directory / "budget.db")
        if status == "complete":
            require(report["status"] == "completed")
        footer = dict(status=status, end_ns=time.time_ns(), spent=report["spent"],
                      held=report["held"], sha256=digest.hexdigest())
        append(footer)
        print(session, footer)


if __name__ == "__main__":
    run(sys.argv[1])
