"""Fixed trusted host calibration endpoint. Only length-prefixed bytes on stdin."""

import struct
import sys
from time import perf_counter_ns

from .histogram import MAX_BYTES, counter, repeated_count

LENGTH = struct.Struct("<I")
COUNTS = struct.Struct("<256I")
TIME = struct.Struct("<Q")
REPLY = TIME.size + COUNTS.size
ZERO = bytes(COUNTS.size)


def encode(answer):
    if (type(answer) is not list or len(answer) != 256
            or any(type(n) is not int or n < 0 for n in answer)):
        raise ValueError("invalid histogram API")
    return COUNTS.pack(*answer)


def serve(mode):
    methods = {"counter": counter, "count": repeated_count}
    if mode not in ("counter", "count", "double-counter", "double-count", "transport"):
        raise ValueError("unknown control")
    method = methods.get(mode.removeprefix("double-"))
    twice = mode.startswith("double-")
    source, sink = sys.stdin.buffer, sys.stdout.buffer
    sink.write(b"R")
    sink.flush()
    for _ in range(25):
        size, = LENGTH.unpack(source.read(LENGTH.size))
        if size > MAX_BYTES:
            raise ValueError("oversized input")
        data = source.read(size)
        if len(data) != size:
            raise EOFError("short payload")
        elapsed, response = 0, ZERO
        if method is not None:
            start = perf_counter_ns()
            answer = method(data)
            if twice:
                other = method(data)
            elapsed = perf_counter_ns() - start
            response = encode(answer)
            if twice:
                if encode(other) != response:
                    raise ValueError("redundant calculation disagreed")
                del other
            del answer
        sink.write(TIME.pack(elapsed) + response)
        sink.flush()


if __name__ == "__main__":
    serve(sys.argv[1])
