"""Single-writer, create-once JSON Lines archives for trusted fixtures only."""

import json
from hashlib import sha256
from pathlib import Path

from .fixtures import CORPUS, check_seed, development, negatives
from .histogram import PROBLEM, counter, repeated_count, verdict


def manifest(seed: int) -> dict:
    check_seed(seed)
    return {"schema": "fixture-run/v1", "problem": PROBLEM, "corpus": CORPUS,
            "seed": seed, "analysis": "exact/v1", "baselines": ["counter", "count"]}


def _plan(seed):
    for name, data in development(seed):
        for method in ("counter", "count"):
            yield name, data, method, "pass", None
    for reason, output in negatives():
        yield "invalid-" + reason, b"\0", "negative", reason, output


def _line(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("ascii")


def _event(name, data, method, output):
    return {"case": name, "input": sha256(data).hexdigest(), "method": method,
            "output": output, "result": verdict(data, output)}


def record(path: Path, seed: int) -> None:
    header = _line(manifest(seed))
    count = 0
    digest = sha256()
    with path.open("xb") as stream:
        stream.write(header)
        digest.update(header)
        for name, data, method, _, output in _plan(seed):
            count += 1
            if method == "counter":
                output = counter(data)
            elif method == "count":
                output = repeated_count(data)
            line = _line(_event(name, data, method, output))
            stream.write(line)
            digest.update(line)
        stream.write(_line({"end": count, "sha256": digest.hexdigest()}))


def replay(path: Path) -> dict:
    """Recompute diagnoses from stored data without invoking either baseline."""
    with path.open("rb") as stream:
        header = stream.readline()
        info = json.loads(header)
        if not isinstance(info, dict) or header != _line(manifest(info.get("seed"))):
            raise ValueError("unknown or noncanonical manifest")
        digest = sha256(header)
        failures = []
        count = 0
        for name, data, method, expected, fixture in _plan(info["seed"]):
            line = stream.readline()
            event = json.loads(line)
            if not isinstance(event, dict) or "output" not in event:
                raise ValueError("missing observation")
            output = event["output"] if method != "negative" else fixture
            checked = _event(name, data, method, output)
            if line != _line(checked):
                raise ValueError(f"inconsistent observation: {name}/{method}")
            if checked["result"] != expected:
                failures.append([name, method, checked["result"]])
            digest.update(line)
            count += 1
        if stream.readline() != _line({"end": count, "sha256": digest.hexdigest()}):
            raise ValueError("missing or inconsistent completion record")
        if stream.read(1):
            raise ValueError("trailing data")
        return {"observations": count, "failures": failures}
