import json
from fastapi import APIRouter, Request, HTTPException, Body
from pydantic import BaseModel, Field
from typing import Literal
from .db import connect, tenant
from .calculations import history, period_sequence, factors
from .directory import admin

router = APIRouter(prefix="/api")


def closing():
    with connect(True) as db:
        return db.one("SELECT closing FROM companies WHERE code=?", (tenant.get(),))[
            "closing"
        ]


def lock(db):
    db.execute("SELECT pg_advisory_xact_lock(7041201)" if db.pg else "BEGIN IMMEDIATE")


def log(db, request, period, action, data):
    db.execute(
        "INSERT INTO journal(seq,period,action,actor,detail) SELECT COALESCE(MAX(seq),0)+1,?,?,?,? FROM journal",
        (
            period,
            action,
            request.state.login,
            json.dumps(data, ensure_ascii=False, default=str),
        ),
    )


def state(db, p):
    return db.one(
        "SELECT action FROM journal WHERE period=? ORDER BY seq DESC LIMIT 1", (p,)
    )


def check(db, p, months=1, replace=False):
    span = set(period_sequence(p, months))
    for a in db.all("SELECT period,months FROM actuals"):
        if replace and (a["period"], a["months"]) == (p, months):
            continue
        if span.intersection(period_sequence(a["period"], a["months"])):
            raise HTTPException(409, "全社実績と期間が重複します")
    if state(db, p) == {"action": "確定"}:
        raise HTTPException(409, "確定済みです")


class Actual(BaseModel):
    period: str = Field(pattern=r"^[12][0-9]{3}-(0[1-9]|1[0-2])$")
    months: Literal[1, 3, 12]
    sales: int = Field(ge=0, le=10**14)
    variable: int = Field(ge=0, le=10**14)
    fixed: int = Field(ge=0, le=10**14)
    unit: Literal[1, 1000, 10000]
    source: str = Field(min_length=1, max_length=200, pattern=r"\S")


@router.put("/actuals")
def actual(a: Actual, request: Request):
    with connect() as db:
        lock(db)
        if (int(a.period[-2:]) - closing()) % a.months:
            raise HTTPException(422, "決算月に沿った期末月を指定してください")
        check(db, a.period, a.months, True)
        span = period_sequence(a.period, a.months)
        if db.one(
            "SELECT period FROM monthly WHERE period BETWEEN ? AND ? UNION SELECT period FROM expenses WHERE period BETWEEN ? AND ?",
            (span[0], a.period) * 2,
        ):
            raise HTTPException(409, "既存月次と重複します")
        db.execute(
            """INSERT INTO actuals VALUES(?,?,?,?,?,?) ON CONFLICT(period) DO UPDATE SET
        sales=excluded.sales,variable=excluded.variable,fixed=excluded.fixed,source=excluded.source""",
            (
                a.period,
                a.months,
                a.sales * a.unit,
                a.variable * a.unit,
                a.fixed * a.unit,
                a.source,
            ),
        )
        log(db, request, a.period, "入力", a.model_dump())
    return a


class Policy(BaseModel):
    solo: bool
    warning: int = Field(ge=1, le=1000)


@router.put("/policy")
def policy(a: Policy, request: Request):
    admin(request)
    with connect() as db:
        lock(db)
        db.execute("UPDATE policy SET solo=?,warning=?", (a.solo, a.warning))
        log(db, request, "", "設定", a.model_dump())
    return a


@router.post("/verify")
def verify(
    period: str, request: Request, reason: str = Body("", embed=True, max_length=600)
):
    if request.state.role not in ("admin", "reviewer"):
        raise HTTPException(403, "検証権限が必要です")
    with connect() as db:
        lock(db)
        rows = db.all("SELECT * FROM monthly WHERE period=?", (period,))
        expenses = db.one("SELECT * FROM expenses WHERE period=?", (period,))
        actual = db.one("SELECT * FROM actuals WHERE period=?", (period,))
        if not actual and not (rows and expenses):
            raise HTTPException(409, "実績・費用が未入力です")
        if state(db, period) == {"action": "確定"}:
            if request.state.role != "admin" or not reason.strip():
                raise HTTPException(403, "解除には管理者と理由が必要です")
            log(db, request, period, "再確認待ち", reason)
        else:
            if not db.one("SELECT solo FROM policy")["solo"] and db.one(
                "SELECT actor FROM journal WHERE period=? AND action='入力' AND actor=?",
                (period, request.state.login),
            ):
                raise HTTPException(403, "別の検証者が必要です")
            log(
                db,
                request,
                period,
                "確定",
                dict(rows=rows, expenses=expenses, actual=actual),
            )
    return {"ok": True}


@router.get("/history")
def report():
    with connect() as db:
        db.execute(
            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
            if db.pg
            else "BEGIN"
        )
        policy = db.one("SELECT * FROM policy")
        result = history(
            db.all(
                "SELECT m.*,e.fixed_sga FROM monthly m LEFT JOIN expenses e ON e.period=m.period"
            ),
            db.all("SELECT * FROM actuals"),
            closing(),
            policy["warning"],
        )
        return dict(
            **result,
            correspondence=db.all("SELECT * FROM correspondence"),
            drivers=factors(
                db.all("""SELECT m.*,a.name,CASE WHEN c.previous IS NULL THEN a.segment ELSE c.current_code END AS mapped
            FROM monthly m LEFT JOIN attribution a ON a.code=m.code AND a.period=m.period
            LEFT JOIN correspondence c ON a.segment=c.previous ORDER BY m.period,m.code""")
            ),
            policy=policy,
            journal=db.all("SELECT * FROM journal ORDER BY seq DESC"),
        )


class Allocation(BaseModel):
    period: str
    basis: Literal["sales", "sold"]
    direct: dict[str, int]


@router.post("/allocation")
def allocate(a: Allocation):
    from .calculations import allocation

    with connect() as db:
        rows = db.all(
            "SELECT m.*,a.segment FROM monthly m LEFT JOIN assignments a ON m.code=a.product WHERE period=? ORDER BY code",
            (a.period,),
        )
        e = db.one("SELECT fixed_sga FROM expenses WHERE period=?", (a.period,))
        if not rows or not e or any(v < 0 for v in a.direct.values()):
            raise HTTPException(422, "月次データ・固有費を確認してください")
        try:
            return allocation(rows, e["fixed_sga"], a.direct, a.basis)
        except ValueError as error:
            raise HTTPException(422, str(error))


def capture(db, period, code):
    db.execute(
        """INSERT INTO attribution(period,code,segment,name)
        SELECT ?,p.code,s.code,s.name FROM products p LEFT JOIN assignments a ON p.code=a.product
        LEFT JOIN segments s ON a.segment=s.code AND s.active
        AND (s.starts IS NULL OR substr(s.starts,1,7)<=?)
        AND (s.ends IS NULL OR substr(s.ends,1,7)>=?)
        WHERE p.code=? ON CONFLICT(period,code) DO NOTHING""",
        (period, period, period, code),
    )


@router.put("/correspondence/{previous}")
def remap(previous: str, request: Request, target: str = ""):
    admin(request)
    with connect() as db:
        lock(db)
        if not db.one("SELECT code FROM segments WHERE code=?", (previous,)) or (
            target
            and not db.one(
                "SELECT code FROM segments WHERE code=? AND active", (target,)
            )
        ):
            raise HTTPException(422, "事業コードを確認してください")
        db.execute(
            "INSERT INTO correspondence VALUES(?,?) ON CONFLICT(previous) DO UPDATE SET current_code=excluded.current_code",
            (previous, target or None),
        )
        log(db, request, "", "再編対応", dict(previous=previous, target=target))
    return {"ok": True}
