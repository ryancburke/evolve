"""Trusted byte-histogram contract, reference calculation and comparators."""

from collections import Counter

PROBLEM = "byte-histogram/v1"
MAX_BYTES = 1 << 20
BINS = 256


def check_input(data: bytes) -> None:
    if type(data) is not bytes:
        raise TypeError("expected exact bytes")
    if len(data) > MAX_BYTES:
        raise ValueError("input exceeds 1 MiB")


def oracle(data: bytes) -> list[int]:
    check_input(data)
    result = [0] * BINS
    for value in data:
        result[value] += 1
    return result


def counter(data: bytes) -> list[int]:
    check_input(data)
    counts = Counter(data)
    return [counts[i] for i in range(BINS)]


def repeated_count(data: bytes) -> list[int]:
    check_input(data)
    return [data.count(i) for i in range(BINS)]


def verdict(data: bytes, output: object) -> str:
    """Check trusted in-process values before any lossy encoding."""
    check_input(data)
    if type(output) is not list:
        return "type"
    if len(output) != BINS:
        return "length"
    if any(type(n) is not int for n in output):
        return "element"
    if any(n < 0 or n > len(data) for n in output):
        return "range"
    if sum(output) != len(data):
        return "total"
    return "pass" if output == oracle(data) else "bins"
