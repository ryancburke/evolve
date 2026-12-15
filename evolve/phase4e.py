"""Read the one retained transcript as bounded data from the trusted checkout."""

import json
import stat
from hashlib import sha256
from pathlib import Path

from .histogram import PROBLEM
from .screening import MESSAGE_LIMIT, SOURCE_LIMIT

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "artifacts" / "phase-4e"
PROTOCOL = ROOT / "docs" / "PROPOSAL_PROTOCOL.md"
# Anchor the whole manifest, including the original usage, outside the archive.
MANIFEST_SHA256 = "52851101bcfd4fda1ce2c52c056f506872ad67ccc9127afecbec0c014d15b3c1"
OBJECTIVE = ("Target low total time on 4 KiB, 64 KiB and 1 MiB inputs with uniform, "
             "constant, alternating and zero-heavy data.")


class InvalidEvidence(ValueError):
    """A known rejection, distinct from an unexpected adapter failure."""


class MissingArtifact(InvalidEvidence):
    """A fixed input was absent before reading."""


def read_data(path: Path, limit: int) -> bytes:
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError as exc:
        raise MissingArtifact("missing replay data") from exc
    if path.resolve() != path or not stat.S_ISREG(mode) or mode & 0o111:
        raise InvalidEvidence("expected a regular, non-executable data file")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if not 0 < len(data) <= limit:
        raise InvalidEvidence("invalid artifact size")
    return data


def _check(data: bytes, entry: dict) -> None:
    if entry != {"bytes": len(data), "sha256": sha256(data).hexdigest()}:
        raise InvalidEvidence("artifact commitment mismatch")


def request() -> tuple[dict, bytes]:
    raw = read_data(ARCHIVE / "manifest.json", 4096)
    if sha256(raw).hexdigest() != MANIFEST_SHA256:
        raise InvalidEvidence("wrong Phase 4E manifest")
    manifest = json.loads(raw)
    protocol = read_data(PROTOCOL, 8192)
    if manifest["task"] != PROBLEM or sha256(protocol).hexdigest() != manifest["protocol_sha256"]:
        raise InvalidEvidence("wrong task or protocol")
    prompt = read_data(ARCHIVE / "prompt.txt", MESSAGE_LIMIT)
    _check(prompt, manifest["files"]["prompt.txt"])
    if OBJECTIVE.encode("ascii") not in prompt:
        raise InvalidEvidence("objective differs from the frozen prompt")
    return manifest, prompt


def replay_proposal(prompt: bytes) -> bytes:
    """The sole adapter. The prompt must be the one answered by this transcript."""
    if prompt != read_data(ARCHIVE / "prompt.txt", MESSAGE_LIMIT):
        raise InvalidEvidence("different request")
    return read_data(ARCHIVE / "response.txt", MESSAGE_LIMIT)


def verify(manifest: dict, response: bytes, source: bytes) -> None:
    _check(response, manifest["files"]["response.txt"])
    _check(source, manifest["files"]["source.txt"])
    if read_data(ARCHIVE / "source.txt", SOURCE_LIMIT) != source:
        raise InvalidEvidence("extraction differs from the archived source")
