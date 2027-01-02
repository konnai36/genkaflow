from . import history, plans, decisions
from . import excel
import os
import re
import csv
import io
from .directory import router, identity, tenant
from starlette.concurrency import run_in_threadpool
import base64
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from datetime import date
from . import advice
from fastapi import FastAPI, HTTPException, Request, Query
from fastapi.responses import PlainTextResponse, FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict, field_validator
from .db import connect, initialize
from .calculations import (
    calculate,
    inventory_check,
    simulate_report,
    simulate_year,
    period_sequence,
    trend_report,
)
from .executive_pdf import generate_pdf

STATIC = Path(__file__).parent / "static"
PERIOD_RE = re.compile(r"^[12][0-9]{3}-(0[1-9]|1[0-2])$")
MAX_VALUE = 1_000_000


@asynccontextmanager
async def lifespan(app):
    initialize()
    yield


app = FastAPI(
    title="GenkaFlow",
    version="0.3.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

app.include_router(history.router)
app.include_router(plans.router)
app.include_router(decisions.router)
app.include_router(router)
app.include_router(excel.router)


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.url.path != "/healthz":
        auth = request.headers.get("authorization", "")
        try:
            scheme, encoded = auth.split(" ", 1)
            user, password = (
                base64.b64decode(encoded, validate=True).decode().split(":", 1)
            )
            ok = (
                await run_in_threadpool(
                    identity, user, password, request.query_params.get("company")
                )
                if scheme.lower() == "basic"
                else None
            )
        except (ValueError, UnicodeError):
            ok = None
        if ok is False:
            return PlainTextResponse("会社へのアクセス不可", status_code=403)
        if not ok:
            return PlainTextResponse(
                "認証が必要です",
                status_code=401,
                headers={
                    "WWW-Authenticate": 'Basic realm="GenkaFlow", charset="UTF-8"'
                },
            )
        company, request.state.role = ok
        tenant.set(company)
        request.state.login = user
        if (
            request.method != "GET"
            and request.url.path != "/api/allocation"
            and (
                request.state.role == "viewer"
                or (
                    request.state.role == "reviewer"
                    and request.url.path != "/api/verify"
                )
            )
        ):
            return PlainTextResponse("閲覧専用", status_code=403)
        # Prevent cross-origin browser submissions using cached Basic credentials.
        if (
            request.method in ("POST", "PUT", "PATCH", "DELETE")
            and request.headers.get("x-genka-request") != "1"
        ):
            return PlainTextResponse("Invalid request", status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    )
    return response


app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/healthz")
def health():
    with connect() as db:
        db.execute("SELECT 1")
    return {"status": "ok", "version": app.version}


class Product(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=1, max_length=100)
    opening_qty: int = Field(ge=0, le=MAX_VALUE)

    @field_validator("name")
    @classmethod
    def trim(cls, v):
        if not v.strip():
            raise ValueError("商品名を入力してください")
        return v.strip()


class PeriodRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    period: str
    code: str
    produced: int = Field(ge=0, le=MAX_VALUE)
    sold: int = Field(ge=0, le=MAX_VALUE)
    price: int = Field(ge=0, le=MAX_VALUE)
    material: int = Field(ge=0, le=MAX_VALUE)
    packaging: int = Field(ge=0, le=MAX_VALUE)
    labor: int = Field(ge=0, le=MAX_VALUE)
    overhead: int = Field(ge=0, le=MAX_VALUE)
    outsourcing: int = Field(ge=0, le=MAX_VALUE)
    variable_sales: int = Field(ge=0, le=MAX_VALUE)


class Expense(BaseModel):
    model_config = ConfigDict(extra="forbid")
    period: str
    fixed_sga: int = Field(ge=0, le=10**15)
    interest: int = Field(ge=0, le=10**15)


def period_value(p):
    if not PERIOD_RE.fullmatch(p):
        raise HTTPException(422, "年月はYYYY-MM形式です")
    return p


def acquire_write_lock(db):
    if db.pg:
        db.execute("SELECT pg_advisory_xact_lock(7041201)")
    else:
        db.execute("BEGIN IMMEDIATE")


@app.get("/api/products")
def products():
    with connect() as db:
        return db.all("SELECT * FROM products ORDER BY code")


@app.put("/api/products/{code}")
def save_product(code: str, p: Product):
    with connect() as db:
        acquire_write_lock(db)
        write_product(db, code, p)
    return p


def write_product(db, code, p):
    if code != p.code:
        raise HTTPException(400, "商品コードが一致しません")
    old = db.one("SELECT opening_qty FROM products WHERE code=?", (code,))
    if (
        old
        and old["opening_qty"] != p.opening_qty
        and db.one("SELECT seq FROM journal WHERE action='確定' LIMIT 1")
    ):
        raise HTTPException(409, "確定履歴があるため初期在庫を変更できません")
    db.execute(
        """INSERT INTO products(code,name,opening_qty) VALUES(?,?,?)
                ON CONFLICT(code) DO UPDATE SET name=excluded.name, opening_qty=excluded.opening_qty""",
        (p.code, p.name, p.opening_qty),
    )
    wrong = inventory_check(db, code)
    if wrong:
        raise HTTPException(409, f"{wrong}の在庫がマイナスになります")


@app.get("/api/monthly")
def monthly(period: str | None = None):
    with connect() as db:
        if period is None:
            return db.all("SELECT * FROM monthly ORDER BY period DESC,code")
        period_value(period)
        return db.all("SELECT * FROM monthly WHERE period=? ORDER BY code", (period,))


@app.put("/api/monthly/{period}/{code}")
def save_monthly(request: Request, period: str, code: str, r: PeriodRecord):
    with connect() as db:
        acquire_write_lock(db)
        write_monthly(db, request, period, code, r)
        wrong = inventory_check(db, code)
        if wrong:
            raise HTTPException(
                409,
                f"{wrong}の在庫がマイナスになります。生産数・販売数・初期在庫を確認してください。",
            )
    return r


def write_monthly(db, request, period, code, r):
    period_value(period)
    if (r.period, r.code) != (period, code):
        raise HTTPException(400, "年月・商品コードが一致しません")
    fields = (
        "period",
        "code",
        "produced",
        "sold",
        "price",
        "material",
        "packaging",
        "labor",
        "overhead",
        "outsourcing",
        "variable_sales",
    )
    history.check(db, period)
    history.log(db, request, period, "入力", r.model_dump())
    if not db.one("SELECT code FROM products WHERE code=?", (code,)):
        raise HTTPException(404, "商品が登録されていません")
    existing = db.one(
        "SELECT code FROM monthly WHERE period=? AND code=?", (period, code)
    )
    db.execute(
        """INSERT INTO monthly(period,code,produced,sold,price,material,packaging,labor,overhead,outsourcing,variable_sales)
    VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(period,code) DO UPDATE SET
    produced=excluded.produced,sold=excluded.sold,price=excluded.price,material=excluded.material,packaging=excluded.packaging,
    labor=excluded.labor,overhead=excluded.overhead,outsourcing=excluded.outsourcing,variable_sales=excluded.variable_sales""",
        tuple(getattr(r, x) for x in fields),
    )
    if existing is None:
        history.capture(db, period, code)


@app.delete("/api/monthly/{period}/{code}")
def remove_monthly(request: Request, period: str, code: str):
    period_value(period)
    with connect() as db:
        acquire_write_lock(db)
        history.check(db, period)
        row = db.one("SELECT * FROM monthly WHERE period=? AND code=?", (period, code))
        if not row:
            raise HTTPException(404, "生産・販売実績がありません")
        db.execute("DELETE FROM attribution WHERE period=? AND code=?", (period, code))
        db.execute("DELETE FROM monthly WHERE period=? AND code=?", (period, code))
        wrong = inventory_check(db, code)
        if wrong:
            raise HTTPException(409, f"{wrong}の在庫がマイナスになります")
        history.log(db, request, period, "入力", {"operation": "削除", "monthly": row})
    return {"ok": True}


@app.get("/api/expenses")
def get_expense(period: str | None = None):
    with connect() as db:
        if period is None:
            return db.all("SELECT * FROM expenses ORDER BY period DESC")
        period_value(period)
        return db.one("SELECT * FROM expenses WHERE period=?", (period,))


@app.put("/api/expenses/{period}")
def save_expense(request: Request, period: str, r: Expense):
    with connect() as db:
        acquire_write_lock(db)
        write_expense(db, request, period, r)
    return r


def write_expense(db, request, period, r):
    period_value(period)
    if r.period != period:
        raise HTTPException(400, "年月が一致しません")
    history.check(db, period)
    history.log(db, request, period, "入力", r.model_dump())
    db.execute(
        """INSERT INTO expenses(period,fixed_sga,interest) VALUES(?,?,?)
    ON CONFLICT(period) DO UPDATE SET fixed_sga=excluded.fixed_sga,interest=excluded.interest""",
        (period, r.fixed_sga, r.interest),
    )


@app.delete("/api/expenses/{period}")
def remove_expense(request: Request, period: str):
    period_value(period)
    with connect() as db:
        acquire_write_lock(db)
        history.check(db, period)
        row = db.one("DELETE FROM expenses WHERE period=? RETURNING *", (period,))
        if not row:
            raise HTTPException(404, "月次経費がありません")
        history.log(db, request, period, "入力", {"operation": "削除", "expenses": row})
    return {"ok": True}


class InventoryAdjustment(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    delta: int = Field(ge=-MAX_VALUE, le=MAX_VALUE)
    reason: str = Field(min_length=1, max_length=200)


@app.get("/api/inventory-adjustments")
def inventory_adjustments():
    with connect() as db:
        return db.all("SELECT * FROM inventory_adjustments ORDER BY period DESC,code")


@app.put("/api/inventory-adjustments/{period}/{code}")
def save_inventory_adjustment(
    request: Request, period: str, code: str, entry: InventoryAdjustment
):
    with connect() as db:
        acquire_write_lock(db)
        write_inventory_adjustment(db, request, period, code, entry)
        wrong = inventory_check(db, code)
        if wrong:
            raise HTTPException(409, f"{wrong}の在庫がマイナスになります")
    return entry


def write_inventory_adjustment(db, request, period, code, entry):
    period_value(period)
    if entry.delta == 0:
        raise HTTPException(422, "増減数には0以外を入力してください")
    history.check(db, period)
    if not db.one("SELECT code FROM products WHERE code=?", (code,)):
        raise HTTPException(404, "商品が登録されていません")
    db.execute(
        """INSERT INTO inventory_adjustments(period,code,delta,reason) VALUES(?,?,?,?)
           ON CONFLICT(period,code) DO UPDATE SET delta=excluded.delta,reason=excluded.reason""",
        (period, code, entry.delta, entry.reason),
    )
    history.log(
        db,
        request,
        period,
        "入力",
        {"inventory_adjustment": {"code": code, **entry.model_dump()}},
    )


@app.delete("/api/inventory-adjustments/{period}/{code}")
def remove_inventory_adjustment(request: Request, period: str, code: str):
    period_value(period)
    with connect() as db:
        acquire_write_lock(db)
        history.check(db, period)
        row = db.one(
            "DELETE FROM inventory_adjustments WHERE period=? AND code=? RETURNING *",
            (period, code),
        )
        if not row:
            raise HTTPException(404, "在庫調整がありません")
        wrong = inventory_check(db, code)
        if wrong:
            raise HTTPException(409, f"{wrong}の在庫がマイナスになります")
        history.log(
            db,
            request,
            period,
            "入力",
            {"operation": "削除", "inventory_adjustment": row},
        )
    return {"ok": True}


def adjustments_through(db, period):
    return db.all("SELECT * FROM inventory_adjustments WHERE period<=?", (period,))


def report_data(period, include_segments=False):
    period_value(period)
    return report_window([period], include_segments)[0]


def report_window(periods, include_segments=False, complete_only=False):
    first, last = periods[0], periods[-1]
    with connect() as db:
        if db.pg:
            db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        else:
            db.execute("BEGIN")
        products = db.all("SELECT * FROM products ORDER BY code")
        records = db.all("SELECT * FROM monthly WHERE period<=? ORDER BY period,code", (last,))
        expenses = {
            row["period"]: row for row in db.all(
                "SELECT * FROM expenses WHERE period BETWEEN ? AND ?", (first, last)
            )
        }
        adjustments = adjustments_through(db, last)
        segments = {}
        if include_segments:
            segments = {
                (row["period"], row["code"]): row for row in db.all(
                    "SELECT period,code,segment,name FROM attribution WHERE period BETWEEN ? AND ?",
                    (first, last),
                )
            }
    if complete_only:
        activity = {row["period"] for row in records}
        periods = [period for period in periods if period in expenses and period in activity]
    reports = []
    for period in periods:
        report = calculate(products, records, expenses.get(period), period, adjustments)
        if include_segments:
            for row in report["rows"]:
                attribution = segments.get((period, row["code"]), {})
                row["segment"] = attribution.get("segment")
                row["segment_name"] = attribution.get("name")
        reports.append(report)
    return reports


@app.get("/api/report")
def report(period: str):
    return report_data(period)


def trend_data(period, months):
    period_value(period)
    window = period_sequence(period, months)
    with connect() as db:
        if db.pg:
            db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        else:
            db.execute("BEGIN")
        products = db.all("SELECT * FROM products ORDER BY code")
        records = db.all(
            "SELECT * FROM monthly WHERE period<=? ORDER BY period,code", (period,)
        )
        expenses = db.all(
            "SELECT * FROM expenses WHERE period>=? AND period<=? ORDER BY period",
            (window[0], period),
        )
    return trend_report(products, records, expenses, window)


@app.get("/api/report/pdf")
def executive_pdf(period: str):
    period_value(period)
    window = period_sequence(period, 12)
    with connect() as db:
        if db.pg:
            db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        else:
            db.execute("BEGIN")
        products = db.all("SELECT * FROM products ORDER BY code")
        records = db.all(
            "SELECT * FROM monthly WHERE period<=? ORDER BY period,code", (period,)
        )
        expenses = db.all(
            "SELECT * FROM expenses WHERE period>=? AND period<=? ORDER BY period",
            (window[0], period),
        )
        adjustments = adjustments_through(db, period)
    expense = next((r for r in expenses if r["period"] == period), None)
    r = calculate(products, records, expense, period, adjustments)
    history = trend_report(products, records, expenses, window)
    return Response(
        generate_pdf(r, history),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="genka-management-{period}.pdf"'
        },
    )


@app.get("/api/trend")
def trend(period: str, months: int = Query(12, ge=1, le=24)):
    return trend_data(period, months)


@app.get("/api/trend/export")
def export_trend(period: str, months: int = Query(12, ge=1, le=24)):
    rows = trend_data(period, months)
    keys = (
        "period",
        "sales",
        "cost",
        "variable_sales_total",
        "contribution",
        "fixed_sga",
        "operating_profit",
        "interest",
        "pretax_estimate",
        "profit_rate",
        "break_even",
        "sold",
        "produced",
    )
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(
        [
            "年月",
            "売上高",
            "販売分製造原価",
            "変動販売費",
            "貢献利益",
            "固定販管費",
            "営業利益試算",
            "支払金利",
            "税引前利益試算",
            "税引前利益率(%)",
            "営業損益分岐点",
            "販売数量",
            "生産数量",
        ]
    )
    for r in rows:
        writer.writerow([r[k] for k in keys])
    return Response(
        out.getvalue().encode("utf-8-sig"),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="genka-trend-{period}.csv"'
        },
    )


@app.get("/api/simulation")
def simulation(
    period: str,
    code: str = "",
    scope: Literal["month", "year"] = "month",
    price_change: int = Query(0, ge=-100, le=300),
    quantity_change: int = Query(0, ge=-100, le=300),
    cost_change: int = Query(0, ge=-100, le=300),
    variable_change: int = Query(0, ge=-100, le=300),
    fixed_change: int = Query(0, ge=-100, le=300),
    interest_change: int = Query(0, ge=-100, le=300),
):
    conditions = dict(
        code=code, price_change=price_change, quantity_change=quantity_change,
        cost_change=cost_change, variable_change=variable_change,
        fixed_change=fixed_change, interest_change=interest_change,
    )
    if scope == "year":
        if not re.fullmatch(r"[12][0-9]{3}", period):
            raise HTTPException(422, "年はYYYY形式です")
        reports = report_window(period_sequence(period + "-12", 12), True, complete_only=True)
        if not reports:
            raise HTTPException(409, "生産・販売実績と経費を入力済みの月がありません。")
        if code and not any(row["code"] == code for report in reports for row in report["rows"]):
            raise HTTPException(404, "集計対象月に対象商品の実績がありません。")
        return simulate_year(reports, period, **conditions)
    r = report_data(period, include_segments=True)
    if not r["rows"] or not r["expense_entered"]:
        raise HTTPException(409, "基準月の生産・販売実績と月次経費を入力してください。")
    if code and not any(x["code"] == code for x in r["rows"]):
        raise HTTPException(404, "基準月に対象商品の実績がありません。")
    return simulate_report(r, **conditions)


@app.get("/api/periods")
def periods():
    with connect() as db:
        return [
            r["period"]
            for r in db.all(
                """SELECT period FROM monthly UNION SELECT period FROM expenses
                   UNION SELECT period FROM inventory_adjustments ORDER BY period DESC"""
            )
        ]


@app.get("/api/export")
def export(period: str):
    r = report_data(period)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(
        [
            "商品コード",
            "商品名",
            "生産数",
            "販売数",
            "製造単価",
            "売上高",
            "販売分変動原価",
            "変動販売費",
            "貢献利益",
            "固定費・金利配賦",
            "配賦後利益",
            "期末在庫数",
        ]
    )

    def safe(s):
        return (
            "'" + s
            if isinstance(s, str) and s[:1] in ("=", "+", "-", "@", "\t", "\r")
            else s
        )

    for x in r["rows"]:
        writer.writerow(
            [
                safe(x[k])
                if r["expense_entered"]
                or k not in ("allocated_fixed", "allocated_profit")
                else ""
                for k in (
                    "code",
                    "name",
                    "produced",
                    "sold",
                    "unit_cost",
                    "sales",
                    "cost",
                    "variable_sales_total",
                    "contribution",
                    "allocated_fixed",
                    "allocated_profit",
                    "closing_qty",
                )
            ]
        )
    return Response(
        out.getvalue().encode("utf-8-sig"),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="genka-{period}.csv"'},
    )


@app.post("/api/demo")
def demo(request: Request, period: str):
    period_value(period)
    # Entire demo is fictional, never copies uploaded spreadsheets.
    with connect() as db:
        acquire_write_lock(db)
        history.check(db, period)
        history.log(db, request, period, "入力", "架空サンプル")
        if db.one("SELECT code FROM products LIMIT 1") or db.one(
            "SELECT period FROM expenses LIMIT 1"
        ):
            raise HTTPException(409, "サンプルは空のデータベースだけに投入できます")
        demo_rows = [
            ("D-001", "サンプル A", 160, 980, 920, 1400, 230, 80, 120, 70, 20, 30),
            ("D-002", "サンプル B", 90, 520, 490, 2100, 440, 180, 190, 110, 40, 60),
            ("D-003", "サンプル C", 30, 750, 710, 850, 280, 110, 140, 100, 45, 45),
            ("D-004", "サンプル D", 70, 300, 270, 3200, 820, 200, 250, 170, 90, 80),
        ]
        for (
            code,
            name,
            opening,
            produced,
            sold,
            price,
            material,
            packaging,
            labor,
            overhead,
            outsourcing,
            variable_sales,
        ) in demo_rows:
            db.execute(
                "INSERT INTO products(code,name,opening_qty) VALUES(?,?,?)",
                (code, name, opening),
            )
            db.execute(
                "INSERT INTO monthly(period,code,produced,sold,price,material,packaging,labor,overhead,outsourcing,variable_sales) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    period,
                    code,
                    produced,
                    sold,
                    price,
                    material,
                    packaging,
                    labor,
                    overhead,
                    outsourcing,
                    variable_sales,
                ),
            )
        db.execute(
            "INSERT INTO expenses(period,fixed_sga,interest) VALUES(?,?,?)",
            (period, 950000, 25000),
        )
    return {"ok": True}


@app.get("/api/advice")
def advice_status(request: Request, period: str):
    return advice.status(trend_data(period, 13), request.state.role)


@app.post("/api/advice")
def advice_generate(request: Request, prompt: advice.Prompt):
    return advice.generate(trend_data(prompt.period, 13), prompt.question, request.state.role)


@app.get("/api/latest-month")
def latest_month():
    with connect() as db:
        return db.one("SELECT MAX(period) AS period FROM monthly")
