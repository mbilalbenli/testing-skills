#!/usr/bin/env python3
"""Run one local check with a shared pass record, a machine-wide lock and a timeout.

  testrun.py probe                         machine load, memory, battery, Docker, lock state
  testrun.py run --id ID [options] -- CMD  reuse a valid pass or run CMD once
  testrun.py status [--id ID]              state of every recorded check in this repository

Records are local feedback for agents and worktrees on this machine. They are not CI evidence.
Standard library only, Python 3.9 or later, Linux and macOS.
"""

import argparse
import fcntl
import fnmatch
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

EX_FAILED_BEFORE, EX_INPUTS_MOVED, EX_USAGE, EX_NO_LOCK, EX_TIMEOUT, EX_INTERRUPTED = 3, 4, 64, 75, 124, 130
STATE = Path(os.environ.get("TEST_RUN_STATE") or Path.home() / ".local/state/test-run-bridge")
CONFIG = Path(os.environ.get("TEST_RUN_CONFIG") or Path.home() / ".config/test-run-bridge/config.json")
KEEP_ATTEMPTS = 20
MAX_FAILURES = 3
GRACE_SECONDS = 10
# Added to every narrowed input list, because a dependency change can alter any result.
MANIFESTS = (
    "package.json", "pnpm-lock.yaml", "pnpm-workspace.yaml", "package-lock.json", "yarn.lock", "bun.lock",
    "pubspec.yaml", "pubspec.lock", "pyproject.toml", "uv.lock", "poetry.lock", "requirements*.txt", "Cargo.toml",
    "Cargo.lock", "go.mod", "go.sum", "*.csproj", "*.props", "*.targets", "global.json", "nuget.config",
    "packages.lock.json", "Gemfile.lock", "Podfile.lock", "*.gradle", "*.gradle.kts", ".tool-versions", ".nvmrc",
)


class Stop(Exception):
    def __init__(self, code, result, **detail):
        super().__init__(result)
        self.code, self.result, self.detail = code, result, detail


def usage(message):
    return Stop(EX_USAGE, "usage_error", detail=message)


def output(*cmd, cwd=None, timeout=15):
    try:
        done = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def number(text, default=0.0):
    try:
        return float(text)
    except (TypeError, ValueError):
        return default


# ---------- machine ----------

def linux_machine():
    mem = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, _, rest = line.partition(":")
        mem[key] = int(rest.split()[0]) * 1024
    try:
        stall = number(re.search(r"some avg10=([\d.]+)", Path("/proc/pressure/memory").read_text()).group(1))
    except (OSError, AttributeError):
        stall = 0.0
    battery = None
    for supply in Path("/sys/class/power_supply").glob("*"):
        def read(name, supply=supply):
            try:
                return (supply / name).read_text().strip()
            except OSError:
                return ""
        # scope=Device is a mouse, keyboard or headset, not the computer.
        if read("type") == "Battery" and read("scope") != "Device":
            battery = {"percent": number(read("capacity"), None), "discharging": read("status") == "Discharging"}
    available = mem.get("MemAvailable", 0)
    return {"ram": mem["MemTotal"], "available": available, "swap_used": mem["SwapTotal"] - mem["SwapFree"],
            "battery": battery, "pressure": available < 0.15 * mem["MemTotal"] or stall > 10}


def mac_machine():
    ram = int(number(output("sysctl", "-n", "hw.memsize")))
    vm = output("vm_stat") or ""
    page = int(number((re.search(r"page size of (\d+)", vm) or [0, 16384])[1]))
    pages = {k: int(v) for k, v in re.findall(r"Pages ([\w -]+):\s+(\d+)", vm)}
    available = page * sum(pages.get(k, 0) for k in ("free", "inactive", "speculative", "purgeable"))
    swap = re.search(r"used = ([\d.]+)M", output("sysctl", "-n", "vm.swapusage") or "")
    swap_used = int(number(swap and swap.group(1)) * 1024 ** 2)
    level = int(number(output("sysctl", "-n", "kern.memorystatus_vm_pressure_level"), 1))
    batt = output("pmset", "-g", "batt") or ""
    percent = re.search(r"InternalBattery.*?(\d+)%", batt, re.S)
    battery = {"percent": number(percent.group(1)), "discharging": "Battery Power" in batt} if percent else None
    # The free percentage looks healthy while the machine is already swapping, so swap counts too.
    return {"ram": ram, "available": available, "swap_used": swap_used, "battery": battery,
            "pressure": level >= 2 or swap_used > 0.25 * ram}


def docker_vm_limits():
    """Docker Desktop on a Mac runs in a smaller VM. Read its settings, because a docker command could start that VM."""
    try:
        path = Path.home() / "Library/Group Containers/group.com.docker/settings-store.json"
        settings = {k.lower(): v for k, v in json.loads(path.read_text()).items()}
        return {"cpus": settings["cpus"], "ram_gib": round(settings["memorymib"] / 1024, 1)}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def machine():
    info = mac_machine() if sys.platform == "darwin" else linux_machine()
    info["cores"] = os.cpu_count() or 1
    info["load"] = os.getloadavg()[0]
    return info


def machine_config():
    """Optional: {"heavy_lock": "/path/of/lock", "heavy_wrapper": "command"} for a machine that has its own wrapper."""
    try:
        config = json.loads(CONFIG.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        raise usage(f"Cannot read {CONFIG}: {error}")
    # A mistake here would silently split one lock into two, so stop instead of guessing.
    if (not isinstance(config, dict) or set(config) - {"heavy_lock", "heavy_wrapper"}
            or not all(isinstance(v, str) and v for v in config.values())
            or not os.path.isabs(config.get("heavy_lock", "/"))):
        raise usage(f'{CONFIG} may only hold "heavy_lock" (absolute path) and "heavy_wrapper" (command name)')
    return config


def heavy_slots(info):
    shared = os.environ.get("TEST_RUN_HEAVY_LOCK") or machine_config().get("heavy_lock")
    if shared:
        return [Path(shared)]
    count = max(1, min(info["cores"] // 8, round(info["ram"] / 1024 ** 3) // 16))
    if info["pressure"]:
        count = 1
    return [STATE / "locks" / f"heavy-{n}.lock" for n in range(count)]


def workers(info):
    idle = max(1.0, info["cores"] - info["load"])
    count = min(idle * 0.75, info["available"] / (2 * 1024 ** 3))
    if info["pressure"] or (info["battery"] and info["battery"]["discharging"]):
        count /= 2
    return max(1, int(count))


# ---------- locks ----------

def try_lock(path):
    """Return a held descriptor or None. lockf(1) removes its file on exit, so verify the path afterwards."""
    path.parent.mkdir(parents=True, exist_ok=True)
    while True:
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            return None
        try:
            here, there = os.fstat(fd), os.stat(path)
            if (here.st_dev, here.st_ino) == (there.st_dev, there.st_ino):
                return fd
        except FileNotFoundError:
            pass
        os.close(fd)


def is_held(path):
    if not path.exists():
        return False
    fd = try_lock(path)
    if fd is None:
        return True
    os.close(fd)
    return False


def wait_lock(paths, deadline, what):
    told = False
    while True:
        for path in paths:
            fd = try_lock(path)
            if fd is not None:
                return fd
        if time.monotonic() >= deadline:
            raise Stop(EX_NO_LOCK, "lock_not_obtained", waiting_for=what,
                       detail="The command was not started. Do not start it without the lock.")
        if not told:
            print(f"testrun: waiting for {what}", file=sys.stderr, flush=True)
            told = True
        time.sleep(0.2)


# ---------- inputs ----------

def git(root, *args):
    done = subprocess.run(("git", "-C", str(root)) + args, capture_output=True)
    if done.returncode:
        raise usage(done.stderr.decode(errors="replace").strip() or "git failed")
    return done.stdout.decode("utf-8", "surrogateescape")


class Repo:
    def __init__(self):
        self.root = Path(git(".", "rev-parse", "--show-toplevel").rstrip("\n")).resolve()
        common = git(".", "rev-parse", "--path-format=absolute", "--git-common-dir").rstrip("\n")
        # The common directory is the same for every worktree, so worktrees share records.
        key = hashlib.sha256(os.path.realpath(common).encode()).hexdigest()[:16]
        name = Path(common).parent.name if Path(common).name == ".git" else Path(common).name
        self.state = STATE / "repos" / f"{name}-{key}"
        self.records, self.logs = self.state / "records", self.state / "logs"
        self.cwd = os.path.relpath(Path.cwd().resolve(), self.root)


def digest_file(path):
    if path.is_symlink():
        return "link:" + os.readlink(path)
    if path.is_dir():  # a submodule
        if output("git", "status", "--porcelain", cwd=path) != "":
            raise usage(f"Submodule {path.name} has local changes, so a pass cannot be bound to it")
        return "module:" + (output("git", "rev-parse", "HEAD", cwd=path) or "")
    try:
        data = path.read_bytes()
        return ("x:" if os.access(path, os.X_OK) else "f:") + hashlib.sha256(data).hexdigest()
    except FileNotFoundError:
        return "missing"


def input_files(repo, inputs, cwd):
    known = set(filter(None, git(repo.root, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")))
    if not inputs:
        return known
    chosen = {f for f in known if any(fnmatch.fnmatch(os.path.basename(f), m) for m in MANIFESTS)}
    for item in inputs:
        path = os.path.normpath(os.path.join(repo.root, cwd, item))
        rel = os.path.relpath(path, repo.root)
        if os.path.isfile(path):
            chosen.add(rel)  # an explicitly named file counts even when Git ignores it
            continue
        found = {f for f in known if rel == "." or f == rel or f.startswith(rel + "/") or fnmatch.fnmatch(f, rel)}
        if not found:
            raise usage(f"--input {item} matches no file")
        chosen |= found
    return chosen


def fingerprint(repo, spec):
    if spec["staged"]:  # the index as one tree, so unstaged and untracked files cannot matter
        files = {"staged tree": git(repo.root, "write-tree").strip()}
    else:
        files = {f: digest_file(repo.root / f) for f in input_files(repo, spec["inputs"], spec["cwd"])}
    where = repo.root / spec["cwd"]
    program = shutil.which(spec["command"][0]) or spec["command"][0]
    if os.path.isabs(program) and Path(program).is_relative_to(repo.root):
        program = os.path.relpath(program, repo.root)
    facts = [spec["command"], spec["cwd"], program, platform.system(), platform.machine()]
    for command in spec["runtime"]:
        text = output(*shlex.split(command), cwd=where, timeout=60)
        if text is None:
            raise usage(f"--runtime command failed: {command}")
        facts.append([command, text])
    facts += [[name, os.environ.get(name)] for name in spec["env"]]
    whole = json.dumps([facts, sorted(files.items())], ensure_ascii=True)
    return hashlib.sha256(whole.encode()).hexdigest(), files


# ---------- records ----------

def export_index(repo):
    """Copy the staged content to a temporary folder. The index and the working tree stay untouched."""
    folder = Path(tempfile.mkdtemp(prefix="testrun-staged-")).resolve()
    try:
        git(repo.root, "checkout-index", "--all", f"--prefix={folder}/")
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder


def slug(text):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", text)[:60] + "-" + hashlib.sha256(text.encode()).hexdigest()[:8]


def write_record(path, record):
    # One file per attempt, replaced atomically, so parallel writers cannot drop each other's results.
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(record, indent=1), encoding="utf-8")
    os.replace(temporary, path)


def attempts(repo, check=None):
    found = []
    for path in (repo.records / slug(check) if check else repo.records).glob("*.json" if check else "*/*.json"):
        try:
            found.append((json.loads(path.read_text(encoding="utf-8")), path))
        except (OSError, ValueError):
            continue
    return sorted(found, key=lambda item: (item[0]["started"], item[1].name))


def prune(repo, check):
    for record, path in attempts(repo, check)[:-KEEP_ATTEMPTS]:
        if record["status"] != "running":
            Path(record["log"]).unlink(missing_ok=True)
            path.unlink(missing_ok=True)


def claim_path(record):
    return STATE / "locks" / f"claim-{hashlib.sha256((record['id'] + record['fingerprint']).encode()).hexdigest()[:24]}.lock"


def valid_pass(repo, check, mark, max_age):
    for record, _ in reversed(attempts(repo, check)):
        if (record["status"] == "passed" and record["fingerprint"] == mark
                and time.time() - record["ended"] <= max_age * 3600):
            return record
    return None


def group_alive(pgid):
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:  # macOS answers this way for a group of zombies
        return False


def stop_group(process):
    for sig, patience in ((signal.SIGTERM, GRACE_SECONDS), (signal.SIGKILL, 2)):
        try:
            os.killpg(process.pid, sig)
        except (ProcessLookupError, PermissionError):
            pass
        end = time.monotonic() + patience
        while time.monotonic() < end:
            process.poll()
            if not group_alive(process.pid):
                return
            time.sleep(0.1)


# ---------- commands ----------

def on_signal(number_, _frame):
    raise Stop(EX_INTERRUPTED, "interrupted", signal=signal.Signals(number_).name)


def tail(path, lines=40):
    with open(path, "rb") as handle:
        handle.seek(max(0, os.path.getsize(path) - 16000))
        return "\n".join(handle.read().decode(errors="replace").splitlines()[-lines:])


def summary(record, result, **extra):
    keep = ("id", "exit_code", "seconds", "log")
    return {"result": result, **{k: record[k] for k in keep if k in record}, **extra}


def reused(record):
    age = round((time.time() - record["ended"]) / 60)
    return 0, summary(record, "reused", tested_in=record["worktree"], age_minutes=age)


def known_result(repo, args, mark):
    """Return the answer that existing records already give, or None when the command has to run."""
    record = None if args.force else valid_pass(repo, args.id, mark, args.max_age)
    if record:
        return reused(record)
    failures = [r for r, _ in attempts(repo, args.id) if r["fingerprint"] == mark and r["status"] in ("failed", "timeout")]
    if failures and (len(failures) >= MAX_FAILURES or not args.retry_reason):
        advice = ("Investigate the log and change the inputs." if len(failures) >= MAX_FAILURES else
                  "Read the log. Fix the cause, or pass --retry-reason for a transient failure.")
        return EX_FAILED_BEFORE, summary(failures[-1], "failed_before", failures=len(failures), detail=advice)
    return None


def command_run(args):
    if not args.command:
        raise usage("Put the command after --")
    wrapper = machine_config().get("heavy_wrapper")
    if args.heavy and wrapper and any(os.path.basename(part) == wrapper for part in args.command):
        raise usage(f"{wrapper} takes the same lock. Use either --heavy or {wrapper}, not both.")
    if args.staged and args.input:
        raise usage("--staged always covers everything staged. Leave out --input.")
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, on_signal)
    repo = Repo()
    spec = {"command": args.command, "cwd": repo.cwd, "inputs": sorted(args.input), "runtime": args.runtime,
            "env": sorted(args.env), "staged": args.staged}
    mark, before = fingerprint(repo, spec)
    known = known_result(repo, args, mark)
    if known:
        return known

    deadline = time.monotonic() + args.wait
    held = set(filter(None, os.environ.get("TEST_RUN_HELD", "").split(",")))
    # Fixed order: claim, named resources, heavy slot. It prevents two runs from waiting for each other.
    record = {"id": args.id, "fingerprint": mark}
    waited = time.monotonic()
    locks = [wait_lock([claim_path(record)], deadline, f"an identical run of {args.id}")]
    for name in sorted(set(args.resource) - held):
        locks.append(wait_lock([STATE / "locks" / f"resource-{slug(name)}.lock"], deadline, f"resource {name}"))
    if args.heavy and "heavy" not in held:
        locks.append(wait_lock(heavy_slots(machine()), deadline, "the machine-wide heavy-job lock"))
        held.add("heavy")
    if time.monotonic() - waited > 0.5:  # the tree may have changed while waiting
        current, before = fingerprint(repo, spec)
        if current != mark:
            raise Stop(EX_INPUTS_MOVED, "inputs_changed_while_waiting", detail="Nothing was run. Plan again.")
    known = known_result(repo, args, mark)  # an identical run may have finished in the meantime
    if known:
        return known

    name = f"{time.time_ns()}-{os.getpid()}"
    for folder in (repo.records, repo.logs):
        folder.mkdir(parents=True, exist_ok=True)
    os.chmod(STATE, 0o700)
    log, path = repo.logs / f"{name}.log", repo.records / slug(args.id) / f"{name}.json"
    record.update(spec=spec, status="running", started=time.time(), log=str(log), worktree=str(repo.root),
                  head=output("git", "rev-parse", "HEAD", cwd=repo.root), trust="local", pid=os.getpid(),
                  retry_reason=args.retry_reason, force_reason=args.force)
    command = (["nice", "-n", "10"] if args.heavy and shutil.which("nice") else []) + args.command
    environment = dict(os.environ, TEST_RUN_HELD=",".join(sorted(held | set(args.resource))))
    process, stopped, folder, where = None, None, None, None
    write_record(path, record)
    try:
        if args.staged:
            folder = export_index(repo)
            where = folder / repo.cwd
            for name in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE", "GIT_PREFIX"):  # set inside Git hooks
                environment.pop(name, None)
        # Output goes to a file, so a leftover child cannot keep a pipe open and hang this process.
        with open(log, "wb", opener=lambda p, flags: os.open(p, flags, 0o600)) as stream:
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
                                       start_new_session=True, env=environment, cwd=where)
            record["pgid"] = process.pid
            write_record(path, record)
            code = process.wait(timeout=args.timeout)
        status = "passed" if code == 0 else "failed"
    except subprocess.TimeoutExpired:
        code, status = EX_TIMEOUT, "timeout"
        stop_group(process)
    except Stop as stop:
        code, status, stopped = stop.code, "interrupted", stop
        if process:
            stop_group(process)
    except OSError as error:
        code, status = 127, "failed"
        log.write_text(f"{error}\n")
    finally:
        if folder:
            shutil.rmtree(folder, ignore_errors=True)
    record.update(exit_code=code, ended=time.time(), seconds=round(time.time() - record["started"], 1))
    extra = {}
    if status == "passed":
        try:
            current, after = fingerprint(repo, spec)
        except Stop as stop:
            if stop.code != EX_USAGE:
                raise
            current, after = None, {}  # an input disappeared during the run
        if current != mark:
            status, code = "inputs_moved", EX_INPUTS_MOVED
            extra["changed"] = sorted(f for f in before.keys() | after.keys() if before.get(f) != after.get(f))[:5]
            extra["detail"] = ("The command passed, but its inputs changed meanwhile. The pass is not reusable. "
                               "If the command writes these files itself, narrow --input.")
    if process and status in ("passed", "failed", "inputs_moved") and group_alive(process.pid):
        extra["left_running_pgid"] = process.pid
    record["status"] = status
    write_record(path, record)
    prune(repo, args.id)
    claim_path(record).unlink(missing_ok=True)  # still held here, so waiting runs notice and look again
    if status in ("failed", "timeout"):
        print(tail(log))
    if stopped:
        extra.update(stopped.detail)
    return code, summary(record, status, **extra)


def command_status(args):
    repo, latest = Repo(), {}
    for record, _ in attempts(repo, args.id):
        latest[record["id"]] = record
    rows = []
    for check, record in sorted(latest.items()):
        state, extra = record["status"], {}
        if state == "running" and not is_held(claim_path(record)):
            state = "interrupted"
        if state == "interrupted" and record.get("pgid") and group_alive(record["pgid"]):
            extra["possibly_alive_pgid"] = record["pgid"]
        if state == "passed":
            try:
                same = fingerprint(repo, record["spec"])[0] == record["fingerprint"]
            except Stop:
                same = False
            state = "valid" if same else "stale"
            if same and time.time() - record["ended"] > args.max_age * 3600:
                state = "expired"
        rows.append(summary(record, state, command=shlex.join(record["spec"]["command"]), **extra))
    return 0, {"repository": str(repo.root), "checks": rows}


def command_probe(_args):
    info = machine()
    slots = heavy_slots(info)
    gib = 1024 ** 3
    return 0, {
        "cores": info["cores"], "load": round(info["load"], 1), "ram_gib": round(info["ram"] / gib, 1),
        "available_gib": round(info["available"] / gib, 1), "swap_used_gib": round(info["swap_used"] / gib, 1),
        "memory_pressure": info["pressure"], "battery": info["battery"],
        "docker_vm": docker_vm_limits(),
        "heavy_slots": {"total": len(slots), "in_use": sum(map(is_held, slots)), "files": [str(s) for s in slots]},
        "suggested_workers": workers(info),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("probe", help="show machine limits and lock state")
    status = commands.add_parser("status", help="show the state of recorded checks")
    run = commands.add_parser("run", help="reuse a valid pass or run the command")
    status.add_argument("--id")
    run.add_argument("--id", required=True, help="stable check name, including its variant")
    run.add_argument("--input", action="append", default=[], metavar="PATH",
                     help="file, folder or glob the check depends on (default: the whole repository)")
    run.add_argument("--staged", action="store_true", help="test exactly the staged content, in a temporary copy")
    run.add_argument("--runtime", action="append", default=[], metavar="CMD", help="command whose output identifies a runtime")
    run.add_argument("--env", action="append", default=[], metavar="NAME", help="environment variable that affects the result")
    run.add_argument("--heavy", action="store_true", help="queue on the machine-wide lock and run at low priority")
    run.add_argument("--resource", action="append", default=[], metavar="NAME", help="shared device, database or port to reserve")
    run.add_argument("--timeout", type=float, default=1500, metavar="SEC", help="stop the command after this (default 1500)")
    run.add_argument("--wait", type=float, default=2400, metavar="SEC", help="longest total wait for locks (default 2400)")
    run.add_argument("--retry-reason", metavar="TEXT", help="why an unchanged failure may pass now")
    run.add_argument("--force", metavar="REASON", help="run even if a valid pass exists")
    for sub in (status, run):
        sub.add_argument("--max-age", type=float, default=24, metavar="HOURS", help="oldest reusable pass (default 24)")
    argv = sys.argv[1:]
    cut = argv.index("--") if "--" in argv else len(argv)
    args = parser.parse_args(argv[:cut])
    args.command = argv[cut + 1:]
    try:
        code, result = {"probe": command_probe, "status": command_status, "run": command_run}[args.action](args)
    except Stop as stop:
        code, result = stop.code, {"result": stop.result, **stop.detail}
    print(json.dumps(result, ensure_ascii=False, indent=None if args.action == "run" else 1))
    return code


if __name__ == "__main__":
    sys.exit(main())
