import hashlib, os, secrets
from typing import Literal, Annotated
from datetime import date
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, ConfigDict
from .db import connect, tenant, setup_company

router = APIRouter(prefix="/api")
Code = Annotated[str, Field(pattern=r"^[A-Z0-9_]{1,32}$")]


def digest(password, salt):
    return (
        salt
        + ":"
        + hashlib.scrypt(
            password.encode(), salt=salt.encode(), n=2**15, r=8, p=3, maxmem=67108864
        ).hex()
    )


def identity(user, password, selected):
    if user == os.getenv("GENKA_USER", "admin"):
        if not secrets.compare_digest(
            password.encode(), os.getenv("GENKA_PASSWORD", "").encode()
        ):
            return
        allow_blank_admin = os.getenv("GENKA_ALLOW_BLANK_ADMIN") == "1"
        role = "admin" if password or allow_blank_admin else "editor"
        company = selected or "DEFAULT"
        if role == "editor" and company != "DEFAULT":
            return False
    else:
        with connect(True) as db:
            row = db.one("SELECT * FROM accounts WHERE login=? AND active", (user,))
        if not row or not secrets.compare_digest(
            row["digest"], digest(password, row["digest"].split(":")[0])
        ):
            return
        company, role = row["company"], row["role"]
        if selected and selected != company:
            return False
    with connect(True) as db:
        if not db.one("SELECT code FROM companies WHERE code=? AND active", (company,)):
            return False
    return company, role


class Master(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    code: Code
    name: str = Field(min_length=1, max_length=100)
    active: bool = True


class Company(Master):
    closing: int = Field(ge=1, le=12)
    founded: date | None = None


class Segment(Master):
    starts: date | None = None
    ends: date | None = None


class Account(BaseModel):
    login: str = Field(pattern=r"^[a-zA-Z0-9_.-]{1,64}$")
    company: Code
    role: Literal["editor", "viewer", "reviewer"]
    active: bool = True
    password: str = Field(default="", max_length=256)


def admin(request):
    if request.state.role != "admin":
        raise HTTPException(403, "管理者のみ")


@router.get("/directory")
def directory(request: Request):
    privileged = request.state.role == "admin"
    with connect(True) as db:
        companies = (
            db.all("SELECT * FROM companies ORDER BY code")
            if privileged
            else db.all("SELECT * FROM companies WHERE code=?", (tenant.get(),))
        )
        users = (
            db.all("SELECT login,company,role,active FROM accounts ORDER BY login")
            if privileged
            else []
        )
    with connect() as db:
        return dict(
            role=request.state.role,
            login=request.state.login,
            current=tenant.get(),
            brand=db.one("SELECT color,logo FROM brand WHERE id=1")
            or {"color": "#155ac4", "logo": ""},
            companies=companies,
            users=users,
            segments=db.all("SELECT * FROM segments ORDER BY code"),
            assignments=db.all("SELECT * FROM assignments"),
        )


@router.put("/companies")
def company(request: Request, c: Company):
    admin(request)
    with connect(True) as db:
        from .history import lock

        lock(db)
        write_company(db, c)
    return c


def write_company(db, c, provision=True):
    if c.code == "DEFAULT" and not c.active:
        raise HTTPException(409, "既存会社は無効化できません")
    old = db.one("SELECT closing FROM companies WHERE code=?", (c.code,))
    if old and old["closing"] != c.closing:
        from .db import tenant as current

        token = current.set(c.code)
        try:
            with connect() as local:
                if local.one("SELECT period FROM actuals LIMIT 1") or local.one(
                    "SELECT period FROM monthly LIMIT 1"
                ):
                    raise HTTPException(
                        409, "実績登録後の決算月変更には期間移行が必要です"
                    )
        finally:
            current.reset(token)
    db.execute(
        """INSERT INTO companies VALUES(?,?,?,?,?) ON CONFLICT(code) DO UPDATE SET
    name=excluded.name,closing=excluded.closing,founded=excluded.founded,active=excluded.active""",
        (
            c.code,
            c.name,
            c.closing,
            str(c.founded) if c.founded else None,
            c.active,
        ),
    )
    if provision:
        setup_company(db, c.code)


@router.put("/users")
def account(request: Request, a: Account):
    admin(request)
    if a.login == os.getenv("GENKA_USER", "admin"):
        raise HTTPException(409, "予約名")
    with connect(True) as db:
        old = db.one("SELECT * FROM accounts WHERE login=?", (a.login,))
        if not db.one("SELECT code FROM companies WHERE code=?", (a.company,)):
            raise HTTPException(422, "会社未登録")
        if a.password or not old or a.company != old["company"]:
            if len(a.password) < 12:
                raise HTTPException(
                    422, "登録・所属変更時は12文字以上のパスワードが必要です"
                )
            hashed = digest(a.password, secrets.token_hex(16))
        else:
            hashed = old["digest"]
        db.execute(
            """INSERT INTO accounts VALUES(?,?,?,?,?) ON CONFLICT(login) DO UPDATE SET
        company=excluded.company,role=excluded.role,active=excluded.active,digest=excluded.digest""",
            (a.login, a.company, a.role, a.active, hashed),
        )
    return {"ok": True}


@router.put("/segments")
def segment(s: Segment):
    with connect() as db:
        from .history import lock

        lock(db)
        write_segment(db, s)
    return s


def write_segment(db, s):
    if s.starts and s.ends and s.ends < s.starts:
        raise HTTPException(422, "適用期間が逆です")
    db.execute(
        """INSERT INTO segments VALUES(?,?,?,?,?) ON CONFLICT(code) DO UPDATE SET
    name=excluded.name,starts=excluded.starts,ends=excluded.ends,active=excluded.active""",
        (
            s.code,
            s.name,
            s.starts and str(s.starts),
            s.ends and str(s.ends),
            s.active,
        ),
    )


@router.put("/assign/{product}/{segment}")
def assign(product: str, segment: Code):
    with connect() as db:
        from .history import lock

        lock(db)
        write_assign(db, product, segment)
    return {"ok": True}


def write_assign(db, product, segment):
    if not db.one(
        "SELECT code FROM segments WHERE code=? AND active", (segment,)
    ) or not db.one("SELECT code FROM products WHERE code=?", (product,)):
        raise HTTPException(404, "商品または有効な事業がありません")
    db.execute(
        "INSERT INTO assignments VALUES(?,?) ON CONFLICT(product) DO UPDATE SET segment=excluded.segment",
        (product, segment),
    )


class Brand(BaseModel):
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    logo: str = Field(default="", max_length=1500000)


@router.put("/brand")
def set_brand(request: Request, b: Brand):
    import base64, io
    from PIL import Image

    admin(request)
    logo = ""
    if b.logo:
        try:
            raw = base64.b64decode(b.logo.split(",", 1)[-1], validate=True)
            with Image.open(io.BytesIO(raw), formats=["PNG", "JPEG"]) as im:
                if im.width * im.height > 8000000:
                    raise ValueError()
                im.thumbnail((288, 96))
                out = io.BytesIO()
                im.convert("RGBA").save(out, "PNG")
                logo = (
                    "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()
                )
        except (ValueError, OSError, Image.DecompressionBombError, SyntaxError):
            raise HTTPException(422, "PNG・JPEG（800万画素以内）を指定してください")
    with connect() as db:
        db.execute(
            """INSERT INTO brand VALUES(1,?,?) ON CONFLICT(id)
        DO UPDATE SET color=excluded.color,logo=excluded.logo""",
            (b.color, logo),
        )
    return {"ok": True}
