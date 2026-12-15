"""Fixed histogram wire protocol and pre-encoding checks. No oracle or loader."""

from struct import Struct

HEADER = Struct("<HcI")  # ordinal, case kind, byte length
COUNTS = Struct("<256I")
MAX_BYTES = 1 << 20
MAX_CASES = 384
MAX_TOTAL = 16 << 20
MAX_LINE = len("000:counts:\n") + 2 * COUNTS.size


class _BytesSubclass(bytes):
    pass


def _argument(kind, data):
    if kind == b"B":
        return data
    if data:
        raise ValueError("invalid probe payload")
    if kind == b"A":
        return bytearray(b"abc")
    if kind == b"S":
        return "abc"
    if kind == b"D":
        return _BytesSubclass(b"abc")
    if kind == b"L":
        return bytes(MAX_BYTES + 1)
    raise ValueError("unknown probe")


class HistogramHarness:
    """One session. Phase 5B binds only a reviewed fixture in the SDK double."""

    def __init__(self, histogram):
        self._histogram = histogram
        self._seen = {}
        self._total = 0
        self._index = 0

    def reply(self, frame: bytes) -> str:
        index, kind, size = HEADER.unpack_from(frame)
        self._total += size
        if (index != self._index or index >= MAX_CASES or size > MAX_BYTES
                or len(frame) != HEADER.size + size or self._total > MAX_TOTAL):
            raise ValueError("invalid request")
        self._index += 1
        data = _argument(kind, frame[HEADER.size:])
        return f"{index:03}:{self._observe(data)}\n"

    def _observe(self, data):
        try:
            result = self._histogram(data)
        except Exception as exc:
            return {TypeError: "TypeError", ValueError: "ValueError"}.get(type(exc), "exception")
        if type(result) is not list:
            return "type"
        if len(result) != 256:
            return "length"
        if any(type(n) is not int for n in result):
            return "element"
        if any(n < 0 or n > MAX_BYTES for n in result):
            return "range"
        if id(result) in self._seen:
            return "reused"
        self._seen[id(result)] = (result, tuple(result))
        return "counts:" + COUNTS.pack(*result).hex()

    def finish(self) -> str:
        # Hold references until EOF to detect reuse and changes to prior answers.
        for value, snapshot in self._seen.values():
            if any(type(n) is not int for n in value) or tuple(value) != snapshot:
                return "mutated\n"
        return f"end:{self._index}\n"
