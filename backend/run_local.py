"""Run TrustLens locally with an embedded PostgreSQL server.

This is the zero-setup option for evaluation:
    .venv/Scripts/python.exe run_local.py

It starts PostgreSQL (via the embedded-postgres wheel), points the app at it,
and runs FastAPI + the built frontend on http://127.0.0.1:8000.
For a regular PostgreSQL server, set DATABASE_URL and run uvicorn directly.
"""
from __future__ import annotations

import os
import socket
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))


def _running_postgres(pgdata: Path) -> int | None:
    """Return the port of a PostgreSQL server that still uses this data directory.

    A previous run can be killed and leave PostgreSQL and its postmaster.pid
    behind. Starting a second server on the same data directory fails, so we
    reuse the running one instead.
    """
    pidfile = pgdata / "postmaster.pid"
    if not pidfile.is_file():
        return None
    try:
        lines = pidfile.read_text(encoding="utf-8", errors="ignore").splitlines()
        port = int(lines[3].strip())
    except (IndexError, ValueError):
        return None
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(1.0)
        if sock.connect_ex(("127.0.0.1", port)) == 0:
            return port
    return None


def _remove_stale_pidfile(pgdata: Path) -> None:
    pidfile = pgdata / "postmaster.pid"
    if pidfile.is_file() and _running_postgres(pgdata) is None:
        print("Removing a stale PostgreSQL lock file from an earlier crash.")
        try:
            pidfile.unlink()
        except OSError as exc:
            print(f"Could not remove {pidfile}: {exc}")


def _database_url(port: int) -> str:
    return f"postgresql+psycopg://postgres:@127.0.0.1:{port}/postgres"


def main() -> None:
    if not os.environ.get("DATABASE_URL"):
        pgdata = BACKEND_DIR / ".pgdata"
        running_port = _running_postgres(pgdata)
        if running_port is not None:
            print(f"Reusing the PostgreSQL server already running on 127.0.0.1:{running_port}")
            os.environ["DATABASE_URL"] = _database_url(running_port)
        else:
            _remove_stale_pidfile(pgdata)
            from embedded_postgres import PostgresServer

            print(f"Starting embedded PostgreSQL in {pgdata} ...")
            try:
                server = PostgresServer(pgdata, cleanup_mode="stop")
            except Exception as exc:
                print(f"PostgreSQL did not start: {exc}")
                print("A leftover postgres.exe can lock this data directory after a forced stop.")
                print("End the postgres process in Task Manager and run this script again,")
                print(f"or delete {pgdata} to start with an empty database.")
                raise SystemExit(1) from exc
            uri = server.get_uri()
            os.environ["DATABASE_URL"] = uri.replace("postgresql://", "postgresql+psycopg://", 1)
            print(f"PostgreSQL is ready on 127.0.0.1:{server.get_postmaster_info().port}")

    dist = BACKEND_DIR.parent / "frontend" / "dist" / "index.html"
    if not dist.is_file():
        print("Note: the frontend is not built, so the app will show an API message at /.")
        print("Build it once: cd frontend && npm install && npm run build")

    import uvicorn

    port = int(os.environ.get("TRUSTLENS_PORT") or os.environ.get("PORT") or "8000")
    if port == 0:
        port = 8000
    print(f"TrustLens: http://127.0.0.1:{port}")
    uvicorn.run("app.main:app", host="127.0.0.1", port=port, log_level="info")


if __name__ == "__main__":
    main()
