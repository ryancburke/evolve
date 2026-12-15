"""Independent controller for the public, simulated histogram evaluation."""

from binascii import unhexlify
from hashlib import sha256
from random import Random
from statistics import median

from . import calibration
from .analysis import spread
from .e2b_adapter import ARM_NS, CANDIDATE, MAX_LAUNCHES, POLICY, SMOKE, E2BAdapter
from .fixtures import CORPUS, HAND, development
from .histogram import MAX_BYTES, PROBLEM, oracle, verdict
from .managed_harness import COUNTS

SEED = 51002
TARGETS = {"A": "counter", "B": CANDIDATE}
EXCEPTIONS = {b"A": "TypeError", b"D": "TypeError", b"S": "TypeError", b"L": "ValueError"}


def validation_cases():
    """Only public bytes and fixed API probe tags leave the controller."""
    for _, data, nonzero in HAND:
        if oracle(data) != [nonzero.get(i, 0) for i in range(256)]:
            raise ValueError("oracle disagrees with hand fixture")
    data = [value for _, value in development(SEED)]
    data.extend(bytes([i]) for i in range(256))
    for boundary in (8, 16, 32, 64, 128, 512, 1024, 4096, 65536):
        data.extend(b"\xff" * n for n in range(boundary - 1, boundary + 2))
    data.extend([bytes(MAX_BYTES - 1), b"\xff" * MAX_BYTES, b"a", b"bc", b"abc"])
    for n in (31, 32, 33):
        data.extend([bytes(n) + b"x" * (256 - n), bytes(n) + b"x" * (255 - n) + b"y"])
    data.extend([bytes(16) + bytes(range(1, 241)), b"ab" * 8 + b"z" * 4080])
    repeats = data[:4]
    Random(SEED).shuffle(repeats)
    return ([(b"B", value) for value in data] + [(kind, b"") for kind in EXCEPTIONS]
            + [(b"B", value) for value in repeats])


def check(case, reply):
    """The worker cannot supply the answer key or a passing verdict."""
    kind, data = case
    if kind in EXCEPTIONS:
        return "pass" if reply == EXCEPTIONS[kind] else "wrong_exception"
    if reply in ("type", "length", "element", "range", "reused"):
        return reply
    if reply in ("TypeError", "ValueError", "exception"):
        return "unexpected_exception"
    if not reply.startswith("counts:") or len(reply) != 7 + 2 * COUNTS.size:
        return "bad_counts"
    try:
        counts = COUNTS.unpack(unhexlify(reply[7:]))
    except ValueError:
        return "bad_counts"
    return verdict(data, list(counts))


def pairs():
    rng = Random(SEED + 1)
    orders = ["AB", "BA"] * 2 + [rng.choice(["AB", "BA"])]
    rng.shuffle(orders)
    for i, order in enumerate(orders, start=1):
        names = [f"{p}-{n}" for n in calibration.SIZES for p in calibration.PATTERNS]
        rng.shuffle(names)
        yield dict(id=i, order=order, seed=rng.getrandbits(64), warm_seed=rng.getrandbits(64),
                   cases=names, arms={})


def summary(rows):
    """Sum matched service times, excluding index zero (warm-up) and lifecycle."""
    def ratios(size=None):
        def total(row, arm):
            return calibration.total(row, arm, channel="service_ns", size=size)
        return [total(row, "A") / total(row, "B") for row in rows]

    values = ratios()
    by_order = {order: median(x for x, row in zip(values, rows) if row["order"] == order)
                for order in ("AB", "BA")}
    return dict(paired_ratios=values, **spread(values), median_by_order=by_order,
                by_size={str(n): spread(ratios(n)) for n in calibration.SIZES})


def _arm(adapter, key, target, cases, *, timed=False):
    record, replies = adapter.launch(key, target, cases, timed=timed)
    if record["error"] or record["cleanup"] != "ack_and_absent" or target == SMOKE:
        return record
    times = record["service_ns"]
    if (len(replies) != len(cases) or len(times) != (len(cases) if timed else 0)
            or any(type(ns) is not int or not 0 < ns <= ARM_NS for ns in times)):
        record["error"] = "missing_evidence"
        return record
    record["reply_sha256"] = sha256("\n".join(replies).encode("ascii")).hexdigest()
    for i, (case, reply) in enumerate(zip(cases, replies, strict=True)):
        reason = check(case, reply)
        if reason != "pass":
            record.update(error=reason, failed_case=i)
            return record
    # Counts alone cannot establish the pre-encoding Python contract.
    if record.get("observer") != "trusted_fixture":
        record["error"] = "api_unverified"
    else:
        record["checked"] = len(cases)
    return record


def launches(report):
    if "smoke" in report:
        yield report["smoke"]
        return
    yield from report["validation"].values()
    for row in report["pairs"]:
        yield from row["arms"].values()


def simulate(digest: str | None):
    """None is the source-free smoke test. No input accepts candidate bytes."""
    if digest is not None and digest != CANDIDATE:
        raise ValueError("unapproved digest")
    adapter = E2BAdapter()
    report = dict(schema="managed-simulation/v1", evidence="simulated", provider="E2B double",
                  requested=POLICY, model_calls=0, remote_launches=0, usd_micros=0,
                  max_simulated_launches=1 if digest is None else MAX_LAUNCHES,
                  per_launch_budget_ns=ARM_NS, clock="virtual_monotonic_ns",
                  status="stopped", execution="blocked")
    if digest is None:
        record = _arm(adapter, "smoke", SMOKE, [])
        report["smoke"] = record
        if not record["error"] and record["cleanup"] == "ack_and_absent":
            report["status"] = "simulation_complete"
        return report

    report.update(task=PROBLEM, source_sha256=digest, candidate_executed=False,
                  corpus=CORPUS, validation_seed=SEED, schedule_seed=SEED + 1,
                  fixture="counter on both arms", correctness="unverified",
                  performance="unmeasured", confirmation="not_attempted",
                  warmup="uniform-65536 at index 0", ratio="sum(A[1:]) / sum(B[1:])",
                  validation={}, pairs=[], simulated_summary=None)
    cases = validation_cases()
    for arm in "AB":
        record = _arm(adapter, "validation-" + arm.lower(), TARGETS[arm], cases)
        report["validation"][arm] = record
        if record["error"] or record["cleanup"] != "ack_and_absent":
            return report
    for row in pairs():
        report["pairs"].append(row)
        workload = [(b"B", data) for data in calibration.inputs(row)]
        for arm in row["order"]:
            key = f"pair-{row['id']}-{arm.lower()}"
            record = _arm(adapter, key, TARGETS[arm], workload, timed=True)
            row["arms"][arm] = record
            if record["error"] or record["cleanup"] != "ack_and_absent":
                return report
    report.update(status="simulation_complete", simulated_summary=summary(report["pairs"]))
    return report
