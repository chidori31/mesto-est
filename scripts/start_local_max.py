"""Start existing services on Windows using an external, private config directory.

No development authentication, synthetic seed, tunnel or MAX subscription is created.
Run with backend/.venv/Scripts/python.exe. Credentials never appear in arguments.
"""

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]


def read_env(path):
    return dict(
        line.split("=", 1)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#") and "=" in line
    )


def run(args, env, log):
    result = subprocess.run(
        args,
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
        check=False,
        creationflags=subprocess.CREATE_NO_WINDOW,
        timeout=90,
    )
    if result.returncode:
        raise RuntimeError("Local startup command failed; inspect the private startup log")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-dir", required=True, type=Path)
    parser.add_argument("--postgres-bin", required=True, type=Path)
    parser.add_argument("--port", default=8088, type=int)
    parser.add_argument("--db-port", default=55418, type=int)
    args = parser.parse_args()
    if os.name != "nt":
        raise RuntimeError("This launcher is for Windows")
    private = args.private_dir.resolve(strict=True)
    if private.is_relative_to(ROOT):
        raise RuntimeError("Private configuration must be outside the repository")
    if (private / "native-processes.json").exists():
        raise RuntimeError("Saved runtime exists; inspect its processes before starting again")
    if not (ROOT / "frontend/dist/index.html").is_file():
        raise RuntimeError("Build frontend first with npm run build")
    settings = read_env(private / "application.env")
    database = read_env(private / "postgres.env")
    if not settings.get("MAX_BOT_TOKEN"):
        raise RuntimeError("MAX_BOT_TOKEN must exist in private application.env")
    env = os.environ.copy()
    env.update(settings)
    env.update(
        APP_ENV="production",
        DEMO_MODE="false",
        DEV_AUTH_ENABLED="false",
        HOST="127.0.0.1",
        PORT=str(args.port),
        PYTHONUTF8="1",
        PYTHONPATH=str(ROOT / "backend/src"),
        MAX_CA_BUNDLE=str(ROOT / "deploy/certs/max-russian-trusted-ca.pem"),
    )
    url = make_url(settings["DATABASE_URL"]).set(host="127.0.0.1", port=args.db_port)
    env["DATABASE_URL"] = url.render_as_string(hide_password=False)
    pg_env = os.environ.copy()
    pg_env["PGPASSWORD"] = database["POSTGRES_PASSWORD"]
    bin_dir = args.postgres_bin.resolve(strict=True)
    data = private / "pgdata"
    state = {"origin": f"http://127.0.0.1:{args.port}", "db_port": args.db_port}
    with (private / "startup.log").open("a", encoding="utf-8") as startup:
        if not (data / "PG_VERSION").exists():
            pwfile = private / "initdb-password.tmp"
            pwfile.write_text(database["POSTGRES_PASSWORD"], encoding="utf-8")
            try:
                run(
                    [
                        str(bin_dir / "initdb.exe"),
                        "-D",
                        str(data),
                        "-U",
                        database["POSTGRES_USER"],
                        "--pwfile",
                        str(pwfile),
                        "--auth=scram-sha-256",
                        "--encoding=UTF8",
                        "--locale=C",
                    ],
                    pg_env,
                    startup,
                )
            finally:
                pwfile.unlink(missing_ok=True)
        status = subprocess.run(
            [str(bin_dir / "pg_ctl.exe"), "-D", str(data), "status"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=10,
            check=False,
        )
        if status.returncode:
            run(
                [
                    str(bin_dir / "pg_ctl.exe"),
                    "-D",
                    str(data),
                    "-l",
                    str(private / "postgres.log"),
                    "-o",
                    f"-h 127.0.0.1 -p {args.db_port}",
                    "-w",
                    "start",
                ],
                pg_env,
                startup,
            )
        exists = subprocess.run(
            [
                str(bin_dir / "psql.exe"),
                "-h",
                "127.0.0.1",
                "-p",
                str(args.db_port),
                "-U",
                database["POSTGRES_USER"],
                "-d",
                "postgres",
                "-Atc",
                "SELECT 1 FROM pg_database WHERE datname = 'mesto_local_max'",
            ],
            env=pg_env,
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=10,
            check=False,
        )
        if exists.returncode:
            raise RuntimeError("Cannot inspect local PostgreSQL")
        if exists.stdout.strip() != "1":
            run(
                [
                    str(bin_dir / "createdb.exe"),
                    "-h",
                    "127.0.0.1",
                    "-p",
                    str(args.db_port),
                    "-U",
                    database["POSTGRES_USER"],
                    "mesto_local_max",
                ],
                pg_env,
                startup,
            )
        backend = ROOT / "backend"
        previous = Path.cwd()
        os.chdir(backend)
        try:
            run([sys.executable, "-m", "alembic", "upgrade", "head"], env, startup)
            run(
                [sys.executable, "-m", "alembic", "current", "--check-heads"],
                env,
                startup,
            )
            for role, module in (
                ("backend", "mesto_est"),
                ("worker", "mesto_est.worker"),
            ):
                with (private / f"{role}.log").open("a", encoding="utf-8") as output:
                    process = subprocess.Popen(
                        [sys.executable, "-m", module],
                        cwd=backend,
                        env=env,
                        stdin=subprocess.DEVNULL,
                        stdout=output,
                        stderr=subprocess.STDOUT,
                        creationflags=subprocess.CREATE_NO_WINDOW
                        | subprocess.CREATE_NEW_PROCESS_GROUP,
                    )
                state[role + "_pid"] = process.pid
                (private / "native-processes.json").write_text(
                    json.dumps(state, indent=2), encoding="utf-8"
                )
                if role == "backend":
                    for _attempt in range(40):
                        if process.poll() is not None:
                            raise RuntimeError("Backend exited; inspect its private log")
                        try:
                            with urllib.request.urlopen(
                                state["origin"] + "/ready", timeout=2
                            ) as response:
                                if response.status == 200:
                                    break
                        except (urllib.error.URLError, TimeoutError):
                            pass
                        time.sleep(0.5)
                    else:
                        raise RuntimeError("Backend readiness timed out")
                else:
                    time.sleep(2)
                    if process.poll() is not None:
                        raise RuntimeError("Worker exited; inspect its private log")
        finally:
            os.chdir(previous)
    print(json.dumps({"status": "STARTED", **state, "dev_auth": False, "demo_mode": False}))


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        ValueError,
        RuntimeError,
        KeyError,
        subprocess.SubprocessError,
    ) as error:
        print(
            json.dumps(
                {
                    "status": "FAILED",
                    "error_type": type(error).__name__,
                    "message": "Inspect private runtime logs; credentials are never printed",
                }
            )
        )
        raise SystemExit(1) from None
