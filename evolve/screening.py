"""Independent byte checks for the Phase 4E envelope. No Python parser."""

MESSAGE_LIMIT = 2048
SOURCE_LIMIT = 1536


class MalformedProposal(ValueError):
    """The response failed a public textual check."""


def extract_source(response: bytes) -> bytes:
    """Return the exact inert slice, including its final LF. Never infer behaviour."""
    if type(response) is not bytes or not 0 < len(response) <= MESSAGE_LIMIT:
        raise MalformedProposal("invalid response size or type")
    if any(b != 10 and not 32 <= b <= 126 for b in response):
        raise MalformedProposal("expected printable ASCII and LF")

    lines = response.split(b"\n")
    if len(lines) < 6 or lines[0] != b"SOURCE" or lines[-3] != b"END SOURCE":
        raise MalformedProposal("invalid source framing")
    for line, label in zip(lines[-2:], (b"RATIONALE ", b"ASSUMPTIONS ")):
        if not line.startswith(label) or not line[len(label):].strip():
            raise MalformedProposal("missing rationale or assumptions")

    if lines[1] != b"def histogram(data: bytes) -> list[int]:":
        raise MalformedProposal("unexpected signature")
    body = [line for line in lines[2:-3] if line.strip()]
    if not body or any(not line.startswith(b" ") for line in body):
        raise MalformedProposal("expected one indented body")

    source = response[len(b"SOURCE\n"):response.rindex(b"\nEND SOURCE\n") + 1]
    if len(source) > SOURCE_LIMIT:
        raise MalformedProposal("oversize source")
    return source
