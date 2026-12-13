"""Phase 2A. Only the fixed, finite diagnostic suite can be launched."""

import fcntl
import json
import os
import re
import selectors
import stat
import subprocess
import tempfile
import time
from pathlib import Path

from .accounting import Budget, Ledger

PROFILE = "evolve-2a"
HOME = Path.home()
ROOT = HOME / ".colima" / PROFILE
SOCKET = ROOT / "docker.sock"
LAYER = "sha256:b1e372438e833058e41e4d6416b411b725440348543505fbbf10ed030eb62740"
LABEL = "org.evolve.phase=2a"
NAME = "evolve-2a-fixture"
ENV = {"PATH": "/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin", "HOME": str(HOME)}
DOCKER = ("/opt/homebrew/bin/docker", "--host", "unix://" + str(SOCKET))
SSH = ("/opt/homebrew/bin/colima", "ssh", "-p", PROFILE, "--")
MEM = 256 * 1024**2
HOST = dict(NetworkMode="none", ReadonlyRootfs=True, Privileged=False,
            CapDrop=["ALL"], NanoCpus=10**9, Memory=MEM, MemorySwap=MEM,
            PidsLimit=16, IpcMode="none", CgroupnsMode="private", PidMode="",
            UTSMode="", PublishAllPorts=False)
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
clock_gettime clock_nanosleep nanosleep ioctl fcntl dup dup3 utimensat
readlinkat faccessat faccessat2 exit exit_group""".split()
FILTER = {"defaultAction": "SCMP_ACT_ERRNO",
          "syscalls": [{"names": SYSCALLS, "action": "SCMP_ACT_ALLOW"}]}


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def _capture(argv, seconds, cap=LIMIT):
    """Bound each pipe independently, including while its peer is silent."""
    end = time.monotonic() + seconds
    data = [bytearray(), bytearray()]
    with subprocess.Popen(argv, env=ENV, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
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
    allowed = set("""autofs binfmt_misc bpf cgroup2 configfs debugfs devpts
        devtmpfs efivarfs fusectl hugetlbfs mqueue proc pstore securityfs sysfs
        tmpfs tracefs""".split())
    require("ext4 /dev/vda1" in rows and "cgroup2 cgroup2" in rows, "missing guest root")
    for row in rows:
        kind, source = row.split()
        require(kind in allowed or (kind in ("ext4", "vfat", "iso9660") and
                re.fullmatch(r"/dev/vd[abc][0-9]*(?:\[/[a-z]+\])?", source)),
                "unexpected guest filesystem")


def preflight(save):
    policy = (ROOT / "colima.yaml").read_text().splitlines()
    expected = ("mounts: null", "forwardAgent: false", "portForwarder: none",
                    "cpu: 4", "memory: 6", "disk: 12", "runtime: docker")
    observed = [s for s in policy if s.split(":")[0] in
                {setting.split(":")[0] for setting in expected}]
    save(expected_profile=expected, observed_profile=observed)
    for setting in expected:
        require([s for s in policy if s.startswith(setting.split(":")[0] + ":")]
                == [setting], "profile mismatch " + setting)
    sock = SOCKET.lstat()
    require(stat.S_ISSOCK(sock.st_mode) and sock.st_uid == os.getuid()
            and stat.S_IMODE(sock.st_mode) == 0o600, "unsafe daemon socket")
    # The finite sleep fixture can briefly leave Docker overlay and namespace mounts.
    # Wait for the idle inventory. Never admit those mounts as a clean baseline.
    for attempt in range(6):
        rows = _control(*SSH, "findmnt", "-rn", "-o", "FSTYPE,SOURCE")
        mounts = sorted(set(rows.splitlines()))
        save(guest_mounts=mounts, socket_mode="0600")
        if "overlay overlay" not in mounts and not any(m.startswith("nsfs ") for m in mounts):
            break
        if attempt < 5:
            time.sleep(1)
    check_mounts(mounts)
    guest = _control(*SSH, "docker", "info", "--format", "{{.ID}}")
    host = _control(*DOCKER, "info", "--format", "{{.ID}} {{.Name}} {{.CgroupVersion}}")
    require(guest and host == guest + " colima-evolve-2a 2", "daemon mismatch")
    save(daemon=host, version=_control(*DOCKER, "version", "--format", "{{.Server.Version}}"))
    image, = json.loads(_control(*DOCKER, "image", "inspect", "evolve-probes:local"))
    check_image(image)
    save(image=image["Id"], layer=LAYER)
    return image["Id"]


def check_image(image):
    require(image["RootFS"]["Layers"] == [LAYER] and image["Config"] == {}
            and image["Architecture"] == "arm64" and image["Os"] == "linux"
            and re.fullmatch("sha256:[a-f0-9]{64}", image["Id"]), "image mismatch")


def check_container(obj, image, probe):
    host, cfg = obj["HostConfig"], obj["Config"]
    require(all(host[k] == v for k, v in HOST.items()), "host policy mismatch")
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
    require(obj["Image"] == image and obj["State"]["Status"] == "created"
            and cfg["User"] == "65534:65534" and not cfg["OpenStdin"]
            and cfg["Env"] in (None, [], ["PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"])
            and obj["Path"] == "/usr/bin/" + PROBES[probe][0]
            and obj["Args"] == list(PROBES[probe][1:]), "worker mismatch")


def check_worker_mounts(out):
    root = False
    for line in out.splitlines():
        details, backing = line.split(" - ", 1)
        target, flags = details.split()[4:6]
        kind = backing.split()[0]
        if target == "/":
            require(kind == "overlay" and "ro" in flags.split(","), "writable root")
            root = True
        elif target in ("/etc/hosts", "/etc/resolv.conf", "/etc/hostname"):
            require(kind == "ext4", "unexpected runtime file")
        else:
            require(target.split("/")[1] in ("dev", "proc", "sys")
                    and kind in ("proc", "tmpfs", "sysfs", "cgroup2", "devpts", "mqueue"),
                    "unexpected worker mount")
    require(root, "no root mount")


def check_result(probe, code, out, err):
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
            names = [item.partition("=")[0] for item in out.split("\0") if item]
            require(set(names) == {"PATH", "HOSTNAME", "HOME"}, "unexpected environment")
        elif probe == "mounts":
            check_worker_mounts(out)
        elif probe == "status":
            fields = dict(line.split(":", 1) for line in out.splitlines() if ":" in line)
            for k in ("Uid", "Gid"):
                require(fields[k].split() == ["65534"] * 4, "privileged identity")
            for k in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb"):
                require(int(fields[k], 16) == 0, "capability")
            require(fields["NoNewPrivs"].strip() == "1" and fields["Seccomp"].strip() == "2",
                    "privilege policy")


def cleanup(save):
    ids = _control(*DOCKER, "ps", "-aq", "--no-trunc", "--filter", "label=" + LABEL)
    if ids:
        require(re.fullmatch("[a-f0-9]{64}", ids), "unexpected fixture count")
        require(_control(*DOCKER, "inspect", "-f", "{{.Name}}", ids) == "/" + NAME,
                "unexpected owner")
        _control(*DOCKER, "rm", "-f", ids)
    require(not _control(*DOCKER, "ps", "-aq"), "guest is not empty")
    save(removed=ids, empty=True)


def _trial(probe, image, profile, save):
    cmd, *args = PROBES[probe]
    flags = ["--pull=never", "--name", NAME, "--label", LABEL, "--network=none",
             "--user=65534:65534", "--read-only", "--cap-drop=ALL",
             "--security-opt=no-new-privileges", "--security-opt=seccomp=" + str(profile),
             "--cpus=1", "--memory=256m", "--memory-swap=256m", "--pids-limit=16",
             "--ipc=none", "--cgroupns=private", "--log-driver=none", "--restart=no",
             "--entrypoint=/usr/bin/" + cmd]
    seconds = 0.3 if probe == "deadline" else 5
    save(probe=probe, requested=flags, seconds=seconds, pipe_bytes=LIMIT)
    try:
        cid = _control(*DOCKER, "create", *flags, image, *args)
        require(re.fullmatch("[a-f0-9]{64}", cid), "bad container ID")
        obj, = json.loads(_control(*DOCKER, "inspect", cid))
        save(inspected={k: obj["HostConfig"][k] for k in
                        (*HOST, "SecurityOpt", "LogConfig", "RestartPolicy")},
             container=cid, image=obj["Image"],
             user=obj["Config"]["User"], mount_count=len(obj["Mounts"]))
        check_container(obj, image, probe)
        code, out, err = _capture((*DOCKER, "start", "-a", cid), seconds)
        if code == "deadline" and probe == "deadline":
            running = _control(*DOCKER, "inspect", "-f", "{{.State.Running}}", cid)
            save(running_at_timeout=running)
            require(running == "true", "timeout before worker start")
        if probe == "environment":
            save(environment_names=[item.partition(b"=")[0].decode() for item in
                                    out.split(b"\0") if item])
        save(outcome=code, diagnostic=err[:400].decode(errors="replace"),
             stdout=len(out), stderr=len(err),
             evidence=out.decode() if probe in ("status", "limits", "network", "mounts") else "")
        check_result(probe, code, out.decode(), err.decode())
    finally:
        cleanup(save)


def verify(directory: Path):
    directory.mkdir(mode=0o700, parents=True)
    with (directory / "events.jsonl").open("x") as log, tempfile.TemporaryDirectory() as tmp:
        def save(**fields):
            log.write(json.dumps(fields, sort_keys=True) + "\n")
            log.flush()
            os.fsync(log.fileno())

        with (ROOT / "evolve.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            profile = Path(tmp) / "policy.json"
            profile.write_text(json.dumps(FILTER))
            save(profile=PROFILE, layer_pin=LAYER, seccomp=FILTER)
            # Never inherit user Docker config, configured proxies or credentials.
            ENV["DOCKER_CONFIG"] = tmp
            image = preflight(save)
            cleanup(save)
            ledger = Ledger(directory / "budget.db", Budget(900_000_000_000, launches=len(PROBES)))
            try:
                for probe in PROBES:
                    require(ledger.reserve(probe, Budget(100_000_000_000, launches=1)),
                            "budget exhausted")
                    try:
                        _trial(probe, image, profile, save)
                    except BaseException as exc:
                        save(failed=probe, error=type(exc).__name__)
                        ledger.settle(probe, "cancelled" if isinstance(exc, KeyboardInterrupt)
                                      else "failed")
                        raise
                    require(ledger.settle(probe, "completed", observation=probe) == "open",
                            "accounting overrun")
                ledger.finish()
            finally:
                ledger.close()


if __name__ == "__main__":
    verify(Path("runs") / str(time.time_ns()))
