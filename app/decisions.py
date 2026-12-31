import json
from datetime import date
from typing import Annotated, Literal
from fastapi import APIRouter, Request, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from .db import connect
from .history import lock

router = APIRouter(prefix="/api")
Note = Annotated[str, Field(min_length=1, max_length=600)]


class Review(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    plan: int
    next_review: date
    criteria: Note
    technology: Note
    market: Note
    risk: Note
    beneficiary: Note
    value: Note
    evidence: Note
    resource: Note
    reuse: Note
    action: Literal["検討", "継続", "縮小", "中断", "撤退", "転用"]
    reason: Note
    outcome: str = Field(max_length=600, default="")
    lesson: str = Field(max_length=600, default="")
    adoption: Literal["保留", "採用", "不採用"] = "保留"
    reference: int | None = None


def records(db):
    return [
        dict(row, record=json.loads(row["record"]))
        for row in db.all("SELECT * FROM decisions ORDER BY id DESC")
    ]


@router.get("/decisions")
def list_records():
    with connect() as db:
        return records(db)


def suggest(db, plan):
    # Case-based retrieval. Normalize features to avoid ranking by company size alone.
    import math

    models = db.all("SELECT id,inputs,projection FROM plans")

    def features(row):
        a = json.loads(row["inputs"])
        s = json.loads(row["projection"])["標準"]
        scale = max(1, a["budget"])
        return (
            a["capital"] / scale,
            a["research"] * a["duration"] / scale,
            a["launch"] / a["years"],
            a["base"] / 100,
            int(s["short"]),
        )

    vectors = {m["id"]: features(m) for m in models}
    if plan not in vectors:
        raise HTTPException(404, "予測がありません")
    candidates = [
        (math.dist(vectors[plan], vectors[r["plan"]]), r)
        for r in records(db)
        if r["plan"] != plan and r["record"]["lesson"] and r["record"]["outcome"]
    ]
    if not candidates:
        return None
    distance, row = min(candidates, key=lambda pair: pair[0])
    r = row["record"]
    return dict(
        id=row["id"],
        distance=round(distance, 3),
        text=f"過去の結果「{r['outcome']}」と教訓「{r['lesson']}」を検証し、{r['resource']} の転用案「{r['reuse']}」が今回の顧客にも適用できるか確認してください。",
    )


@router.get("/suggest")
def suggestion(plan: int):
    with connect() as db:
        return suggest(db, plan)


@router.post("/decisions")
def decide(a: Review, request: Request):
    with connect() as db:
        lock(db)
        tip = suggest(db, a.plan)
        if a.reference != (tip and tip["id"]) or (not tip and a.adoption != "保留"):
            raise HTTPException(409, "提案の有無と参照先を再確認してください")
        record = a.model_dump(mode="json")
        record["suggestion"] = tip
        db.execute(
            "INSERT INTO decisions(id,plan,author,record) SELECT COALESCE(MAX(id),0)+1,?,?,? FROM decisions",
            (a.plan, request.state.login, json.dumps(record, ensure_ascii=False)),
        )
    return record
