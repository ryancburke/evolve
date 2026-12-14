"""Offline summaries. Each confirmation contributes at most one vote per session."""

import gzip
import json
import math
from dataclasses import asdict
from datetime import datetime, timezone
from statistics import correlation, median, stdev

from . import calibration as cal
from . import replication as rep
from .analysis import bootstrap, check_env, positive, require, spread


def wilson(successes, n):
    require(type(n) is int and type(successes) is int and 0 <= successes <= n)
    if n == 0:
        return None
    z = 1.959963984540054
    p = successes / n
    center = (successes + z*z/2) / (n + z*z)
    half = z * math.sqrt(n*p*(1-p) + z*z/4) / (n + z*z)
    return [0.0 if successes == 0 else center-half, 1.0 if successes == n else center+half]


def rate(votes):
    require(all(v is None or type(v) is bool for v in votes))
    hits = votes.count(True)
    n = len(votes) - votes.count(None)
    return dict(confirmed=hits, conclusive=n, inconclusive=len(votes)-n,
                rate=hits/n if n else None, ci95=wilson(hits, n),
                yield_planned=hits/len(votes) if votes else None)


def confirm(point, lower, eligible):
    return point >= 1.10 and lower > 1.00 if eligible else None


def lag(values):
    if min(len(set(values[:-1])), len(set(values[1:]))) == 1:
        return 0.0
    return correlation(values[:-1], values[1:])


def validate_pair(row, spec, cores, deep):
    require(row["plan"] == spec and set(row["arms"]) == {"A", "B"})
    require(check_env(row["env"], cores))
    require(len(bytes.fromhex(row["input_sha256"])) == 32)
    if deep:
        require(rep.batch(spec)[2] == row["input_sha256"])
    elapsed = 0
    for side, segments in row["arms"].items():
        require(set(segments) == set(rep.SEGMENTS))
        for key, sample in segments.items():
            require(sample["mode"] == rep.mode(spec["block"], side, key))
            require(positive(sample["startup"]) and len(sample["pipe"]) == len(sample["call"]) == 25)
            for pipe, call in zip(sample["pipe"], sample["call"]):
                require(positive(pipe) and positive(call) and call <= pipe)
            elapsed += sample["startup"] + sum(sample["pipe"])
    require(elapsed <= cal.PAIR_NS)


def read(path, session, decision, deep=False):
    """Accept an exact ordered plan or a documented calibration stop. Never drop a row."""
    try:
        return _read(path, session, decision, deep)
    except (KeyError, TypeError, IndexError, AttributeError, ArithmeticError,
            EOFError, gzip.BadGzipFile) as exc:
        raise ValueError("malformed replication archive") from exc


def _read(path, session, decision, deep):
    with gzip.open(path, "rb") as stream:
        raw = stream.read(rep.MAX_BYTES+1)
    require(len(raw) <= rep.MAX_BYTES)
    lines = raw.splitlines(keepends=True)
    records = [json.loads(line) for line in lines]
    require(all(cal.canonical(r) == line for r, line in zip(records, lines)))
    header, validation, *rows, footer = records
    require(footer["sha256"] == cal.sha(b"".join(lines[:-1])))
    require(header["schema"] == rep.SCHEMA and header["session"] == session
            and header["seed"] == rep.seed(session) and header["sources"] == decision["sources"])
    require(positive(header["cores"]) and header["python"].startswith("3.12.")
            and header["cpu"] and header["os"] and isinstance(header["power"], list))
    require(all(type(t) is int and t > 0 for t in (header["start_ns"], footer["end_ns"])))
    dev = session == "dev"
    require(header["freeze"] == (None if dev else decision))
    require(positive(validation["validation_ns"]) and positive(header["clock"]["minimum_ns"]))
    qualified = decision["qualified"]
    require(type(qualified) is bool)
    plan = list(rep.schedule(session, qualified))
    require(header["budget"] == asdict(rep.budget(session, qualified)))
    if footer["status"] == "complete":
        final = rows.pop()
        require(check_env(final["final_env"], header["cores"]) and len(rows) == len(plan))
    else:
        require(footer["status"] == "calibration_failed" and not dev and len(rows) in (10, 15))
    wall = footer["spent"]["wall_ns"]
    require(type(wall) is int and 0 < wall <= header["budget"]["wall_ns"])
    require(footer["spent"] == asdict(rep.Budget(wall, evaluations=1 + 6*len(rows)))
            and footer["held"] == dict.fromkeys(header["budget"], 0))
    previous = header["start_ns"]
    for row, spec in zip(rows, plan):
        validate_pair(row, spec, header["cores"], deep)
        require(type(row["at_ns"]) is int and previous < row["at_ns"] <= footer["end_ns"])
        previous = row["at_ns"]
    if dev:
        require(cal.sha(raw) == decision["dev_sha256"] and rep.qualify(rows) == qualified)
    else:
        require(rep.calibrated(rows) == (footer["status"] == "complete"))
        if len(rows) > 10:
            require(rep.calibrated(rows[:10]))
    return header, rows, footer


def summarize(rows, size, eligible):
    values = rep.ratios(rows, size)
    ci = bootstrap(values, [r["plan"]["order"] for r in rows])
    order = rep.by_order(rows, values)
    return dict(**spread(values), ratios=values, ci95=ci, order=order,
                order_gap=order["AB"]-order["BA"],
                confirmed=confirm(median(values), ci[0], eligible),
                call_median=median(rep.ratios(rows, size, "call")))


def trial(rows):
    require(len(rows) == 30)
    drift = rep.drift(rows)
    serial = lag(rep.ratios(rows))
    eligible = abs(drift) <= 0.1 and abs(serial) <= 0.6
    sizes = {str(size or "all"): summarize(rows, size, eligible) for size in (None, *cal.SIZES)}
    share = median(rep.total(r, arm, 1048576) / rep.total(r, arm)
                   for r in rows for arm in "AB")
    return dict(drift=drift, lag1=serial, eligible=eligible, sizes=sizes,
                median_largest_size_share=share)


def details(header, rows, footer):
    loads = [r["env"]["load"] for r in rows]
    return dict(seed=header["seed"], start=datetime.fromtimestamp(
        header["start_ns"]/1e9, timezone.utc).isoformat(), duration_ns=footer["spent"]["wall_ns"],
        evaluations=footer["spent"]["evaluations"], load=[min(loads), max(loads)],
        status=footer["status"], digest=footer["sha256"])


def pooled(trials, size):
    groups = [t["sizes"][size] if t else None for t in trials]
    votes = [g["confirmed"] if g else None for g in groups]
    points = [g["median"] for g in groups if g]
    ratios = [ratio for g in groups if g for ratio in g["ratios"]]
    return dict(**rate(votes), session_medians=points,
                descriptive_pairs=spread(ratios) if ratios else None,
                median=median(points) if points else None,
                range=[min(points), max(points)] if points else None,
                sd=stdev(points) if len(points) > 1 else None)


def report(folder=rep.PUBLIC, deep=False):
    decision = json.loads((folder / "freeze.json").read_text())
    require(decision["sources"] == rep.sources())
    sessions = {}
    seen = set()
    end_ns = 0
    for name in ("dev", *rep.SESSIONS):
        header, rows, footer = read(folder / f"{name}.jsonl.gz", name, decision, deep)
        require(header["seed"] not in seen and header["start_ns"] > end_ns)
        seen.add(header["seed"])
        end_ns = footer["end_ns"]
        info = details(header, rows, footer)
        if name == "dev":
            info.update(median=median(rep.ratios(rows)), drift=rep.drift(rows),
                        order=rep.by_order(rows, rep.ratios(rows)), qualified=decision["qualified"])
            for key in ("median", "drift", "order"):
                require(decision[key] == info[key])
            dev = info
            continue
        sessions[name] = info
        info["calibration"] = dict(parity=median(rep.ratios(rows[:10])),
                                   drift=rep.drift(rows[:10]),
                                   slow=median(1/x for x in rep.ratios(rows[10:15]))
                                   if len(rows) >= 15 else None)
        if footer["status"] == "complete":
            for key in ("null", "positive"):
                group = [r for r in rows if r["plan"]["block"] == key]
                if group:
                    info[key] = trial(group)
    summary = {k: {str(size or "all"): pooled([s.get(k) for s in sessions.values()],
                                             str(size or "all")) for size in (None, *cal.SIZES)}
               for k in ("null", "positive") if k == "null" or decision["qualified"]}
    usage = [dev, *sessions.values()]
    return dict(schema="replication-report/v1", development=dev, sessions=sessions,
                summary=summary, duration_ns=sum(s["duration_ns"] for s in usage),
                evaluations=sum(s["evaluations"] for s in usage))


if __name__ == "__main__":
    print(json.dumps(report(deep=True), sort_keys=True, indent=2, allow_nan=False))
