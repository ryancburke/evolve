"""In-memory double for the subset of E2B Python 2.68.0 used by the adapter."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from .histogram import counter
from .managed_harness import HistogramHarness


class SandboxNotFoundException(Exception):
    pass


class Timeline:
    """Controller-side virtual monotonic clock shared with the transport double."""

    def __init__(self):
        self.elapsed = 0

    def __call__(self):
        return self.elapsed


class SimulatedE2B:
    """No SDK import, credentials, subprocess or network."""

    def __init__(self, clock):
        self.clock = clock
        self.keys = set()

    def create(self, *, idempotency_key, template, cpu_count, memory_mb, network,
               allow_internet_access, lifecycle, timeout, request_timeout, debug,
               retries, envs, volume_mounts):
        if idempotency_key in self.keys or retries or debug or envs or volume_mounts:
            raise ValueError("unexpected create")
        self.keys.add(idempotency_key)
        self.clock.elapsed += 100_000_000
        start = datetime(2000, 1, 1, tzinfo=UTC)
        info = SimpleNamespace(
            sandbox_id=f"mock-{len(self.keys)}", template_id=template,
            cpu_count=cpu_count, memory_mb=memory_mb, state="running", envd_version="0.12.0",
            started_at=start, end_at=start + timedelta(seconds=timeout),
            network=network.copy(), allow_internet_access=allow_internet_access,
            volume_mounts=[], lifecycle=lifecycle.copy(),
        )
        return Sandbox(self, info)


class Sandbox:
    def __init__(self, client, info):
        self.client = client
        self.info = info
        self.sandbox_id = info.sandbox_id
        self.commands = self
        self.stopped = False

    def get_info(self, *, request_timeout, retries):
        self.client.clock.elapsed += 1_000_000
        if self.stopped:
            raise SandboxNotFoundException
        return self.info

    def kill(self, *, request_timeout, retries):
        self.client.clock.elapsed += 9_000_000
        self.stopped = True
        return True

    def run(self, cmd, *, shell, user, background, stdin, timeout, retain_output):
        if not background or retain_output or user != "user" or self.stopped:
            raise ValueError("unexpected command policy")
        self.client.clock.elapsed += 5_000_000
        if shell == ["/usr/bin/printf", "%s\\n"] and not stdin:
            return Handle(self.client, cmd + "\n", None)
        if shell != ["/opt/evolve/histogram-v1"] or not stdin:
            raise ValueError("unexpected harness")
        # Always Counter, including the arm labelled with the proposal digest.
        return Handle(self.client, f"ready:{cmd}\n", HistogramHarness(counter))


class Handle:
    def __init__(self, client, first, harness):
        self.client = client
        self.pending = first
        self.harness = harness
        self.closed = harness is None

    def send_stdin(self, data, *, request_timeout):
        if self.closed or self.pending:
            raise ValueError("out of order")
        self.pending = self.harness.reply(data)
        # Synthetic transport cost includes a small order effect. No guest clock.
        self.client.clock.elapsed += 50_000 + 3 * len(data) + 1_000 * (len(self.client.keys) % 3)

    def close_stdin(self, *, request_timeout):
        self.closed = True
        self.pending = self.harness.finish()

    def __iter__(self):
        while self.pending:
            chunk, self.pending = self.pending[:1024], self.pending[1024:]
            yield chunk, None, None

    def wait(self):
        if not self.closed or self.pending:
            raise ConnectionError("incomplete command")
        return SimpleNamespace(exit_code=0, error=None, stdout=None, stderr=None)
