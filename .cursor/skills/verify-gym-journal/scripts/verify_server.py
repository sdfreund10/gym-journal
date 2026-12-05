#!/usr/bin/env python3
"""Launch, check, and stop an isolated Gym Journal instance for verification."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]


def _run_dir(run_id: str) -> Path:
    return Path(f"/tmp/gym-journal-verify-{run_id}")


def _evidence_dir(run_id: str) -> Path:
    return Path(f"/tmp/gym-journal-evidence-{run_id}")


def _state_path(run_id: str) -> Path:
    return _run_dir(run_id) / "state.json"


def _write_verify_settings(run_dir: Path, db_path: Path) -> Path:
    settings_file = run_dir / "verify_settings.py"
    settings_file.write_text(
        "import os\n"
        "os.environ.setdefault('DJANGO_SECRET_KEY', 'verify-secret-key')\n"
        "from config.settings import *  # noqa: F403\n"
        "ALLOWED_HOSTS = ['127.0.0.1', 'localhost']\n"
        "DATABASES = {\n"
        "    'default': {\n"
        "        'ENGINE': 'django.db.backends.sqlite3',\n"
        f"        'NAME': {str(db_path)!r},\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
    )
    return settings_file


def _child_env(run_dir: Path) -> dict[str, str]:
    env = os.environ.copy()
    existing_pythonpath = env.get("PYTHONPATH", "")
    parts = [str(run_dir), str(REPO_ROOT)]
    if existing_pythonpath:
        parts.append(existing_pythonpath)
    env["PYTHONPATH"] = os.pathsep.join(parts)
    env["DJANGO_SETTINGS_MODULE"] = "verify_settings"
    env.setdefault("DJANGO_SECRET_KEY", "verify-secret-key")
    return env


def _http_get(url: str, timeout: float = 2.0) -> tuple[int, str]:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return response.status, response.read().decode("utf-8", errors="replace")


def _http_post_json(url: str, payload: dict[str, str], timeout: float = 2.0) -> tuple[int, dict]:
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.status, json.loads(response.read().decode("utf-8"))


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _pid_matches_runserver(pid: int, port: int) -> bool:
    cmdline_path = Path(f"/proc/{pid}/cmdline")
    if not cmdline_path.exists():
        return _pid_alive(pid)
    cmdline = cmdline_path.read_bytes().decode("utf-8", errors="replace")
    return "runserver" in cmdline and f"127.0.0.1:{port}" in cmdline


def _wait_until_ready(base_url: str, proc: subprocess.Popen, timeout_s: float = 20.0) -> None:
    deadline = time.monotonic() + timeout_s
    last_error = "timed out waiting for server"
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"Server exited early with code {proc.returncode}")
        try:
            status, body = _http_get(f"{base_url}/health/")
            if status == 200 and json.loads(body).get("status") == "ok":
                login_status, _ = _http_get(f"{base_url}/login/")
                if login_status == 200:
                    return
        except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
            last_error = str(exc)
        time.sleep(0.2)
    raise RuntimeError(f"Server failed readiness check: {last_error}")


def cmd_start(args: argparse.Namespace) -> int:
    run_dir = _run_dir(args.run_id)
    evidence_dir = _evidence_dir(args.run_id)
    if _state_path(args.run_id).exists():
        print(f"Run '{args.run_id}' already exists at {run_dir}. Stop it first.", file=sys.stderr)
        return 1

    run_dir.mkdir(parents=True, exist_ok=True)
    evidence_dir.mkdir(parents=True, exist_ok=True)
    db_path = run_dir / "db.sqlite3"
    _write_verify_settings(run_dir, db_path)
    env = _child_env(run_dir)
    manage_py = str(REPO_ROOT / "manage.py")

    for command in (["migrate", "--noinput"], ["seed_dev"]):
        subprocess.run(
            [sys.executable, manage_py, *command],
            cwd=REPO_ROOT,
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )

    log_path = run_dir / "server.log"
    base_url = f"http://127.0.0.1:{args.port}"
    with log_path.open("w", encoding="utf-8") as log_file:
        proc = subprocess.Popen(
            [
                sys.executable,
                manage_py,
                "runserver",
                f"127.0.0.1:{args.port}",
                "--noreload",
            ],
            cwd=REPO_ROOT,
            env=env,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

    try:
        _wait_until_ready(base_url, proc)
    except Exception:
        if _pid_alive(proc.pid):
            os.kill(proc.pid, signal.SIGTERM)
        print(log_path.read_text(encoding="utf-8", errors="replace"), file=sys.stderr)
        shutil.rmtree(run_dir, ignore_errors=True)
        raise

    state = {
        "run_id": args.run_id,
        "pid": proc.pid,
        "port": args.port,
        "base_url": base_url,
        "db_path": str(db_path),
        "log_path": str(log_path),
        "evidence_dir": str(evidence_dir),
    }
    _state_path(args.run_id).write_text(json.dumps(state, indent=2), encoding="utf-8")
    print(json.dumps(state, indent=2))
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    state_file = _state_path(args.run_id)
    if not state_file.exists():
        print(f"FAIL: no state file at {state_file}", file=sys.stderr)
        return 1

    state = json.loads(state_file.read_text(encoding="utf-8"))
    pid = state["pid"]
    port = state["port"]
    base_url = state["base_url"]
    db_path = Path(state["db_path"])

    checks: dict[str, object] = {}
    ok = True

    alive = _pid_alive(pid) and _pid_matches_runserver(pid, port)
    checks["process_owned"] = alive
    ok = ok and alive

    db_exists = db_path.exists()
    checks["db_exists"] = db_exists
    ok = ok and db_exists

    try:
        health_status, health_body = _http_get(f"{base_url}/health/")
        health_ok = health_status == 200 and json.loads(health_body).get("status") == "ok"
    except (urllib.error.URLError, OSError, json.JSONDecodeError):
        health_ok = False
    checks["health_ok"] = health_ok
    ok = ok and health_ok

    try:
        login_status, login_body = _http_get(f"{base_url}/login/")
        login_ok = login_status == 200 and "Sign in" in login_body
    except (urllib.error.URLError, OSError):
        login_ok = False
    checks["login_page_ok"] = login_ok
    ok = ok and login_ok

    try:
        auth_status, auth_payload = _http_post_json(
            f"{base_url}/api/v1/auth/login/",
            {"username": "dev", "password": "dev"},
        )
        auth_ok = auth_status == 200 and bool(auth_payload.get("token"))
    except (urllib.error.URLError, OSError, json.JSONDecodeError):
        auth_ok = False
    checks["dev_auth_ok"] = auth_ok
    ok = ok and auth_ok

    report = {
        "ok": ok,
        "run_id": args.run_id,
        "base_url": base_url,
        "pid": pid,
        "db_path": str(db_path),
        "evidence_dir": state["evidence_dir"],
        "checks": checks,
    }
    print(json.dumps(report, indent=2))
    return 0 if ok else 1


def cmd_stop(args: argparse.Namespace) -> int:
    run_dir = _run_dir(args.run_id)
    state_file = _state_path(args.run_id)
    if state_file.exists():
        state = json.loads(state_file.read_text(encoding="utf-8"))
        pid = state["pid"]
        port = state["port"]
        if _pid_alive(pid) and _pid_matches_runserver(pid, port):
            os.kill(pid, signal.SIGTERM)
            deadline = time.monotonic() + 5.0
            while _pid_alive(pid) and time.monotonic() < deadline:
                time.sleep(0.1)
            if _pid_alive(pid):
                os.kill(pid, signal.SIGKILL)
        evidence_dir = state["evidence_dir"]
    else:
        evidence_dir = str(_evidence_dir(args.run_id))

    if run_dir.exists():
        shutil.rmtree(run_dir)

    print(
        json.dumps(
            {
                "stopped": True,
                "run_id": args.run_id,
                "scratch_removed": str(run_dir),
                "evidence_preserved": evidence_dir,
            },
            indent=2,
        )
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage a Gym Journal verification instance.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    start_parser = subparsers.add_parser("start")
    start_parser.add_argument("--run-id", required=True)
    start_parser.add_argument("--port", type=int, default=18000)
    start_parser.set_defaults(func=cmd_start)

    doctor_parser = subparsers.add_parser("doctor")
    doctor_parser.add_argument("--run-id", required=True)
    doctor_parser.set_defaults(func=cmd_doctor)

    stop_parser = subparsers.add_parser("stop")
    stop_parser.add_argument("--run-id", required=True)
    stop_parser.set_defaults(func=cmd_stop)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
