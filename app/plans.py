import json
from fastapi import APIRouter, Request, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from typing import Annotated
from .db import connect
from .history import lock
from .calculations import forecast

router = APIRouter(prefix="/api")
Money = Annotated[int, Field(ge=0, le=10**12)]
Horizon = Annotated[int, Field(ge=1, le=30)]


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)
    source: str = Field(min_length=1, max_length=500)
    start: int = Field(ge=1900, le=2900)
    years: Horizon = 10
    quantity: int = Field(ge=0, le=10**7)
    price: Money
    material: Money
    payroll: Money
    maintenance: Money
    other: Money
    repayment: Money
    cash: Money
    reserve: Money
    capital: Money
    budget: Money
    research: Money
    duration: Horizon
    launch: Horizon
    growth: int = Field(ge=-100, le=50)
    low: int = Field(ge=-100, le=500)
    base: int = Field(ge=-100, le=500)
    high: int = Field(ge=-100, le=500)


@router.post("/plans")
def save(a: Plan, request: Request):
    if not a.low <= a.base <= a.high or a.duration > a.years:
        raise HTTPException(422, "数量効果の順序・研究期間を確認してください")
    results = forecast(a)
    if any(
        abs(v) > 2**53 - 1
        for s in results.values()
        for r in s["years"]
        for v in r.values()
    ):
        raise HTTPException(422, "試算額が表示上限を超えました")
    with connect() as db:
        lock(db)
        db.execute(
            "INSERT INTO plans(id,author,inputs,projection) SELECT COALESCE(MAX(id),0)+1,?,?,? FROM plans",
            (
                request.state.login,
                a.model_dump_json(),
                json.dumps(results, ensure_ascii=False),
            ),
        )
    return results


@router.get("/plans")
def plans():
    with connect() as db:
        return [
            dict(
                r,
                inputs=json.loads(r["inputs"]),
                projection=json.loads(r["projection"]),
            )
            for r in db.all("SELECT * FROM plans ORDER BY id DESC")
        ]
