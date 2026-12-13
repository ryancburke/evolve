"""Public development fixtures only. No holdout material."""

from hashlib import shake_256

from .histogram import MAX_BYTES

CORPUS = "development/v1"

# Expected nonzero bins calculated directly from the literals.
HAND = (
    ("empty", b"", {}),
    ("edges", b"\xff\x00\xff", {0: 1, 255: 2}),
    ("text", b"banana", {97: 3, 98: 1, 110: 2}),
    ("all", bytes(range(256)), dict.fromkeys(range(256), 1)),
)


def check_seed(seed: int) -> None:
    if type(seed) is not int or not 0 <= seed < 2**64:
        raise ValueError("expected an unsigned 64-bit seed")


def development(seed: int):
    check_seed(seed)
    for name, data, _ in HAND:
        yield name, data
    for size in (1, 255, 256, 257, 4096, 65536, MAX_BYTES):
        prefix = f"{CORPUS}/{seed}/{size}/".encode("ascii")
        raw = shake_256(prefix + b"uniform").digest(size)
        yield f"uniform-{size}", raw
        yield f"constant-{size}", bytes([raw[0]]) * size
        yield f"periodic-{size}", (b"\x00\xff" * ((size + 1) // 2))[:size]
        mask = shake_256(prefix + b"mask").digest(size)
        skew = bytes((x or 1) if m < 13 else 0 for x, m in zip(raw, mask))
        yield f"skew-{size}", skew


def negatives():
    """JSON-safe wrong answers for a single zero byte, with expected diagnoses."""
    correct = [1] + [0] * 255
    yield "type", {"counts": correct}
    yield "length", correct[:-1]
    yield "element", [True] + correct[1:]
    yield "range", [-1] + correct[1:]
    yield "total", [0] * 256
    yield "bins", [0, 1] + correct[2:]
