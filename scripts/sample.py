"""Run as python -m scripts.sample. Refuse non-test or populated databases."""

import os
from fastapi.testclient import TestClient
from app.main import app
from app.db import connect
import runpy

if __name__ == "__main__":
    if (
        os.getenv("DB_HOST") != "127.0.0.1"
        or os.getenv("DB_NAME") != "genka_demo"
        or not os.getenv("GENKA_PASSWORD")
    ):
        raise SystemExit("ローカルの genka_demo と開発用パスワードが必要です")
    with connect() as db:
        if db.one("SELECT tablename FROM pg_tables WHERE schemaname='public' LIMIT 1"):
            raise SystemExit("空のデモDBのみ使用できます")
    with TestClient(app, headers={"X-Genka-Request": "1"}) as client:
        client.auth = (os.getenv("GENKA_USER", "admin"), os.environ["GENKA_PASSWORD"])
        runpy.run_path("tests/test_directory.py")["samples"](client)
