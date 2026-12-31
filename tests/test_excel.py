import base64
from io import BytesIO
import unittest
from PIL import Image
from openpyxl import load_workbook
import test_api


def encode(book):
    out = BytesIO()
    book.save(out)
    return out.getvalue()


class ExcelTest(unittest.TestCase):
    setUp = test_api.ApiTest.setUp
    tearDown = test_api.ApiTest.tearDown
    save = test_api.ApiTest.save
    product = test_api.ApiTest.product

    def workbook(self, kind):
        r = self.client.get("/api/excel/" + kind)
        self.assertEqual(r.status_code, 200)
        return load_workbook(BytesIO(r.content))

    def test_brand_and_isolation(self):
        c = self.client
        self.save("/api/companies", dict(code="BLUE", name="青", closing=9))
        png = BytesIO()
        Image.new("RGB", (320, 160), "red").save(png, "PNG")
        logo = base64.b64encode(png.getvalue()).decode()
        self.save("/api/brand?company=BLUE", dict(color="#ae1234", logo=logo))
        self.assertEqual(c.get("/api/directory").json()["brand"]["logo"], "")
        brand = c.get("/api/directory?company=BLUE").json()["brand"]
        self.assertEqual(brand["color"], "#ae1234")
        self.assertTrue(brand["logo"].startswith("data:image/png;base64,"))
        self.save("/api/brand", dict(color="#123456", logo="bad"), 422)
        self.save("/api/brand", dict(color="not a color"), 422)
        data = encode(self.workbook("products"))
        self.assertEqual(
            c.post(
                "/api/excel/products?company=BLUE&apply=true", content=data
            ).status_code,
            409,
        )
        user = dict(
            login="reader",
            company="BLUE",
            role="viewer",
            password="example-only-password",
        )
        self.save("/api/users", user)
        auth = ("reader", user["password"])
        self.assertEqual(c.get("/api/excel/users", auth=auth).status_code, 403)
        self.assertEqual(
            c.get("/api/excel/products?company=DEFAULT", auth=auth).status_code, 403
        )
        self.assertEqual(
            c.post("/api/excel/products", content=data, auth=auth).status_code, 403
        )
        self.assertEqual(c.put("/api/brand", json=brand, auth=auth).status_code, 403)

    def test_preview_rollback_stale_and_formula(self):
        c = self.client
        url = "/api/excel/products"
        self.product("001")
        wb = self.workbook("products")
        sheet = wb.active
        self.assertEqual(sheet["A2"].value, "001")
        sheet["B2"] = "更新"
        sheet.append(["002", "追加", 8])
        data = encode(wb)
        preview = c.post(url, content=data)
        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertEqual(len(preview.json()["changes"]), 2)
        self.assertEqual(c.get("/api/products").json()[0]["name"], "製品 001")
        sheet.append(["003", "エラー", -1])
        self.assertEqual(
            c.post(url + "?apply=true", content=encode(wb)).status_code, 422
        )
        self.assertEqual(len(c.get("/api/products").json()), 1)
        sheet["C4"] = "=1+1"
        self.assertEqual(c.post(url, content=encode(wb)).status_code, 422)
        self.assertEqual(c.post(url + "?apply=true", content=data).status_code, 200)
        self.assertEqual(c.post(url + "?apply=true", content=data).status_code, 409)
        self.assertEqual(c.get("/api/products").json()[0]["name"], "更新")

    def test_roundtrip(self):
        self.product()
        c = self.client
        for kind, row in [
            ("companies", ["OTHER", "別会社", 9, None, "有効"]),
            ("segments", ["FOOD", "食品", "2020-01-01", None, "有効"]),
            ("monthly", ["2025-03", "A", 100, 20, 300, 1, 2, 3, 4, 5, 6]),
            ("expenses", ["2025-03", 500, 10]),
            ("inventory-adjustments", ["2025-03", "A", 1, "棚卸"]),
        ]:
            book = self.workbook(kind)
            book.active.append(row)
            url = "/api/excel/" + kind
            result = c.post(url + "?apply=true", content=encode(book))
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(
                c.post(url, content=encode(self.workbook(kind))).json(), {"changes": []}
            )
        book = self.workbook("assignments")
        book.active["B2"] = "FOOD"
        self.assertEqual(
            c.post(
                "/api/excel/assignments?apply=true", content=encode(book)
            ).status_code,
            200,
        )
        self.assertEqual(c.post("/api/verify?period=2025-03").status_code, 200)
        book = self.workbook("expenses")
        book.active["B2"] = 99
        self.assertEqual(
            c.post("/api/excel/expenses?apply=true", content=encode(book)).status_code,
            409,
        )

    def test_users_and_duplicate_keys(self):
        c = self.client
        self.save(
            "/api/users",
            dict(
                login="staff",
                password="fixture-only-pass",
                company="DEFAULT",
                role="viewer",
            ),
        )
        wb = self.workbook("users")
        self.assertEqual(wb.active.max_column, 4)
        wb.active["C2"] = "入力者"
        self.assertEqual(
            c.post("/api/excel/users?apply=true", content=encode(wb)).status_code, 200
        )
        self.assertEqual(
            c.get("/api/directory", auth=("staff", "fixture-only-pass")).json()["role"],
            "editor",
        )
        wb = self.workbook("products")
        wb.active.append(["P1", "試験", 1])
        wb.active.append(["P1", "重複", 2])
        self.assertEqual(
            c.post("/api/excel/products?apply=true", content=encode(wb)).status_code,
            422,
        )
        self.assertEqual(c.get("/api/products").json(), [])

    def test_batch_stock_is_order_independent(self):
        self.product(opening=0)
        for kind, rows, edits in [
            (
                "monthly",
                [
                    ["2025-01", "A", 100, 0, *([1] * 7)],
                    ["2025-02", "A", 0, 100, *([1] * 7)],
                ],
                {"C2": 50, "D3": 50},
            ),
            (
                "inventory-adjustments",
                [["2025-03", "A", 100, "訂正"], ["2025-04", "A", -100, "訂正"]],
                {"C2": 50, "C3": -50},
            ),
        ]:
            url = "/api/excel/" + kind
            wb = self.workbook(kind)
            for row in rows:
                wb.active.append(row)
            self.assertEqual(
                self.client.post(url + "?apply=true", content=encode(wb)).status_code,
                200,
            )
            wb = self.workbook(kind)
            wb.active["C2"] = 50
            self.assertEqual(
                self.client.post(url + "?apply=true", content=encode(wb)).status_code,
                409,
            )
            for key, value in edits.items():
                wb.active[key] = value
            for suffix in ["", "?apply=true"]:
                r = self.client.post(url + suffix, content=encode(wb))
                self.assertEqual(r.status_code, 200, r.text)
