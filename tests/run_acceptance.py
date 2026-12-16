#!/usr/bin/env python3
"""Safe, isolated launcher for tests/acceptance_suite.py.

It creates a throw-away data directory, writes an isolated config on a free
localhost port, starts the real server with VISIBLE_DATA pointing at that
directory, runs the acceptance suite against it, restarts the server once for
the persistence checks, and finally stops the server.

The repository's real ./data directory is never used and the test server always
binds to 127.0.0.1.  An explicitly supplied --data directory must be new or
empty and is never deleted by the launcher; only launcher-created temporary
directories are cleaned up automatically.  The launcher itself only needs the
Python standard library; the server and suite run with the project virtualenv
(or --python).

Examples:
    .venv/bin/python tests/run_acceptance.py
    python3 tests/run_acceptance.py --keep
    python3 tests/run_acceptance.py --config-template data/config.json
    python3 tests/run_acceptance.py --data /tmp/new-acceptance-data --port 9443

Exit status is the acceptance suite's real exit status (0 = all checks passed,
1 = at least one failed, 2 = configuration/startup error, 130 = interrupted).
"""
from __future__ import annotations

import argparse
import contextlib
import ctypes
import json
import os
import re
import shlex
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

try:
    import psutil
except Exception:  # pragma: no cover - optional dependency (standard-library fallback below)
    psutil = None

SIGKILL = getattr(signal, "SIGKILL", signal.SIGTERM)  # Windows has no SIGKILL constant

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
REAL_DATA = (ROOT / "data").resolve()
BIND_HOST = "127.0.0.1"


def _default_python() -> str:
    venv = ROOT / ".venv" / "bin" / "python"
    return str(venv) if venv.exists() else sys.executable


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _redact(value: object) -> str:
    text = str(value)
    text = re.sub(r"(#p=)[A-Za-z0-9]{4,}", r"\1<redacted>", text)
    text = re.sub(r"(\bsig=)[^&\s'\"]+", r"\1<redacted>", text)
    text = re.sub(r"(data:[^;,\s]+;base64,)[A-Za-z0-9+/=]+", r"\1<redacted>", text)
    text = re.sub(r"(Bearer\s+)[A-Za-z0-9._\-]+", r"\1<redacted>", text, flags=re.IGNORECASE)
    text = re.sub(
        r"(['\"]?(?:admin_token|device_token|media_secret|pairing_salt|api_key|apikey|"
        r"password|secret|authorization|token)['\"]?\s*[:=]\s*['\"]?)"
        r"[A-Za-z0-9._+/=\-]{4,}",
        r"\1<redacted>",
        text,
        flags=re.IGNORECASE,
    )
    return text


def _health(base: str, ca: str, timeout: float = 3.0) -> bool:
    context = None
    if base.startswith("https"):
        context = ssl.create_default_context(cafile=ca)
    request = urllib.request.Request(base + "/api/health")
    with urllib.request.urlopen(request, context=context, timeout=timeout) as response:
        if response.status != 200:
            return False
        payload = json.loads(response.read().decode("utf-8"))
        return payload.get("status") == "ok"


def _wait_health(
    base: str,
    ca: str,
    timeout: float,
    proc: subprocess.Popen | None = None,
) -> tuple[bool, str]:
    deadline = time.time() + timeout
    last = "keine Antwort"
    while time.time() < deadline:
        if proc is not None and proc.poll() is not None:
            return False, f"Server-Prozess beendet (rc={proc.returncode})"
        try:
            if _health(base, ca):
                return True, "ok"
            last = "health != ok"
        except Exception as exc:
            last = type(exc).__name__
        time.sleep(0.5)
    return False, last


def _pid_alive(pid: int) -> bool:
    """Return True if `pid` refers to a live (non-zombie) process.

    Never signals the target: on Unix a signal-0 probe is a no-op permission
    check, but on Windows ``os.kill(pid, 0)`` is unreliable and can be harmful,
    so the Windows path uses psutil or ``ctypes`` OpenProcess/GetExitCodeProcess
    with ``PROCESS_QUERY_LIMITED_INFORMATION`` instead.
    """
    if pid is None:
        return False
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if psutil is not None:
        try:
            if not psutil.pid_exists(pid):
                return False
            return psutil.Process(pid).status() != psutil.STATUS_ZOMBIE
        except psutil.NoSuchProcess:
            return False
        except Exception:
            # Fall through to the platform-specific probe below.
            pass
    if os.name == "nt":
        return _windows_pid_alive(pid)
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _windows_pid_alive(pid: int) -> bool:
    """Best-effort Windows liveness check without signalling (ctypes fallback)."""
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    STILL_ACTIVE = 259
    try:
        kernel32 = ctypes.windll.kernel32
    except Exception:
        return False
    try:
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return False
        try:
            code = ctypes.c_ulong(0)
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return False
            return code.value == STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    except Exception:
        return False


def _read_pid(pid_file: Path) -> int | None:
    try:
        return int(pid_file.read_text(encoding="utf-8").strip())
    except Exception:
        return None


def _process_command(pid: int) -> str:
    """Return the process command line ('' if unavailable).

    Prefers psutil; on Windows falls back to a PowerShell/CIM query and on Unix
    to the historical ``ps eww`` call (which also embeds the environment).
    """
    if pid is None:
        return ""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return ""
    if pid <= 0:
        return ""
    if psutil is not None:
        try:
            proc = psutil.Process(pid)
            cmdline = proc.cmdline()
            if cmdline:
                return " ".join(cmdline)
            return proc.name()
        except Exception:
            pass
    if os.name == "nt":
        return _windows_process_command(pid)
    try:
        result = subprocess.run(
            ["ps", "eww", "-p", str(pid), "-o", "command="],
            capture_output=True,
            text=True,
            timeout=3,
        )
        return result.stdout.strip()
    except Exception:
        return ""


def _windows_process_command(pid: int) -> str:
    """Best-effort command line via PowerShell/CIM (no psutil on Windows)."""
    script = (
        "Get-CimInstance Win32_Process -Filter \"ProcessId = $args[0]\" "
        "| Select-Object -ExpandProperty CommandLine"
    )
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script, str(pid)],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return result.stdout.strip()
    except Exception:
        return ""


def _process_cwd(pid: int) -> str | None:
    """Working directory of `pid`, or None when unavailable (psutil only)."""
    if psutil is None or pid is None:
        return None
    try:
        return psutil.Process(pid).cwd()
    except Exception:
        return None


def _process_env(pid: int) -> dict | None:
    """Environment of `pid`, or None when it cannot be read (psutil only)."""
    if psutil is None or pid is None:
        return None
    try:
        return psutil.Process(pid).environ() or {}
    except Exception:
        return None


def _is_our_server(pid: int, data: Path) -> bool:
    """Never signal a stale/reused PID that is not our isolated app.main process.

    The isolated test server is launched with ``cwd=ROOT`` and
    ``VISIBLE_DATA=<data>``. On Unix the no-psutil ``ps eww`` fallback embeds the
    environment in the command line, so the marker appears there directly. On
    Windows (and with psutil) the environment is not part of the command line,
    so we require the process environment to be readable and to point exactly at
    our isolated data directory. If it cannot be read we fail closed: a foreign
    ``app.main`` (e.g. the production service) is never accepted.
    """
    if pid is None:
        return False
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 1:
        return False
    command = _process_command(pid)
    if not command or "app.main" not in command:
        return False
    data_str = str(data)
    if f"VISIBLE_DATA={data_str}" in command:
        return True
    env = _process_env(pid)
    if env is None:
        return False
    env_data = env.get("VISIBLE_DATA")
    if env_data is None:
        return False
    return env_data == data_str


def _psutil_children(proc: "psutil.Process") -> list:
    try:
        return proc.children(recursive=True)
    except Exception:
        return []


def _psutil_terminate_tree(proc: "psutil.Process") -> None:
    """Gracefully stop the server and its worker/child processes (psutil)."""
    children = _psutil_children(proc)
    for child in children:
        with contextlib.suppress(Exception):
            child.terminate()
    with contextlib.suppress(Exception):
        proc.terminate()
    try:
        psutil.wait_procs([proc] + children, timeout=3)
    except Exception:
        pass


def _psutil_kill_tree(proc: "psutil.Process") -> None:
    """Force-kill the server and its worker/child processes (psutil)."""
    children = _psutil_children(proc)
    for child in children:
        with contextlib.suppress(Exception):
            child.kill()
    with contextlib.suppress(Exception):
        proc.kill()
    try:
        psutil.wait_procs([proc] + children, timeout=3)
    except Exception:
        pass


def _windows_taskkill(pid: int, force: bool) -> None:
    """Windows no-psutil fallback: kill the PID and its whole tree via taskkill."""
    args = ["taskkill", "/PID", str(pid), "/T"]
    if force:
        args.append("/F")
    with contextlib.suppress(Exception):
        subprocess.run(args, capture_output=True, timeout=10)


def _signal_pid(pid: int, sig: int) -> None:
    """Stop our server (SIGTERM) or force-kill it (SIGKILL), incl. children.

    Prefers psutil so the entire process tree is stopped; on Windows without
    psutil falls back to ``taskkill /PID <pid> /T [/F]`` and on Unix without
    psutil keeps the historical process-group signal. Callers must have verified
    the PID via ``_is_our_server`` first; this function never widens a stale PID.
    """
    if psutil is not None:
        try:
            proc = psutil.Process(pid)
        except Exception:
            return
        if sig == SIGKILL:
            _psutil_kill_tree(proc)
        else:
            _psutil_terminate_tree(proc)
        return
    if os.name == "nt":
        _windows_taskkill(pid, force=(sig == SIGKILL))
        return
    with contextlib.suppress(OSError):
        if os.getpgid(pid) == pid:
            os.killpg(pid, sig)
        else:
            os.kill(pid, sig)


def _stop_server(pid_file: Path, data: Path) -> None:
    pid = _read_pid(pid_file)
    if pid is None:
        return
    if not _pid_alive(pid):
        with contextlib.suppress(OSError):
            pid_file.unlink()
        return
    if not _is_our_server(pid, data):
        # Stale PID file or unrelated process: leave it alone.
        print(
            f"WARNUNG: PID {pid} ist nicht als Test-Server für {data} "
            "verifiziert; Prozess bleibt unangetastet.",
            file=sys.stderr,
        )
        with contextlib.suppress(OSError):
            pid_file.unlink()
        return
    _signal_pid(pid, signal.SIGTERM)
    if not _pid_alive(pid):
        with contextlib.suppress(OSError):
            pid_file.unlink()
        return
    for _ in range(40):
        if not _pid_alive(pid):
            with contextlib.suppress(OSError):
                pid_file.unlink()
            return
        time.sleep(0.25)
    # Re-verify before escalating to SIGKILL (guards against PID reuse while we waited).
    if not _is_our_server(pid, data):
        with contextlib.suppress(OSError):
            pid_file.unlink()
        return
    _signal_pid(pid, SIGKILL)
    for _ in range(20):
        if not _pid_alive(pid):
            break
        time.sleep(0.1)
    with contextlib.suppress(OSError):
        pid_file.unlink()


RESTART_HELPER = '''#!/usr/bin/env python3
"""Restart the isolated acceptance server (generated by tests/run_acceptance.py).

Reuses the launcher's own platform-safe process helpers
(tests.run_acceptance) so the exact same safety checks apply on every
platform: a PID is only ever signalled after it has been verified as this
isolated test server (``app.main`` running against this data directory). The
whole process tree (including workers) is stopped without ever touching the
production service.
"""
import json, os, signal, ssl, subprocess, sys, time, urllib.request
from pathlib import Path

cfg = json.loads((Path(__file__).parent / "acceptance-launch.json").read_text(encoding="utf-8"))
pid_file = Path(cfg["pid_file"])
data = Path(cfg["data"])
root = Path(cfg["cwd"])

# Single source of truth: the launcher's process helpers (platform-safe).
sys.path.insert(0, str(root))
from tests.run_acceptance import _is_our_server, _pid_alive, _signal_pid  # noqa: E402
SIGKILL = getattr(signal, "SIGKILL", signal.SIGTERM)


def health_uptime():
    context = ssl.create_default_context(cafile=cfg["ca"]) if cfg["base"].startswith("https") else None
    try:
        with urllib.request.urlopen(cfg["base"] + "/api/health", context=context, timeout=2) as r:
            if r.status != 200:
                return None
            return json.loads(r.read().decode("utf-8")).get("uptime_s")
    except Exception:
        return None


def read_pid():
    try:
        return int(pid_file.read_text(encoding="utf-8").strip())
    except Exception:
        return None


old = read_pid()
if old is not None:
    if not _pid_alive(old):
        # Stale PID file: remove it, but never signal an unrelated process.
        try:
            pid_file.unlink()
        except OSError:
            pass
    elif not _is_our_server(old, data):
        print("refusing to restart: PID is not this test server", file=sys.stderr)
        sys.exit(1)
    else:
        _signal_pid(old, signal.SIGTERM)
        for _ in range(40):
            if health_uptime() is None:
                break
            time.sleep(0.25)
        if _pid_alive(old):
            if not _is_our_server(old, data):
                print("refusing to force-kill: PID is no longer this test server", file=sys.stderr)
                sys.exit(1)
            _signal_pid(old, SIGKILL)

env = os.environ.copy()
env["VISIBLE_DATA"] = str(data)
env["PYTHONUNBUFFERED"] = "1"
with open(cfg["log"], "ab", buffering=0) as log:
    proc = subprocess.Popen(
        cfg["cmd"],
        cwd=str(root),
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
pid_file.write_text(str(proc.pid), encoding="utf-8")

deadline = time.time() + float(cfg.get("startup_timeout", 120))
while time.time() < deadline:
    if proc.poll() is not None:
        print("server exited during restart", file=sys.stderr)
        sys.exit(1)
    uptime = health_uptime()
    try:
        fresh = uptime is not None and float(uptime) < 60
    except (TypeError, ValueError):
        fresh = False
    if fresh:
        print("server restarted")
        sys.exit(0)
    time.sleep(0.5)
print("restart timeout", file=sys.stderr)
sys.exit(1)
'''


def _tail(path: Path, lines: int = 20) -> str:
    try:
        content = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        return ""
    return "\n".join(_redact(line) for line in content[-lines:])


def _build_config(
    data: Path,
    host: str,
    port: int,
    base: str,
    template: Path | None,
) -> None:
    if any(data.iterdir()):
        raise SystemExit(f"Datenverzeichnis ist nicht leer: {data}")
    config_path = data / "config.json"
    if config_path.exists():
        raise SystemExit(f"Konfiguration existiert bereits: {config_path}")
    cfg: dict = {}
    if template is not None:
        cfg = json.loads(template.read_text(encoding="utf-8"))
        if not isinstance(cfg, dict):
            raise SystemExit(f"Konfigurationsvorlage ist kein JSON-Objekt: {template}")
    server = cfg.setdefault("server", {})
    server["host"] = host
    server["port"] = port
    server["public_base"] = base
    config_path.write_text(
        json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _is_under_temp(path: Path) -> bool:
    try:
        path.resolve().relative_to(Path(tempfile.gettempdir()).resolve())
        return True
    except ValueError:
        return False


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run tests/acceptance_suite.py against a throw-away isolated server."
    )
    parser.add_argument(
        "--data",
        default=os.environ.get("VISIBLE_ACCEPTANCE_DATA") or None,
        help=(
            "data directory that must be new or empty; caller-supplied "
            "directories are never deleted (default: fresh temporary directory)"
        ),
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("VISIBLE_ACCEPTANCE_PORT") or 0) or None,
        help="HTTPS port on 127.0.0.1 (default: free localhost port)",
    )
    parser.add_argument(
        "--python",
        default=os.environ.get("VISIBLE_ACCEPTANCE_PYTHON") or _default_python(),
        help="Python interpreter for server and suite (default: .venv/bin/python)",
    )
    parser.add_argument(
        "--config-template",
        type=Path,
        default=None,
        help="optional config.json template (server host/port are overridden)",
    )
    parser.add_argument(
        "--results",
        type=Path,
        default=TESTS / "acceptance-results.json",
        help="result JSON path (default: tests/acceptance-results.json)",
    )
    parser.add_argument(
        "--startup-timeout",
        type=float,
        default=120.0,
        help="seconds to wait for /api/health (default: 120)",
    )
    parser.add_argument(
        "--keep",
        action="store_true",
        help="keep a launcher-created temporary data directory",
    )
    args = parser.parse_args()

    python_path = Path(args.python).expanduser()
    # Do not resolve symlinks: .venv/bin/python is often a symlink and resolving
    # it would bypass the virtualenv's site-packages.
    if python_path.exists():
        python = str(python_path.absolute())
    else:
        found = shutil.which(str(python_path))
        if not found:
            print(f"Python-Interpreter nicht gefunden: {args.python}", file=sys.stderr)
            return 2
        python = str(Path(found).absolute())

    supplied_data = args.data is not None
    if supplied_data:
        data = Path(args.data).expanduser().resolve()
        if data == REAL_DATA or data.is_relative_to(REAL_DATA):
            print(
                f"ABBRUCH: {data} liegt im echten Datenverzeichnis. "
                "Nutze ein neues oder leeres Verzeichnis.",
                file=sys.stderr,
            )
            return 2
        if data.exists():
            if not data.is_dir():
                print(f"ABBRUCH: {data} ist kein Verzeichnis.", file=sys.stderr)
                return 2
            if any(data.iterdir()):
                print(
                    f"ABBRUCH: {data} ist nicht leer. "
                    "Ein explizit angegebenes Verzeichnis muss neu oder leer sein.",
                    file=sys.stderr,
                )
                return 2
        else:
            data.mkdir(parents=True, exist_ok=True)
        print(
            f"Verwende explizites neues/leeres Datenverzeichnis: {data} "
            "(wird nicht automatisch gelöscht)."
        )
    else:
        data = Path(tempfile.mkdtemp(prefix="visible-acceptance-")).resolve()
        print(f"Erstelle temporäres Datenverzeichnis: {data}")

    port = args.port or _free_port()
    base = f"https://{BIND_HOST}:{port}"
    ca = data / "certs" / "ca.crt"
    pid_file = data / "server.pid"
    log_path = data / "server.log"
    results = args.results.expanduser().resolve()

    if args.config_template is not None:
        print(
            "Hinweis: Die Konfigurationsvorlage kann Zugangsdaten enthalten; "
            "sie wird ausschließlich in das isolierte Datenverzeichnis kopiert."
        )
    try:
        _build_config(data, BIND_HOST, port, base, args.config_template)
    except SystemExit as exc:
        print(str(exc), file=sys.stderr)
        if not supplied_data and _is_under_temp(data):
            shutil.rmtree(data, ignore_errors=True)
        return 2
    except Exception as exc:
        print(f"Konfiguration konnte nicht erstellt werden: {type(exc).__name__}", file=sys.stderr)
        if not supplied_data and _is_under_temp(data):
            shutil.rmtree(data, ignore_errors=True)
        return 2

    cmd = [python, "-m", "app.main"]
    env = os.environ.copy()
    env["VISIBLE_DATA"] = str(data)
    env["PYTHONUNBUFFERED"] = "1"

    print(f"Isoliertes Datenverzeichnis: {data}")
    print(f"Server: {base}")
    print(f"Ergebnisse: {results}")
    print(f"Server-Log: {log_path}")
    print(f"Starte: {' '.join(shlex.quote(part) for part in cmd)}", flush=True)

    log_file = open(log_path, "ab", buffering=0)
    proc = subprocess.Popen(
        cmd,
        cwd=str(ROOT),
        env=env,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    log_file.close()
    pid_file.write_text(str(proc.pid), encoding="utf-8")

    try:
        ok, reason = _wait_health(base, str(ca), args.startup_timeout, proc)
        if not ok:
            print(f"Server nicht bereit: {reason}", file=sys.stderr)
            tail = _tail(log_path)
            if tail:
                print("--- Server-Log (Ende) ---", file=sys.stderr)
                print(tail, file=sys.stderr)
            return 2

        launch_cfg = {
            "cmd": cmd,
            "cwd": str(ROOT),
            "data": str(data),
            "base": base,
            "ca": str(ca),
            "log": str(log_path),
            "pid_file": str(pid_file),
            "startup_timeout": args.startup_timeout,
        }
        (data / "acceptance-launch.json").write_text(
            json.dumps(launch_cfg, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        restart_helper = data / "restart_server.py"
        restart_helper.write_text(RESTART_HELPER, encoding="utf-8")

        suite_env = os.environ.copy()
        suite_env.update(
            {
                "VISIBLE_ACCEPTANCE_BASE": base,
                "VISIBLE_ACCEPTANCE_DATA": str(data),
                "VISIBLE_ACCEPTANCE_CA": str(ca),
                "VISIBLE_ACCEPTANCE_RESULTS": str(results),
                "VISIBLE_ACCEPTANCE_RESTART_CMD": (
                    f"{shlex.quote(python)} {shlex.quote(str(restart_helper))}"
                ),
            }
        )
        # The launcher provides its own restart command; do not let inherited
        # flags bypass the isolated defaults.
        for flag in (
            "VISIBLE_ACCEPTANCE_ALLOW_REAL",
            "VISIBLE_ACCEPTANCE_ALLOW_LAUNCHD",
            "VISIBLE_ACCEPTANCE_LAUNCHD_LABEL",
            "VISIBLE_ACCEPTANCE_ADMIN_TOKEN",
            "VISIBLE_ACCEPTANCE_SECRETS",
        ):
            suite_env.pop(flag, None)

        print("Starte Akzeptanzsuite ...", flush=True)
        completed = subprocess.run(
            [python, str(TESTS / "acceptance_suite.py")],
            cwd=str(ROOT),
            env=suite_env,
        )
        code = completed.returncode
    except KeyboardInterrupt:
        print("\nABBRUCH: Launcher durch Benutzer beendet.", file=sys.stderr)
        code = 130
    finally:
        _stop_server(pid_file, data)

    print(f"\nAcceptance-Exitstatus: {code}")
    print(f"Ergebnisse: {results}")
    print(f"Server-Log: {log_path}")
    print(f"Isoliertes Datenverzeichnis: {data}")
    if code != 0:
        tail = _tail(log_path)
        if tail:
            print("--- Server-Log (Ende) ---")
            print(tail)

    if code == 0 and not args.keep and not supplied_data:
        try:
            results.relative_to(data)
            results_inside_data = True
        except ValueError:
            results_inside_data = False
        if results_inside_data:
            print("Datenverzeichnis behalten, weil die Ergebnisdatei darin liegt.")
        elif not _is_under_temp(data):
            print("Datenverzeichnis behalten: es liegt nicht im temporären Bereich.")
        else:
            shutil.rmtree(data, ignore_errors=True)
            print("Temporäres Datenverzeichnis entfernt (--keep zum Behalten).")

    return code


def _handle_signal(signum, frame):  # noqa: ARG001
    raise KeyboardInterrupt


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _handle_signal)
    sys.exit(main())
