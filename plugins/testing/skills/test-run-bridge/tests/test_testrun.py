"""Checks for testrun.py. Run: python3 -m unittest discover -s tests   (about 20 seconds, touches only temp folders)"""

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent / "scripts/testrun.py"
PY = sys.executable


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="testrun-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.env = dict(os.environ, TEST_RUN_STATE=str(self.tmp / "state"),
                        TEST_RUN_HEAVY_LOCK=str(self.tmp / "heavy.lock"),
                        TEST_RUN_CONFIG=str(self.tmp / "config.json"))
        self.env.pop("TEST_RUN_HELD", None)
        for args in (["init", "-q"], ["config", "user.email", "t@example.invalid"], ["config", "user.name", "t"]):
            self.git(*args)
        (self.repo / "src").mkdir()
        (self.repo / "src/a.txt").write_text("a\n")
        (self.repo / "docs.txt").write_text("d\n")
        (self.repo / "package.json").write_text("{}\n")
        (self.repo / ".gitignore").write_text("ignored\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "init")
        self.count = self.tmp / "count"

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True)

    def popen(self, *args, cwd=None):
        return subprocess.Popen([PY, str(TOOL), *args], cwd=cwd or self.repo, env=self.env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def call(self, *args, cwd=None):
        process = self.popen(*args, cwd=cwd)
        out, err = process.communicate(timeout=60)
        self.assertNotIn("Traceback", err)
        text = out if args[0] != "run" else out.strip().splitlines()[-1]
        return process.returncode, json.loads(text)

    def counted(self, code=0, more=""):
        return ["--", "sh", "-c", f"echo x >> '{self.count}'; {more} exit {code}"]

    def runs(self):
        return self.count.read_text().count("x") if self.count.exists() else 0

    def wait_for(self, check, seconds=10):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if check():
                return
            time.sleep(0.05)
        self.fail("condition not reached")


class Reuse(Case):
    def test_pass_is_reused_until_an_input_changes(self):
        run = ["run", "--id", "unit", *self.counted()]
        self.assertEqual(self.call(*run)[1]["result"], "passed")
        self.assertEqual(self.call(*run)[1]["result"], "reused")
        (self.repo / "src/a.txt").write_text("uncommitted\n")
        self.assertEqual(self.call("status")[1]["checks"][0]["result"], "stale")
        self.assertEqual(self.call(*run)[1]["result"], "passed")
        (self.repo / "new.txt").write_text("untracked\n")
        self.assertEqual(self.call(*run)[1]["result"], "passed")
        self.assertEqual(self.runs(), 3)

    def test_narrow_inputs_ignore_other_files_but_not_manifests(self):
        run = ["run", "--id", "unit", "--input", "src", *self.counted()]
        self.call(*run)
        (self.repo / "docs.txt").write_text("changed\n")
        self.assertEqual(self.call(*run)[1]["result"], "reused")
        (self.repo / "package.json").write_text('{"a":1}\n')
        self.assertEqual(self.call(*run)[1]["result"], "passed")

    def test_env_runtime_and_ignored_input_invalidate(self):
        (self.repo / "ignored").write_text("1")
        version = self.tmp / "version"
        version.write_text("1")
        run = ["run", "--id", "unit", "--input", "src", "--input", "ignored", "--env", "MODE",
               "--runtime", f"cat {version}", *self.counted()]
        self.call(*run)
        self.assertEqual(self.call(*run)[1]["result"], "reused")
        self.env["MODE"] = "b"
        self.assertEqual(self.call(*run)[1]["result"], "passed")
        version.write_text("2")
        self.assertEqual(self.call(*run)[1]["result"], "passed")
        (self.repo / "ignored").write_text("2")
        self.assertEqual(self.call(*run)[1]["result"], "passed")

    def test_worktrees_share_a_pass(self):
        self.git("worktree", "add", "-q", str(self.tmp / "other"))
        run = ["run", "--id", "unit", *self.counted()]
        self.call(*run)
        code, result = self.call(*run, cwd=self.tmp / "other")
        self.assertEqual((code, result["result"], self.runs()), (0, "reused", 1))

    def test_force_and_expiry_run_again(self):
        run = ["run", "--id", "unit"]
        self.call(*run, *self.counted())
        self.assertEqual(self.call(*run, "--force", "mandatory repeat", *self.counted())[1]["result"], "passed")
        self.assertEqual(self.call(*run, "--max-age", "0", *self.counted())[1]["result"], "passed")
        self.assertEqual(self.runs(), 3)

    def test_pass_is_not_kept_when_inputs_move_during_the_run(self):
        run = ["run", "--id", "unit", *self.counted(more="echo y >> src/a.txt;")]
        code, result = self.call(*run)
        self.assertEqual((code, result["result"], result["changed"]), (4, "inputs_moved", ["src/a.txt"]))


class Staged(Case):
    def setUp(self):
        super().setUp()
        (self.repo / "src/a.txt").write_text("staged\n")
        self.git("add", "src/a.txt")
        (self.repo / "src/a.txt").write_text("unstaged\n")
        (self.repo / "loose.txt").write_text("untracked\n")
        self.env["TMPDIR"] = str(self.tmp / "t")
        (self.tmp / "t").mkdir()

    def snapshot(self):
        text = subprocess.run("git status --porcelain=v2; git diff; git diff --cached", shell=True, cwd=self.repo,
                              capture_output=True, check=True).stdout
        return text, (self.repo / "src/a.txt").read_text()

    def test_only_staged_content_is_tested_and_nothing_is_touched(self):
        before = self.snapshot()
        check = ["run", "--id", "unit", "--staged", "--", "sh", "-c", "grep -qx staged src/a.txt && [ ! -e loose.txt ]"]
        self.assertEqual(self.call(*check)[1]["result"], "passed")
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(list((self.tmp / "t").iterdir()), [])
        self.assertEqual(self.call(*check)[1]["result"], "reused")
        (self.repo / "src/a.txt").write_text("more unstaged work\n")
        self.assertEqual(self.call("status")[1]["checks"][0]["result"], "valid")
        self.git("add", "src/a.txt")
        self.assertEqual(self.call("status")[1]["checks"][0]["result"], "stale")
        self.assertEqual(self.call(*check)[0], 1)

    def test_subfolder_and_failed_start_clean_up(self):
        check = ["run", "--id", "sub", "--staged", "--", "grep", "-qx", "staged", "a.txt"]
        self.assertEqual(self.call(*check, cwd=self.repo / "src")[0], 0)
        self.assertEqual(self.call("run", "--id", "none", "--staged", "--", "no-such-program-here")[0], 127)
        self.assertEqual(self.call("run", "--id", "x", "--staged", "--input", "src", "--", "true")[0], 64)
        self.assertEqual(list((self.tmp / "t").iterdir()), [])

    def test_works_inside_a_commit_hook(self):
        hook = self.repo / ".git/hooks/pre-commit"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text(f"#!/bin/sh\nexec '{PY}' '{TOOL}' run --id hook --staged -- "
                        "sh -c '! git rev-parse 2>/dev/null && cat src/a.txt'\n")
        hook.chmod(0o755)
        for args, expected in ((["commit", "-qm", "one"], "staged\n"), (["commit", "-qam", "two"], "unstaged\n")):
            done = subprocess.run(["git", *args], cwd=self.repo, env=self.env, capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            result = json.loads((done.stdout + done.stderr).strip().splitlines()[-1])
            self.assertEqual(Path(result["log"]).read_text(), expected)


class Failure(Case):
    def test_unchanged_failure_needs_a_reason_and_is_capped(self):
        run, bad = ["run", "--id", "unit"], self.counted(code=7)
        self.assertEqual(self.call(*run, *bad)[0], 7)
        self.assertEqual(self.call(*run, *bad)[1]["result"], "failed_before")
        self.assertEqual(self.call(*run, "--retry-reason", "network", *bad)[0], 7)
        self.assertEqual(self.call(*run, "--retry-reason", "network", *bad)[0], 7)
        self.assertEqual(self.call(*run, "--retry-reason", "network", *bad)[0], 3)
        self.assertEqual(self.runs(), 3)
        (self.repo / "src/a.txt").write_text("fix\n")
        self.assertEqual(self.call(*run, *bad)[0], 7)

    def test_missing_program_and_bad_usage(self):
        self.assertEqual(self.call("run", "--id", "x", "--", "no-such-program-here")[0], 127)
        self.assertEqual(self.call("run", "--id", "x")[0], 64)
        self.assertEqual(self.call("run", "--id", "x", "--input", "nope", "--", "true")[0], 64)

    def test_machine_config_shares_the_lock_of_a_wrapper(self):
        config, lock = self.tmp / "config.json", self.tmp / "wrapper.lock"
        config.write_text(json.dumps({"heavy_lock": str(lock), "heavy_wrapper": "one-at-a-time"}))
        self.env.pop("TEST_RUN_HEAVY_LOCK")
        self.assertEqual(self.call("probe")[1]["heavy_slots"]["files"], [str(lock)])
        self.assertEqual(self.call("run", "--id", "x", "--heavy", "--", "/a/one-at-a-time", "true")[0], 64)
        for broken in ("{", "[]", '{"heavy_lok": "/a"}', '{"heavy_lock": "relative"}', '{"heavy_lock": 1}'):
            config.write_text(broken)
            self.assertEqual(self.call("run", "--id", "x", "--heavy", "--", "true")[0], 64, broken)


class Stopping(Case):
    def alive(self, pid_file):
        try:
            os.kill(int(pid_file.read_text()), 0)
            return True
        except ProcessLookupError:
            return False

    def test_timeout_ends_grandchildren(self):
        pid = self.tmp / "pid"
        code, result = self.call("run", "--id", "slow", "--timeout", "1", "--", "sh", "-c",
                                 f"sh -c 'echo $$ > {pid}; sleep 60; :' & wait")
        self.assertEqual((code, result["result"]), (124, "timeout"))
        self.wait_for(lambda: not self.alive(pid), 3)

    def test_timeout_ends_a_child_that_ignores_term(self):
        pid = self.tmp / "pid"
        code, _ = self.call("run", "--id", "stubborn", "--timeout", "1", "--", "sh", "-c",
                            f"trap '' TERM; echo $$ > {pid}; while :; do sleep 1; done")
        self.assertEqual(code, 124)
        self.wait_for(lambda: not self.alive(pid), 3)

    def test_leftover_child_does_not_hang_the_tool(self):
        started = time.monotonic()
        code, result = self.call("run", "--id", "daemon", "--", "sh", "-c", "sleep 30 & exit 0")
        self.assertLess(time.monotonic() - started, 8)
        self.assertEqual(code, 0)
        os.killpg(result["left_running_pgid"], signal.SIGKILL)

    def test_term_and_kill_are_reported_as_interrupted_and_rerun(self):
        pid = self.tmp / "pid"
        command = ["run", "--id", "flow", "--", "sh", "-c", f"echo $$ > {pid}; exec sleep 60"]
        first = self.popen(*command)
        self.wait_for(lambda: pid.exists() and pid.read_text().strip())
        first.terminate()
        out, _ = first.communicate(timeout=15)
        self.assertEqual((first.returncode, json.loads(out)["result"]), (130, "interrupted"))
        self.assertFalse(self.alive(pid))
        pid.unlink()
        second = self.popen(*command)
        self.wait_for(lambda: pid.exists() and pid.read_text().strip())
        self.assertEqual(self.call("status")[1]["checks"][0]["result"], "running")
        second.kill()
        second.communicate()
        row = self.call("status")[1]["checks"][0]
        self.assertEqual((row["result"], "possibly_alive_pgid" in row), ("interrupted", True))
        os.killpg(row["possibly_alive_pgid"], signal.SIGKILL)


class Sharing(Case):
    def test_identical_parallel_runs_execute_once(self):
        run = ["run", "--id", "unit", *self.counted(more="sleep 1;")]
        with ThreadPoolExecutor(6) as pool:
            results = [r["result"] for _, r in pool.map(lambda _: self.call(*run), range(6))]
        self.assertEqual((sorted(set(results)), results.count("passed"), self.runs()), (["passed", "reused"], 1, 1))

    def test_waiting_runs_do_not_repeat_a_failure(self):
        run = ["run", "--id", "unit", *self.counted(code=5, more="sleep 0.3;")]
        with ThreadPoolExecutor(4) as pool:
            codes = sorted(code for code, _ in pool.map(lambda _: self.call(*run), range(4)))
        self.assertEqual((codes, self.runs()), ([3, 3, 3, 5], 1))

    def test_parallel_writers_keep_every_record(self):
        with ThreadPoolExecutor(12) as pool:
            list(pool.map(lambda n: self.call("run", "--id", f"c{n}", "--", "true"), range(24)))
        rows = self.call("status")[1]["checks"]
        self.assertEqual((len(rows), {r["result"] for r in rows}), (24, {"valid"}))

    def overlap(self, *options):
        trace = self.tmp / "trace"
        body = f"echo + >> '{trace}'; sleep 0.4; echo - >> '{trace}'"
        with ThreadPoolExecutor(4) as pool:
            codes = list(pool.map(lambda n: self.call("run", "--id", f"h{n}", *options, "--", "sh", "-c", body)[0], range(4)))
        self.assertEqual(codes, [0] * 4)
        return "".join(trace.read_text().split())

    def test_heavy_and_resource_runs_do_not_overlap(self):
        self.assertEqual(self.overlap("--heavy"), "+-" * 4)
        (self.tmp / "trace").unlink()
        shutil.rmtree(self.tmp / "state")
        self.assertEqual(self.overlap("--resource", "phone"), "+-" * 4)

    def test_lock_timeout_does_not_start_the_command(self):
        holder = self.popen("run", "--id", "long", "--heavy", "--", "sleep", "4")
        self.wait_for(lambda: self.call("probe")[1]["heavy_slots"]["in_use"] == 1)
        code, result = self.call("run", "--id", "unit", "--heavy", "--wait", "0.5", *self.counted())
        self.assertEqual((code, result["result"], self.runs()), (75, "lock_not_obtained", 0))
        self.assertEqual(holder.wait(15), 0)
        holder.communicate()

    def test_nested_heavy_run_does_not_wait_for_itself(self):
        code, _ = self.call("run", "--id", "outer", "--heavy", "--", PY, str(TOOL), "run", "--id", "inner", "--heavy",
                            "--wait", "1", "--", "true")
        self.assertEqual(code, 0)

    @unittest.skipUnless(shutil.which("lockf"), "lockf exists on macOS only")
    def test_excludes_lockf_which_deletes_its_file(self):
        lock, trace = self.env["TEST_RUN_HEAVY_LOCK"], self.tmp / "trace"
        body = f"echo + >> '{trace}'; sleep 0.3; echo - >> '{trace}'"

        def job(n):
            if n % 2:
                return self.call("run", "--id", f"m{n}", "--heavy", "--", "sh", "-c", body)[0]
            return subprocess.run(["lockf", "-t", "60", lock, "sh", "-c", body]).returncode
        with ThreadPoolExecutor(10) as pool:
            self.assertEqual(list(pool.map(job, range(10))), [0] * 10)
        self.assertEqual("".join(trace.read_text().split()), "+-" * 10)


if __name__ == "__main__":
    unittest.main()
