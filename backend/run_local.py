"""Run TrustLens locally with an embedded PostgreSQL server.

This is the zero-setup option for evaluation:
    .venv/Scripts/python.exe run_local.py

It starts PostgreSQL (via the embedded-postgres wheel), points the app at it,
and runs FastAPI + the built frontend on http://127.0.0.1:8000.
For a regular PostgreSQL server, set DATABASE_URL and run uvicorn directly.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))


def main() -> None:
    if not os.environ.get("DATABASE_URL"):
        from embedded_postgres import PostgresServer

        pgdata = BACKEND_DIR / ".pgdata"
        print(f"Starting embedded PostgreSQL in {pgdata} ...")
        server = PostgresServer(pgdata, cleanup_mode="stop")
        uri = server.get_uri()
        os.environ["DATABASE_URL"] = uri.replace("postgresql://", "postgresql+psycopg://", 1)
        print(f"PostgreSQL is ready on 127.0.0.1:{server.get_postmaster_info().port}")
    import uvicorn

    port = int(os.environ.get("TRUSTLENS_PORT") or os.environ.get("PORT") or "8000")
    if port == 0:
        port = 8000
    print(f"TrustLens: http://127.0.0.1:{port}")
    uvicorn.run("app.main:app", host="127.0.0.1", port=port, log_level="info")


if __name__ == "__main__":
    main()
