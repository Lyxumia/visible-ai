"""Unit tests for the platform-safe process helpers in tests/run_acceptance.py.

These tests exercise the cross-platform restart/persistence plumbing without
starting a real server: PID liveness, command-line discovery, the "is this our
isolated server" safety gate, and the Windows fallback branches (mocked
psutil/ctypes).  They never touch the real data directory or signal a foreign
process.
"""
import os
import signal
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import run_acceptance


DATA = Path("/tmp/visible-test-acceptance-data")


class _FakeKernel32:
    """Stands in for ctypes.windll.kernel32 on non-Windows hosts."""

    def __init__(self, exit_code=259, open_handle=1):
        self.exit_code = exit_code
        self.open_handle = open_handle
        self.closed = []

    def OpenProcess(self, access, inherit, pid):
        return self.open_handle

    def GetExitCodeProcess(self, handle, code):
        code.value = self.exit_code
        return True

    def CloseHandle(self, handle):
        self.closed.append(handle)


class _FakeCULong:
    def __init__(self, value=0):
        self.value = value


def _make_fake_ctypes(exit_code=259, open_handle=1):
    kernel32 = _FakeKernel32(exit_code, open_handle)

    class _Windll:
        pass

    _Windll.kernel32 = kernel32
    fake = SimpleNamespace(c_ulong=_FakeCULong, byref=lambda obj: obj, windll=_Windll)
    return fake, kernel32


class _FakeProcess:
    def __init__(self, pid=123, children=()):
        self.pid = pid
        self._children = list(children)
        self.terminated = False
        self.killed = False

    def children(self, recursive=True):
        return list(self._children)

    def terminate(self):
        self.terminated = True

    def kill(self):
        self.killed = True


class _FakePsutil:
    def __init__(self, proc):
        self._proc = proc

    def Process(self, pid):
        return self._proc

    @staticmethod
    def wait_procs(procs, timeout=None):
        return [], []


class ProcessHelperTests(unittest.TestCase):
    def test_pid_alive_current_process(self):
        self.assertTrue(run_acceptance._pid_alive(os.getpid()))

    def test_pid_alive_nonexistent(self):
        # 2**31 - 1 is the largest possible 32-bit PID and never exists.
        self.assertFalse(run_acceptance._pid_alive(2**31 - 1))

    def test_pid_alive_invalid_inputs(self):
        for bad in (None, 0, -1, "not-a-number"):
            self.assertFalse(run_acceptance._pid_alive(bad))

    def test_process_command_finds_own_python(self):
        command = run_acceptance._process_command(os.getpid()).lower()
        self.assertTrue(command)
        self.assertTrue("python" in command or "unittest" in command)

    def test_process_command_invalid_inputs(self):
        self.assertEqual(run_acceptance._process_command(None), "")
        self.assertEqual(run_acceptance._process_command(0), "")
        self.assertEqual(run_acceptance._process_command("nope"), "")

    def test_is_our_server_rejects_invalid_pids(self):
        for bad in (None, 0, 1, -5):
            self.assertFalse(run_acceptance._is_our_server(bad, DATA))

    def test_is_our_server_rejects_foreign_command(self):
        with patch.object(run_acceptance, "_process_command", return_value="bash"):
            self.assertFalse(run_acceptance._is_our_server(9999, DATA))
        with patch.object(run_acceptance, "_process_command", return_value=""):
            self.assertFalse(run_acceptance._is_our_server(9999, DATA))

    def test_is_our_server_accepts_embedded_env_marker(self):
        # Unix `ps eww` fallback embeds VISIBLE_DATA in the command line.
        command = f"VISIBLE_DATA={DATA} /venv/bin/python -m app.main"
        with patch.object(run_acceptance, "_process_command", return_value=command) as cmd, \
                patch.object(run_acceptance, "_process_env") as env, \
                patch.object(run_acceptance, "_process_cwd") as cwd:
            self.assertTrue(run_acceptance._is_our_server(9999, DATA))
        cmd.assert_called_once()
        env.assert_not_called()
        cwd.assert_not_called()

    def test_is_our_server_accepts_process_env(self):
        with patch.object(run_acceptance, "_process_command", return_value="python -m app.main"), \
                patch.object(run_acceptance, "_process_env", return_value={"VISIBLE_DATA": str(DATA)}):
            self.assertTrue(run_acceptance._is_our_server(9999, DATA))

    def test_is_our_server_rejects_mismatched_env_without_cwd_fallback(self):
        # A readable environment pointing elsewhere must never be overridden by
        # the cwd fallback (protects the production service).
        with patch.object(run_acceptance, "_process_command", return_value="python -m app.main"), \
                patch.object(run_acceptance, "_process_env", return_value={"VISIBLE_DATA": "/elsewhere"}) as env, \
                patch.object(run_acceptance, "_process_cwd") as cwd:
            self.assertFalse(run_acceptance._is_our_server(9999, DATA))
        env.assert_called_once()
        cwd.assert_not_called()

    def test_is_our_server_rejects_unreadable_env_without_cwd_fallback(self):
        with patch.object(run_acceptance, "_process_command", return_value="python -m app.main"), \
                patch.object(run_acceptance, "_process_env", return_value=None), \
                patch.object(run_acceptance, "_process_cwd", return_value=str(run_acceptance.ROOT)) as cwd:
            self.assertFalse(run_acceptance._is_our_server(9999, DATA))
        cwd.assert_not_called()

    def test_is_our_server_rejects_env_without_visible_data(self):
        with patch.object(run_acceptance, "_process_command", return_value="python -m app.main"), \
                patch.object(run_acceptance, "_process_env", return_value={}), \
                patch.object(run_acceptance, "_process_cwd", return_value=str(run_acceptance.ROOT)) as cwd:
            self.assertFalse(run_acceptance._is_our_server(9999, DATA))
        cwd.assert_not_called()

    def test_is_our_server_rejects_unverifiable_process(self):
        with patch.object(run_acceptance, "_process_command", return_value="python -m app.main"), \
                patch.object(run_acceptance, "_process_env", return_value={}), \
                patch.object(run_acceptance, "_process_cwd", return_value=None):
            self.assertFalse(run_acceptance._is_our_server(9999, DATA))


class WindowsBranchTests(unittest.TestCase):
    def test_windows_pid_alive_ctypes(self):
        fake, kernel32 = _make_fake_ctypes(exit_code=259)
        with patch.object(run_acceptance, "ctypes", fake):
            self.assertTrue(run_acceptance._windows_pid_alive(123))
            self.assertEqual(kernel32.closed, [1])

        fake_dead, _ = _make_fake_ctypes(exit_code=0)
        with patch.object(run_acceptance, "ctypes", fake_dead):
            self.assertFalse(run_acceptance._windows_pid_alive(123))

        # OpenProcess returning NULL (0) means "no such process".
        fake_closed, _ = _make_fake_ctypes(open_handle=0)
        with patch.object(run_acceptance, "ctypes", fake_closed):
            self.assertFalse(run_acceptance._windows_pid_alive(123))

    def test_pid_alive_windows_without_psutil(self):
        fake, _ = _make_fake_ctypes(exit_code=259)
        with patch.object(run_acceptance, "psutil", None), \
                patch("os.name", "nt"), \
                patch.object(run_acceptance, "ctypes", fake):
            self.assertTrue(run_acceptance._pid_alive(123))

    def test_process_command_windows_cim_fallback(self):
        with patch.object(run_acceptance, "psutil", None), \
                patch("os.name", "nt"), \
                patch.object(run_acceptance, "subprocess") as sub:
            sub.run.return_value = SimpleNamespace(stdout="python -m app.main")
            result = run_acceptance._process_command(123)
        self.assertEqual(result, "python -m app.main")
        self.assertEqual(sub.run.call_args.args[0][0], "powershell")

    def test_signal_pid_windows_taskkill_fallback(self):
        with patch.object(run_acceptance, "psutil", None), \
                patch("os.name", "nt"), \
                patch.object(run_acceptance, "subprocess") as sub:
            run_acceptance._signal_pid(123, signal.SIGKILL)
            self.assertEqual(sub.run.call_args.args[0], ["taskkill", "/PID", "123", "/T", "/F"])
            run_acceptance._signal_pid(123, signal.SIGTERM)
            self.assertEqual(sub.run.call_args.args[0], ["taskkill", "/PID", "123", "/T"])

    def test_signal_pid_psutil_terminate_and_kill_tree(self):
        parent = _FakeProcess(pid=123)
        child = _FakeProcess(pid=456)
        parent._children = [child]
        with patch.object(run_acceptance, "psutil", _FakePsutil(parent)):
            run_acceptance._signal_pid(123, signal.SIGTERM)
            self.assertTrue(parent.terminated)
            self.assertTrue(child.terminated)
            self.assertFalse(parent.killed)

        parent2 = _FakeProcess(pid=123)
        child2 = _FakeProcess(pid=456)
        parent2._children = [child2]
        with patch.object(run_acceptance, "psutil", _FakePsutil(parent2)):
            run_acceptance._signal_pid(123, signal.SIGKILL)
            self.assertTrue(parent2.killed)
            self.assertTrue(child2.killed)


class RestartHelperTests(unittest.TestCase):
    def test_restart_helper_has_no_unguarded_unix_calls(self):
        for banned in ("os.getpgid", "os.killpg", "ps eww", "os.kill(pid, 0)"):
            self.assertNotIn(banned, run_acceptance.RESTART_HELPER, banned)

    def test_restart_helper_reuses_shared_helpers(self):
        self.assertIn("from tests.run_acceptance import", run_acceptance.RESTART_HELPER)
        for name in ("_is_our_server", "_pid_alive", "_signal_pid"):
            self.assertIn(name, run_acceptance.RESTART_HELPER)

    def test_restart_helper_is_valid_python(self):
        compile(run_acceptance.RESTART_HELPER, "<restart_server.py>", "exec")


if __name__ == "__main__":
    unittest.main()
