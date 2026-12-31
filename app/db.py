"""Small SQL layer. Production PostgreSQL, SQLite for local test only."""

from contextvars import ContextVar
from pathlib import Path
import re

import os
import sqlite3
from contextlib import contextmanager

tenant = ContextVar("tenant", default="DEFAULT")

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS products (
       code TEXT PRIMARY KEY, name TEXT NOT NULL, opening_qty INTEGER NOT NULL CHECK(opening_qty >= 0)
    )""",
    """CREATE TABLE IF NOT EXISTS monthly (
       period TEXT NOT NULL, code TEXT NOT NULL REFERENCES products(code),
       produced INTEGER NOT NULL CHECK(produced >= 0), sold INTEGER NOT NULL CHECK(sold >= 0),
       price BIGINT NOT NULL CHECK(price >= 0), material BIGINT NOT NULL CHECK(material >= 0),
       packaging BIGINT NOT NULL CHECK(packaging >= 0), labor BIGINT NOT NULL CHECK(labor >= 0),
       overhead BIGINT NOT NULL CHECK(overhead >= 0), outsourcing BIGINT NOT NULL CHECK(outsourcing >= 0),
       variable_sales BIGINT NOT NULL CHECK(variable_sales >= 0),
       PRIMARY KEY(period, code)
    )""",
    """CREATE TABLE IF NOT EXISTS expenses (
       period TEXT PRIMARY KEY, fixed_sga BIGINT NOT NULL CHECK(fixed_sga >= 0),
       interest BIGINT NOT NULL CHECK(interest >= 0)
    )""",
]


class DB:
    def __init__(self, conn, pg):
        self.conn, self.pg = conn, pg

    def execute(self, sql, args=()):
        return self.conn.execute(sql.replace("?", "%s") if self.pg else sql, args)

    def all(self, sql, args=()):
        return [dict(r) for r in self.execute(sql, args).fetchall()]

    def one(self, sql, args=()):
        r = self.execute(sql, args).fetchone()
        return dict(r) if r is not None else None


@contextmanager
def connect(directory=False):
    code = "DEFAULT" if directory else tenant.get()
    if not re.fullmatch("[A-Z0-9_]{1,32}", code):
        raise ValueError("Invalid company")
    pg = bool(os.getenv("DB_HOST"))
    if pg:
        import psycopg
        from psycopg.rows import dict_row

        conn = psycopg.connect(
            host=os.environ["DB_HOST"],
            dbname=os.getenv("DB_NAME", "genka"),
            user=os.getenv("DB_USER", "genka"),
            password=os.environ["DB_PASSWORD"],
            row_factory=dict_row,
            options="-c search_path="
            + ("public" if code == "DEFAULT" else "gf_" + code.lower()),
        )
    else:
        conn = sqlite3.connect(
            os.getenv("GENKA_SQLITE", "genka-local.db")
            + ("" if code == "DEFAULT" else "." + code),
            timeout=10,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield DB(conn, pg)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def provision(db, code):
    if db.pg and code != "DEFAULT":
        if not re.fullmatch("[A-Z0-9_]{1,32}", code):
            raise ValueError("Invalid company")
        db.execute("CREATE SCHEMA IF NOT EXISTS gf_" + code.lower())
        db.execute("SET LOCAL search_path TO gf_" + code.lower())
    for statement in SCHEMA:
        db.execute(statement)
    db.execute("""CREATE TABLE IF NOT EXISTS segments (
        code TEXT PRIMARY KEY,name TEXT NOT NULL,starts TEXT,ends TEXT,active BOOLEAN NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS assignments (
        product TEXT PRIMARY KEY REFERENCES products(code),segment TEXT NOT NULL REFERENCES segments(code))""")
    for migration in sorted(
        (Path(__file__).resolve().parents[1] / "migrations").glob("*.sql")
    ):
        if migration.name[:3] >= "003":
            for statement in migration.read_text().split(";"):
                if statement.strip():
                    db.execute(statement)
    if db.pg:
        db.execute("SET LOCAL search_path TO public")


def setup_company(db, code):
    if db.pg or code == "DEFAULT":
        provision(db, code)
    else:
        token = tenant.set(code)
        try:
            with connect() as local:
                provision(local, code)
        finally:
            tenant.reset(token)


def initialize():
    with connect(directory=True) as db:
        if db.pg:
            db.execute("SELECT pg_advisory_xact_lock(7041201)")
        else:
            db.execute("BEGIN IMMEDIATE")
        db.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )
        for statement in (
            (Path(__file__).resolve().parents[1] / "migrations/002_directory.sql")
            .read_text()
            .split(";")
        ):
            if statement.strip():
                db.execute(statement)
        for row in db.all("SELECT code FROM companies"):
            setup_company(db, row["code"])
        for version in (
            "001_initial_schema",
            "002_directory",
            "003_history",
            "004_plans",
            "005_decisions",
            "006_segments",
            "007_inventory_adjustments",
            "008_brand",
            "009_advice",
        ):
            db.execute(
                "INSERT INTO schema_migrations(version) VALUES (?) ON CONFLICT(version) DO NOTHING",
                (version,),
            )
