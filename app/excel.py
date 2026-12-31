"""One Excel sheet per entity, bound to the exported company and revision."""

from datetime import date
from io import BytesIO
from zipfile import ZipFile
import hashlib, json
from fastapi import APIRouter, Request, HTTPException, Response, Depends
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from pydantic import ValidationError
from . import directory
from .db import connect, tenant
from .history import lock
from .calculations import inventory_check

router = APIRouter(prefix="/api/excel")
# database table, key length, columns in workbook order
TABLES = {
    "companies": (
        "companies",
        1,
        "code name closing founded active",
        "会社コード 会社名 決算月 創業日 有効",
    ),
    "users": (
        "accounts",
        1,
        "login company role active",
        "ログイン名 所属会社 権限 有効",
    ),
    "products": ("products", 1, "code name opening_qty", "商品コード 商品名 初期在庫"),
    "segments": (
        "segments",
        1,
        "code name starts ends active",
        "事業コード 事業名 適用開始 適用終了 有効",
    ),
    "assignments": ("assignments", 1, "product segment", "商品コード 事業コード"),
    "monthly": (
        "monthly",
        2,
        "period code produced sold price material packaging labor overhead outsourcing variable_sales",
        "年月 商品コード 生産数 販売数 販売単価 材料費 包装費 労務費 製造経費 外注費 変動販売費",
    ),
    "expenses": (
        "expenses",
        1,
        "period fixed_sga interest",
        "年月 固定販売管理費 支払金利",
    ),
    "inventory-adjustments": (
        "inventory_adjustments",
        2,
        "period code delta reason",
        "年月 商品コード 増減数 理由",
    ),
}
GLOBAL = {"companies", "users"}
ROLES = {"viewer": "閲覧者", "editor": "入力者", "reviewer": "検証者"}


def access(kind, request):
    if kind not in TABLES:
        raise HTTPException(404)
    if kind in GLOBAL:
        directory.admin(request)


def snapshot(db, kind):
    table, n, keys, _ = TABLES[kind]
    columns = keys.split()
    rows = db.all(
        f"SELECT {','.join(columns)} FROM {table} ORDER BY {','.join(columns[:n])}"
    )
    if kind == "assignments":
        rows = db.all(
            "SELECT p.code AS product,a.segment FROM products p LEFT JOIN assignments a ON p.code=a.product ORDER BY p.code"
        )
    for r in rows:
        if "active" in r:
            r["active"] = bool(r["active"])
    stamp = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
    return rows, ["GenkaFlow-1", kind, tenant.get(), stamp]


@router.get("/{kind}")
def export(kind: str, request: Request):
    access(kind, request)
    with connect(kind in GLOBAL) as db:
        rows, meta = snapshot(db, kind)
    _, _, keys, headers = TABLES[kind]
    book = Workbook()
    sheet = book.active
    sheet.title = "編集"
    sheet.append(headers.split())
    for i, c in enumerate(sheet[1], 1):
        c.fill = PatternFill("solid", fgColor="18496F")
        c.font = Font(color="FFFFFF", bold=True)
        sheet.column_dimensions[get_column_letter(i)].width = (
            26 if keys.split()[i - 1] in ("name", "reason") else 18
        )
    for index, r in enumerate(rows, 2):
        if "role" in r:
            r["role"] = ROLES[r["role"]]
        if "active" in r:
            r["active"] = "有効" if r["active"] else "無効"
        sheet.append([r[k] for k in keys.split()])
        for cell in sheet[index]:
            if isinstance(cell.value, str):
                cell.data_type = "s"
                cell.number_format = "@"
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    info = book.create_sheet("管理情報")
    info.append(meta)
    info.sheet_state = "hidden"
    out = BytesIO()
    book.save(out)
    return Response(
        out.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{tenant.get()}-{kind}.xlsx"'
        },
    )


async def upload(request: Request):
    buf = BytesIO()
    async for chunk in request.stream():
        if buf.tell() + len(chunk) > 4 * 1024**2:
            raise HTTPException(413, "4MB以内のExcelを選択してください")
        buf.write(chunk)
    return buf


def read_file(kind, buf):
    try:
        with ZipFile(buf) as z:
            if (
                len(z.filelist) > 100
                or sum(i.file_size for i in z.filelist) > 16 * 1024**2
            ):
                raise HTTPException(413, "展開後のファイルが大きすぎます")
        wb = load_workbook(buf, read_only=True, keep_links=False)
        try:
            if set(wb.sheetnames) != {"編集", "管理情報"}:
                raise ValueError()
            meta = list(
                next(wb["管理情報"].iter_rows(max_row=1, max_col=4, values_only=True))
            )
            sheet = wb["編集"]
            sheet.reset_dimensions()
            keys = TABLES[kind][2].split()
            it = sheet.iter_rows()
            if [c.value for c in next(it)] != TABLES[kind][3].split():
                raise ValueError()
            rows = []
            for i, row in enumerate(it, 2):
                if i > 10001:
                    raise HTTPException(413, "1万行以内で取り込んでください")
                if all(c.value is None for c in row):
                    continue
                if any(c.data_type in ("f", "e") for c in row) or any(
                    c.value is not None for c in row[len(keys) :]
                ):
                    raise HTTPException(
                        422, f"{i}行目：数式・エラー・余分な列は使用できません"
                    )
                data = {
                    k: row[j].value if j < len(row) else None
                    for j, k in enumerate(keys)
                }
                for k, v in data.items():
                    if isinstance(v, date):
                        data[k] = v.strftime("%Y-%m" if k == "period" else "%Y-%m-%d")
                    elif k == "active":
                        if v not in ("有効", "無効"):
                            raise HTTPException(
                                422, f"{i}行目：有効または無効を指定してください"
                            )
                        data[k] = v == "有効"
                    elif k == "role":
                        data[k] = {v: k for k, v in ROLES.items()}.get(v, v)
                    elif k in (
                        "code",
                        "login",
                        "company",
                        "product",
                        "segment",
                    ) and isinstance(v, int):
                        data[k] = str(v)
                rows.append((i, data))
            return meta, rows
        finally:
            wb.close()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            422, "この一覧から出力したExcelを使用し、見出しとシートを維持してください"
        ) from e


def write(db, request, kind, data, old, apply):
    from . import main

    if kind == "products":
        p = main.Product(**data)
        main.write_product(db, p.code, p)
    elif kind == "companies":
        directory.write_company(db, directory.Company(**data), provision=apply)
    elif kind == "segments":
        directory.write_segment(db, directory.Segment(**data))
    elif kind == "assignments":
        directory.write_assign(db, data["product"], data["segment"])
    elif kind == "users":
        a = directory.Account(**data)
        if not old or old["company"] != a.company:
            raise HTTPException(
                422, "ユーザー登録・所属変更はパスワード付きで画面から行ってください"
            )
        db.execute(
            "UPDATE accounts SET role=?,active=? WHERE login=? AND company=?",
            (a.role, a.active, a.login, a.company),
        )
    elif kind == "monthly":
        r = main.PeriodRecord(**data)
        main.write_monthly(db, request, r.period, r.code, r)
    elif kind == "expenses":
        r = main.Expense(**data)
        main.write_expense(db, request, r.period, r)
    else:
        period, code = data["period"], data["code"]
        if not isinstance(period, str) or not isinstance(code, str):
            raise HTTPException(422, "年月と商品コードが必要です")
        main.write_inventory_adjustment(
            db,
            request,
            period,
            code,
            main.InventoryAdjustment(delta=data["delta"], reason=data["reason"]),
        )


@router.post("/{kind}")
def import_file(
    kind: str, request: Request, apply: bool = False, buf: BytesIO = Depends(upload)
):
    access(kind, request)
    meta, rows = read_file(kind, buf)
    _, n, keys, labels = TABLES[kind]

    def key(row):
        return tuple(row[k] for k in keys.split()[:n])

    with connect(kind in GLOBAL) as db:
        lock(db)
        current, expected = snapshot(db, kind)
        if meta != expected:
            raise HTTPException(
                409,
                "会社・一覧の違い、または出力後の変更があります。再出力してください",
            )
        old = {key(r): r for r in current}
        seen = set()
        changes = []
        inventory_codes = set()
        for i, data in rows:
            identity = key(data)
            if (
                any(not isinstance(v, str) or not v or v != v.strip() for v in identity)
                or identity in seen
            ):
                raise HTTPException(422, f"{i}行目：キーが空欄・不正・重複です")
            seen.add(identity)
            prior = old.get(identity)
            if data == prior:
                continue
            try:
                write(db, request, kind, data, prior, apply)
            except ValidationError as e:
                field = e.errors()[0]["loc"][0]
                label = dict(zip(keys.split(), labels.split())).get(field, field)
                raise HTTPException(422, f"{i}行目：{label}の値を確認してください")
            except HTTPException as e:
                raise HTTPException(e.status_code, f"{i}行目：{e.detail}")
            if kind in ("monthly", "inventory-adjustments"):
                inventory_codes.add(data["code"])
            changes.append(
                {
                    "row": i,
                    "key": " / ".join(identity),
                    "new": prior is None,
                    "fields": [
                        f"{label}：{(prior or {}).get(k, '—')} → {data[k]}"
                        for k, label in zip(keys.split(), labels.split())
                        if (prior or {}).get(k) != data[k]
                    ],
                }
            )
        # Check the final timeline: Excel rows can arrive in any order.
        for code in sorted(inventory_codes):
            wrong = inventory_check(db, code)
            if wrong:
                raise HTTPException(
                    409, f"商品 {code}：{wrong}の在庫がマイナスになります"
                )
        if not apply:
            db.conn.rollback()
    return {"changes": changes}
