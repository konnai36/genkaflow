"""Small SQL layer. Production PostgreSQL, SQLite for local test only."""
import os
import sqlite3
from contextlib import contextmanager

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
def connect():
    pg = bool(os.getenv("DB_HOST"))
    if pg:
        import psycopg
        from psycopg.rows import dict_row
        conn = psycopg.connect(host=os.environ["DB_HOST"], dbname=os.getenv("DB_NAME","genka"),
                               user=os.getenv("DB_USER","genka"), password=os.environ["DB_PASSWORD"],
                               row_factory=dict_row)
    else:
        conn = sqlite3.connect(os.getenv("GENKA_SQLITE","genka-local.db"), timeout=10)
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

def initialize():
    with connect() as db:
        for statement in SCHEMA:
            db.execute(statement)
        db.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)")
        db.execute("INSERT INTO schema_migrations(version) VALUES (?) ON CONFLICT(version) DO NOTHING", ("001_initial_schema",))
