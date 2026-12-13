"""Offline replay of complete public host calibration archives. Never launch workers."""

import json
import math
import random
import sys
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from statistics import median

from . import calibration as cal


def require(condition):
    if not condition:
        raise ValueError("invalid or incomplete host timing archive")


def positive(value):
    return type(value) is int and 0 < value <= cal.PAIR_NS


def check_env(env, cores):
    require(type(env["ac"]) is bool and type(env["load"]) in (int, float)
            and math.isfinite(env["load"]) and env["load"] >= 0)
    return env["ac"] and env["load"] <= cores


def check_row(row, spec, locked):
    require(all(row[k] == value for k, value in spec.items()))
    require(row["hashes"] == [cal.sha(d) for d in cal.inputs(spec)])
    require(set(row["arms"]) == {"A", "B"})
    for key, mode in cal.methods(spec["block"], locked).items():
        arm = row["arms"][key]
        require(arm["mode"] == mode and positive(arm["startup"]))
        require(len(arm["pipe"]) == len(arm["call"]) == 25)
        require(all(positive(n) for n in arm["pipe"]))
        require(sum(arm["pipe"]) + arm["startup"] <= cal.PAIR_NS)
        for t, n in zip(arm["call"], arm["pipe"]):
            require(type(t) is int and (t == 0 if mode == "transport" else 0 < t <= n))


def replay(path):
    try:
        with path.open("rb") as stream:
            raw = stream.read(cal.MAX_FILE + 1)
        require(len(raw) <= cal.MAX_FILE)
        lines = raw.splitlines(keepends=True)
        records = [json.loads(line) for line in lines]
        require(all(cal.canonical(r) == line for r, line in zip(records, lines)))
        header, validation, *rows, footer = records
        require(footer["sha256"] == sha256(b"".join(lines[:-1])).hexdigest())
        require(header["schema"] == cal.SCHEMA and header["problem"] == cal.PROBLEM
                and header["corpus"] == cal.CORPUS and header["seed"] == cal.SEED
                and header["budget"] == asdict(cal.LIMIT) and positive(header["cores"]))
        require(positive(validation["validation_ns"]) and positive(header["clock"]["minimum_ns"]))
        require(len(rows) == footer["end"] and len(rows) in (20, 25))
        locked = cal.winner(rows)
        for spec, row in zip(cal.plan(), rows):
            check_row(row, spec, locked)
            require(check_env(row["env"], header["cores"]))
        checks = cal.gates(rows[10:20], rows[20:])
        require((len(rows) == 25) == (checks["stable"] and checks["parity"]))
        status = "complete" if all(checks.values()) else "control_failed"
        if not check_env(footer["final_env"], header["cores"]):
            status = "unstable"
        require(footer["checks"] == checks and footer["status"] == status)
        return header, validation, rows, footer
    except (KeyError, TypeError, IndexError, ArithmeticError) as exc:
        raise ValueError("malformed timing archive") from exc


def percentile(ordered, fraction):
    index = (len(ordered) - 1) * fraction
    lo = int(index)
    return ordered[lo] + (ordered[math.ceil(index)] - ordered[lo]) * (index - lo)


def bootstrap(values, orders):
    """Sample pair indices within each order, retaining the observed stratum sizes."""
    require(len(values) == len(orders) and set(orders) == {"AB", "BA"})
    rng = random.Random(cal.SEED + 1)
    groups = [[i for i, order in enumerate(orders) if order == key] for key in ("AB", "BA")]
    stats = sorted(median(values[rng.choice(g)] for g in groups for _ in g)
                   for _ in range(10_000))
    return [percentile(stats, p) for p in (0.025, 0.975)]


def spread(values):
    ordered = sorted(values)
    center = median(values)
    return dict(median=center, q1=percentile(ordered, 0.25), q3=percentile(ordered, 0.75),
                relative_mad=median(abs(x - center) for x in values) / center)


def paired(rows, size, channel, reverse=False):
    a, b = ("B", "A") if reverse else ("A", "B")
    values = [cal.total(r, a, channel, size) / cal.total(r, b, channel, size) for r in rows]
    orders = [r["order"] for r in rows]
    by_order = {k: median(v for v, order in zip(values, orders) if order == k)
                for k in ("AB", "BA")}
    return dict(**spread(values), ci95=bootstrap(values, orders), order=by_order, trace=values)


def diagnostics(rows, size, channel):
    same = rows[10:20]
    totals, repeat, within, matched = [], [], [], []
    for row in same:
        for arm in "AB":
            first = cal.total(row, arm, channel, size)
            totals.append(first)
            repeat.append(cal.total(row, arm, channel, size, True) / first)
            samples = row["arms"][arm][channel]
            indexes = [i for i, key in enumerate(row["cases"], 1)
                       if not size or key.endswith("-" + str(size))]
            group = [samples[i] for i in indexes]
            within.append(max(group) / min(group))
            matched.extend(abs(samples[i + 12] / samples[i] - 1) for i in indexes)
    return dict(batch_ns=spread(totals), repeat_over_first=spread(repeat),
                within_batch_max_min=median(within), median_matched_change=median(matched),
                late_over_early=median(totals[10:]) / median(totals[:10]))


def report(path):
    header, validation, rows, footer = replay(path)
    passed = footer["status"] == "complete"
    same, slow = rows[10:20], rows[20:]
    midpoint = [(cal.total(r, "A") + cal.total(r, "B")) / 2 for r in same]
    result = dict(schema="host-analysis/v1", boundary=cal.SCHEMA, status=footer["status"],
                  evidence_sha256=footer["sha256"], checks=footer["checks"],
                  drift=median(midpoint[5:]) / median(midpoint[:5]) - 1,
                  locked=cal.winner(rows), clock=header["clock"], **validation,
                  load_range=[min(r["env"]["load"] for r in rows),
                              max(r["env"]["load"] for r in rows)],
                  startup_ns=spread([arm["startup"] for r in rows for arm in r["arms"].values()]),
                  warm_pipe_ns=spread([r["arms"][k]["pipe"][0] for r in same for k in "AB"]),
                  sizes={})
    for size in (None, *cal.SIZES):
        block = dict(counter_over_count=paired(rows[:5], size, "pipe"),
                     transport_share=paired(rows[5:10], size, "pipe", reverse=True),
                     selection_ns={name: spread([cal.total(r, k, "pipe", size) for r in rows[:5]])
                                   for k, name in cal.methods("selection", None).items()})
        for channel in ("pipe", "call"):
            noise = paired(same, size, channel)
            low, high = noise["ci95"]
            sensitive = (passed and low <= 1 <= high < 1.10 and low * 1.10 > 1
                         and all(0.95 <= m <= 1.05 for m in noise["order"].values()))
            block[channel] = dict(same=noise, screen_110=sensitive,
                                  slow_A_over_B=paired(slow, size, channel) if slow else None,
                                  slow_B_over_A=paired(slow, size, channel, True) if slow else None,
                                  **diagnostics(rows, size, channel))
        result["sizes"][str(size or "aggregate")] = block
    return result


if __name__ == "__main__":
    print(json.dumps(report(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
