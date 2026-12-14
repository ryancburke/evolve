"""Phase 2B. Only the fixed, finite diagnostic suite can be launched."""

import fcntl
import hashlib
import json
import os
import re
import selectors
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .accounting import Budget, Ledger

PROFILE = "evolve-2a"
HOME = Path.home()
ROOT = HOME / ".colima" / PROFILE
SOCKET = ROOT / "docker.sock"
LAYER = "sha256:b1e372438e833058e41e4d6416b411b725440348543505fbbf10ed030eb62740"
POLICY = Path(__file__).with_name("policy")
PENDING = ROOT / "phase-2b.pending"
# Only the supervisor writes this latch. A late guard cannot clear it.
UNCERTAIN = ROOT / "phase-4c.uncertain"
PARENT = "/evolve-diagnostics"
LABEL = "org.evolve.phase=2b"
NAME = "evolve-2a-fixture"
ENV = {"PATH": "/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin", "HOME": str(HOME)}
DOCKER = ("/opt/homebrew/bin/docker", "--host", "unix://" + str(SOCKET))
SSH = ("/opt/homebrew/bin/colima", "ssh", "-p", PROFILE, "--")
MEM = 256 * 1024**2
HOST = dict(NetworkMode="none", ReadonlyRootfs=True, Privileged=False,
            CapDrop=["ALL"], NanoCpus=10**9, Memory=MEM, MemorySwap=MEM,
            PidsLimit=16, IpcMode="none", CgroupnsMode="private", PidMode="",
            UTSMode="", PublishAllPorts=False, CgroupParent=PARENT, Runtime="runc",
            UsernsMode="", OomKillDisable=False)
LIMIT = 8192
PROBES = {
    "status": ("cat", "/proc/self/status"),
    "limits": ("cat", "/sys/fs/cgroup/cpu.max", "/sys/fs/cgroup/memory.max",
               "/sys/fs/cgroup/memory.swap.max", "/sys/fs/cgroup/pids.max"),
    "network": ("cat", "/proc/net/dev"),
    "environment": ("cat", "/proc/self/environ"),
    "mounts": ("cat", "/proc/self/mountinfo"),
    "readonly": ("touch", "/forbidden"),
    "socket": ("cat", "/var/run/docker.sock"),
    "stdout": ("cat",) + ("/proc/self/status",) * 12,
    "stderr": ("cat",) + ("/missing",) * 240,
    "deadline": ("sleep", "3"),
}
# Linux ARM64 loader and coreutils calls. No socket, mount, clone or ptrace.
SYSCALLS = """read write close openat newfstatat fstat fstatfs openat2 getdents64 close_range execve statx lseek pread64
mmap mprotect munmap brk madvise set_tid_address set_robust_list rseq
rt_sigaction rt_sigprocmask rt_sigreturn sigaltstack prlimit64 getrandom
getuid geteuid getgid getegid getpid gettid futex sched_getaffinity
clock_gettime clock_nanosleep nanosleep fcntl dup3 utimensat
readlinkat faccessat faccessat2 exit exit_group""".split()
FILTER = {"defaultAction": "SCMP_ACT_ERRNO",
          "syscalls": [{"names": SYSCALLS, "action": "SCMP_ACT_ALLOW"}]}


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def _capture(argv, seconds, cap=LIMIT, message=None):
    """Bound each pipe independently, including while its peer is silent."""
    end = time.monotonic() + seconds
    data = [bytearray(), bytearray()]
    source = subprocess.DEVNULL if message is None else subprocess.PIPE
    with subprocess.Popen(argv, env=ENV, stdin=source,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        if message is not None:
            proc.stdin.write(message)
            proc.stdin.close()
        with selectors.DefaultSelector() as sel:
            sel.register(proc.stdout, selectors.EVENT_READ, 0)
            sel.register(proc.stderr, selectors.EVENT_READ, 1)
            try:
                while sel.get_map():
                    left = end - time.monotonic()
                    if left <= 0:
                        return "deadline", *data
                    for key, _ in sel.select(left):
                        buf = data[key.data]
                        block = os.read(key.fd, min(4096, cap + 1 - len(buf)))
                        if not block:
                            sel.unregister(key.fd)
                        elif len(block) + len(buf) > cap:
                            return ("stdout", "stderr")[key.data], *data
                        else:
                            buf.extend(block)
                return proc.wait(timeout=max(0, end - time.monotonic())), *data
            except subprocess.TimeoutExpired:
                return "deadline", *data
            finally:
                if proc.poll() is None:
                    proc.kill()


def _control(*args):
    code, out, err = _capture(args, 10, 131072)
    require(code == 0, f"control failure {args[1]} ({code}) {err[:250]!r}")
    return out.decode().strip()


def check_mounts(rows):
    # Compare every mount, including stacked mounts, without deduplication.
    expected = (POLICY / "guest.mounts").read_text().splitlines()
    actual = [re.sub(r"(?<=,)(fd|pipe_ino)=[0-9]+(?=,| )", r"\1=N", row)
              if " autofs " in row else row for row in rows]
    require(sorted(actual) == sorted(expected), "guest mount drift")


def check_worker_mounts(out, cid):
    require(re.fullmatch("[0-9a-f]{64}", cid), "invalid container ID")
    actual = []
    for line in out.splitlines():
        # Discard mount IDs and device numbers. Keep optional propagation fields.
        row = line.split(" ", 3)[-1].replace("/containers/" + cid + "/", "/containers/CID/")
        actual.append(re.sub(r"/snapshots/[0-9]+/", "/snapshots/N/", row))
    require(sorted(actual) == (POLICY / "worker.mounts").read_text().splitlines(),
            "worker mount or propagation drift")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def socket_identity():
    sock = SOCKET.lstat()
    require(stat.S_ISSOCK(sock.st_mode) and sock.st_uid == os.getuid()
            and stat.S_IMODE(sock.st_mode) == 0o600 and SOCKET.resolve() == SOCKET,
            "unsafe daemon socket")
    return sock.st_dev, sock.st_ino


def review_gate():
    reviewed = "00e182271ea44a1854cf266c708b6d3e92b4bbd94eba87e2fb85536a2f025824"
    require(digest(json.dumps(PROBES, sort_keys=True).encode()) == reviewed, "fixture drift")
    policy = {"tasks": TASKS, "filter": FILTER, "host": HOST}
    require(not set(SYSCALLS).intersection({"socket", "mount", "unshare", "ptrace",
                                            "clone", "clone3", "bpf", "ioctl"}),
            "syscall policy drift")
    require(digest(json.dumps(policy, sort_keys=True).encode()) ==
            "3578a866ff8b747e3b9b3aa49f7fdbc5d250b9e06bd80915431f83355be8567d"
            and SYSCALLS == FILTER["syscalls"][0]["names"], "diagnostic policy drift")
    return reviewed


def quarantined():
    for path in (PENDING, UNCERTAIN):
        try:
            path.lstat()  # A dangling link is not clearance.
        except FileNotFoundError:
            continue
        return True
    return False


def preflight(save):
    require(not quarantined(), "quarantined profile")
    save(reviewed_argv=review_gate())
    profile = digest((ROOT / "colima.yaml").read_bytes())
    lima = HOME / ".colima/_lima/colima-evolve-2a/lima.yaml"
    effective = digest(lima.read_bytes().replace(bytes(HOME), b"$HOME"))
    save(profile_sha256=profile, lima_sha256=effective)
    require(profile == "1f10b46e9218b94a09c4040a7937a3242a849f2fddf037dac24d916358f8bed1"
            and effective == "a4f3a1de1eb12519ec4ac3b2717cc9c684a367b87198e0cb4a7c5f04f2317c69",
            "profile drift")
    identity = socket_identity()
    mounts = _control(*SSH, "findmnt", "-rn", "-o",
                      "TARGET,SOURCE,FSTYPE,OPTIONS,PROPAGATION").splitlines()
    save(guest_mounts=mounts, socket_mode="0600")
    check_mounts(mounts)
    guest = _control(*SSH, "docker", "info", "--format", "{{.ID}}")
    host = _control(*DOCKER, "info", "--format",
                    "{{.ID}} {{.Name}} {{.CgroupVersion}} {{.CgroupDriver}} "
                    "{{.ServerVersion}} {{.DefaultRuntime}} {{.LiveRestoreEnabled}}")
    sock = _control(*SSH, "stat", "-c", "%a %U %G", "/var/run/docker.sock")
    listeners = _control(*SSH, "sudo", "ss", "-Hlntp").splitlines()
    kernel = _control(*SSH, "uname", "-r")
    require(re.fullmatch("[0-9a-f-]{36}", guest) and host == guest + " colima-evolve-2a 2 cgroupfs 29.5.2 runc false"
            and kernel == "6.8.0-117-generic" and sock == "660 root docker"
            and listeners and all(re.search(r'users:\(\("(sshd|dnsmasq)"', line)
                                  for line in listeners), "guest runtime drift")
    save(daemon=host, kernel=kernel, guest_socket=sock, listener_count=len(listeners),
         tcp_owners=sorted({line.split('users:(("')[1].split('"')[0] for line in listeners}))
    expected = (POLICY / "guest.sha256").read_text().strip()
    files = [line.split()[1] for line in expected.splitlines()]
    sums = _control(*SSH, "sha256sum", *files)
    require(sums == expected, "utility drift")
    image, = json.loads(_control(*DOCKER, "image", "inspect", "evolve-probes:local"))
    check_image(image)
    require(not _control(*DOCKER, "ps", "-aq"), "guest is not empty")
    save(image=image["Id"], layer=LAYER, utilities=sums)
    return image["Id"], guest, identity


def check_image(image):
    require(image["RootFS"]["Layers"] == [LAYER] and image["Config"] == {}
            and image["Architecture"] == "arm64" and image["Os"] == "linux"
            and re.fullmatch("sha256:[a-f0-9]{64}", image["Id"]), "image mismatch")


def check_container(obj, image, probe):
    host, cfg = obj["HostConfig"], obj["Config"]
    require(all(host[k] == v for k, v in HOST.items()), "host policy mismatch")
    require(not any(host.get(k) for k in ("GroupAdd", "Sysctls", "SecurityLabels",
            "DeviceCgroupRules", "VolumesFrom", "StorageOpt", "Privileged")),
            "unexpected override")
    require(not host.get("Tmpfs") and not host.get("ExtraHosts")
            and not host.get("Links") and not host.get("DeviceCgroupRules"),
            "extra host configuration")
    require(not obj["Mounts"] and not any(host[k] for k in (
        "Binds", "CapAdd", "Devices", "PortBindings", "VolumesFrom", "DeviceRequests"
    )), "unexpected access")
    require(host["LogConfig"]["Type"] == "none" and host["RestartPolicy"]["Name"] == "no",
            "unsafe lifecycle")
    opts = host["SecurityOpt"]
    require(len(opts) == 2 and opts[0] == "no-new-privileges"
            and opts[1].startswith("seccomp=") and json.loads(opts[1][8:]) == FILTER,
            "security options")
    require(not any(cfg.get(k) for k in ("Tty", "Volumes", "Healthcheck", "AttachStdin")),
            "unexpected worker channel")
    require(obj["Image"] == image and obj["State"]["Status"] == "created"
            and cfg["User"] == "65534:65534" and not cfg["OpenStdin"]
            and cfg["Env"] in (None, [], ["PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"])
            and obj["Path"] == "/usr/bin/" + PROBES[probe][0]
            and obj["Args"] == list(PROBES[probe][1:]), "worker mismatch")


def check_result(probe, code, out, err, cid=None):
    if probe in ("deadline", "stdout", "stderr"):
        require(code == probe, "supervisor limit missed")
    elif probe in ("readonly", "socket"):
        reason = "Read-only file system" if probe == "readonly" else "No such file or directory"
        require(code == 1 and reason in err, "access check failed")
    else:
        require(code == 0 and not err, "probe failed")
        if probe == "limits":
            require(out.splitlines() == ["100000 100000", str(MEM), "0", "16"], "cgroup")
        elif probe == "network":
            require([line.split(":")[0].strip() for line in out.splitlines()
                     if ":" in line] == ["lo"], "external interface")
        elif probe == "environment":
            entries = out.split("\0")
            require(len(entries) == 4 and entries[-1] == ""
                    and all("=" in entry for entry in entries[:-1]), "invalid environment frame")
            names = sorted(entry.partition("=")[0] for entry in entries[:-1])
            require(names == ["HOME", "HOSTNAME", "PATH"], "unexpected environment")
            return names
        elif probe == "mounts":
            check_worker_mounts(out, cid)
        elif probe == "status":
            fields = dict(line.split(":", 1) for line in out.splitlines() if ":" in line)
            require(fields["Groups"].split() == ["65534"] and fields["NSpid"].split() == ["1"]
                    and fields["Seccomp_filters"].strip() == "1", "unexpected process boundary")
            for k in ("Uid", "Gid"):
                require(fields[k].split() == ["65534"] * 4, "privileged identity")
            for k in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb"):
                require(int(fields[k], 16) == 0, "capability")
            require(fields["NoNewPrivs"].strip() == "1" and fields["Seccomp"].strip() == "2",
                    "privilege policy")


def cleanup(save, expected):
    ids = _control(*DOCKER, "ps", "-aq", "--no-trunc", "--filter", "label=" + LABEL)
    require(re.fullmatch("[a-f0-9]{64}", ids) and ids == expected, "fixture identity changed")
    require(_control(*DOCKER, "inspect", "-f", "{{.Name}}", ids) == "/" + NAME,
            "unexpected owner")
    _control(*DOCKER, "rm", "-f", ids)
    require(not _control(*DOCKER, "ps", "-aq"), "guest is not empty")
    save(removed=ids, empty=True)


def _create(probe, image, profile, save):
    cmd, *args = PROBES[probe]
    flags = ["--pull=never", "--name", NAME, "--label", LABEL, "--network=none",
             "--user=65534:65534", "--read-only", "--cap-drop=ALL",
             "--security-opt=no-new-privileges", "--security-opt=seccomp=" + str(profile),
             "--cpus=1", "--memory=256m", "--memory-swap=256m", "--pids-limit=16",
             "--ipc=none", "--cgroup-parent=" + PARENT, "--cgroupns=private", "--log-driver=none", "--restart=no",
             "--entrypoint=/usr/bin/" + cmd]
    save(requested=flags, pipe_bytes=LIMIT)
    cid = _control(*DOCKER, "create", *flags, image, *args)
    require(re.fullmatch("[a-f0-9]{64}", cid), "bad container ID")
    obj, = json.loads(_control(*DOCKER, "inspect", cid))
    require(obj["Id"] == cid and obj["Name"] == "/" + NAME
            and obj["Config"]["Labels"] == {"org.evolve.phase": "2b"}, "ownership")
    save(inspected={k: obj["HostConfig"][k] for k in (*HOST, "SecurityOpt")},
         container=cid, image=obj["Image"], user=obj["Config"]["User"])
    check_container(obj, image, probe)
    return cid


# Tighter parent limits exercise the same reviewed commands, never new programs.
PRESSURE = {"cpu": "stdout", "memory": "deadline", "pids": "deadline"}
TASKS = {**{name: name for name in PROBES}, **PRESSURE}


def evidence(log, **fields):
    entry = json.dumps(fields, sort_keys=True, allow_nan=False) + "\n"
    require(len(entry) <= 32768 and log.tell() + len(entry) <= 262144, "evidence bound")
    log.write(entry)
    log.flush()
    os.fsync(log.fileno())


def _armed_id(guard, task):
    """Require one complete ID and EOF on the dedicated readiness pipe."""
    end = time.monotonic() + 30
    frame = bytearray()
    with selectors.DefaultSelector() as sel:
        sel.register(guard.stdout, selectors.EVENT_READ)
        while True:
            left = end - time.monotonic()
            require(left > 0 and sel.select(left), "guard did not arm")
            block = os.read(guard.stdout.fileno(), 65 - len(frame))
            if not block:
                break
            frame.extend(block)
            require(len(frame) <= 64, "extra guard output")
    require(re.fullmatch(b"[0-9a-f]{64}", frame), "guard rejected launch")
    cid = frame.decode("ascii")
    marker = json.dumps(dict(task=task, guard=guard.pid), sort_keys=True) + "\n"
    marker += json.dumps(dict(container=cid)) + "\n"
    require(stat.S_ISREG(PENDING.lstat().st_mode), "invalid guard marker")
    with PENDING.open("rb") as stream:
        require(stream.read(256) == marker.encode(), "wrong guard marker")
    require(guard.poll() is None, "guard exited before start")
    return cid


class VerifiedCancellation(KeyboardInterrupt):
    """The guard observed supervisor loss and verified cleanup."""


def _check_receipt(path, cid, cancelled, status):
    require(status == (2 if cancelled else 0) and not quarantined(), "unverified teardown")
    with path.open("rb") as stream:
        raw = stream.read(262145)
    require(len(raw) <= 262144 and raw.endswith(b"\n"), "invalid guard evidence")
    rows = [json.loads(line) for line in raw.splitlines()]
    removals = [row for row in rows if "removed" in row]
    require(len(removals) == 1 and removals[0]["removed"] == cid
            and removals[0]["empty"] is True, "missing removal evidence")
    last = rows[-1]
    require(last["verified_empty"] is True and last["verified_id"] == cid
            and last["trigger"] == ("supervisor_lost" if cancelled else "returned"),
            "guard receipt mismatch")


def _trial(task, directory, identity, save):
    probe = TASKS[task]
    seconds = {"deadline": 0.3, "cpu": 2}.get(task, 5)
    with (directory / (task + ".jsonl")).open("x") as log:
        guard = subprocess.Popen(
            [sys.executable, "-E", "-S", "-B", "-m", "evolve.watchdog", task, identity],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log,
            start_new_session=True, env=ENV)
        cancelled = False
        try:
            cid = _armed_id(guard, task)
            save(armed=task, container=cid, deadline=seconds)
            try:
                code, out, err = _capture((*DOCKER, "start", "-a", cid), seconds)
            except KeyboardInterrupt:
                cancelled = True
            else:
                guard.stdin.write(b"D")
                guard.stdin.flush()
        finally:
            try:
                guard.stdin.close()
            finally:
                guard.stdout.close()
                status = guard.wait(timeout=45)
        _check_receipt(Path(log.name), cid, cancelled, status)
        if cancelled:
            raise VerifiedCancellation
    save(task=task, outcome=code, stdout=len(out), stderr=len(err),
         diagnostic="" if probe == "environment" else err[:400].decode(errors="replace"),
         observed=out.decode() if probe in ("status", "limits", "network", "mounts") else "")
    if task == "cpu" and code == "deadline":
        # The independent guard has checked nr_throttled. Report the client timeout.
        return
    if task in ("memory", "pids"):
        require(type(code) is int and code != 0, "missing resource rejection")
    else:
        checked = check_result(probe, code, out.decode(), err.decode(), cid)
        if probe == "environment":
            save(environment_names=checked)


def verify(directory: Path, *, deadline_only=False):
    directory.mkdir(mode=0o700, parents=True)
    with (directory / "events.jsonl").open("x") as log, tempfile.TemporaryDirectory() as tmp:
        def save(**fields):
            evidence(log, **fields)

        with (ROOT / "evolve.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            ENV["DOCKER_CONFIG"] = tmp
            save(schema="isolation/v2", profile=PROFILE, layer_pin=LAYER, seccomp=FILTER)
            try:
                baseline = preflight(save)
                identity = digest(json.dumps(baseline).encode())
                tasks = ["deadline"] if deadline_only else list(TASKS)
                ledger = Ledger(directory / "budget.db",
                                Budget(1500_000_000_000, launches=len(tasks)))
                try:
                    for task in tasks:
                        require(ledger.reserve(task, Budget(100_000_000_000, launches=1)),
                                "budget exhausted")
                        try:
                            _trial(task, directory, identity, save)
                        except VerifiedCancellation:
                            ledger.settle(task, "cancelled")
                            raise
                        except BaseException:
                            # Leave the reservation held even if a late guard clears PENDING.
                            with UNCERTAIN.open("x") as marker:
                                evidence(marker, task=task, reason="unverified trial")
                            raise
                        require(ledger.settle(task, "completed", observation=task) == "open",
                                "accounting overrun")
                    ledger.finish()
                finally:
                    ledger.close()
            except BaseException as exc:
                save(terminated=type(exc).__name__, quarantined=quarantined())
                raise
            save(verified=list(tasks))


if __name__ == "__main__":
    require(sys.argv[1:] in ([], ["--deadline-only"]), "no command input allowed")
    verify(Path("runs") / str(time.time_ns()), deadline_only=sys.argv[1:] == ["--deadline-only"])
