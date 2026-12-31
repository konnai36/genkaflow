import unittest
import test_api
from app.calculations import history


class History(unittest.TestCase):
    save = test_api.ApiTest.save
    setUp = test_api.ApiTest.setUp
    tearDown = test_api.ApiTest.tearDown

    def test_closing(self):
        facts = [
            dict(
                period="2024-0" + str(i),
                months=1,
                sales=i * 100,
                variable=50,
                fixed=25,
                source="例",
            )
            for i in (4, 5, 6)
        ]
        rows = history([], facts, 3, 20)
        q = rows["series"][1]
        self.assertEqual((q["year"], q["break_even"]), (2025, 83))
        self.assertNotIn("sales", rows["series"][0])
        self.assertTrue(rows["monthly"][1]["warning"])

    def test_review(self):
        c = self.client
        data = dict(
            period="2024-03",
            months=12,
            sales=10,
            variable=6,
            fixed=1,
            source="合計",
            unit=1000,
        )
        self.assertEqual(c.put("/api/actuals", json=data).status_code, 200)
        self.assertEqual(c.get("/api/history").json()["series"][0]["sales"], 10000)
        self.assertEqual(
            c.put("/api/actuals", json=dict(data, months=1)).status_code, 409
        )
        url = "/api/verify?period=2024-03"
        self.assertEqual(c.post(url).status_code, 200)
        self.assertEqual(c.put("/api/actuals", json=data).status_code, 409)
        self.assertEqual(c.post(url).status_code, 403)
        self.assertEqual(c.post(url, json={"reason": "fix"}).status_code, 200)
        self.assertEqual(c.put("/api/actuals", json=data).status_code, 200)

    def test_allocation(self):
        from app.calculations import allocation, COST_FIELDS

        rows = [
            dict(
                segment=k,
                sold=1,
                price=100,
                variable_sales=10,
                **dict.fromkeys(COST_FIELDS, 0),
            )
            for k in "AB"
        ]
        result = allocation(rows, 51, {"A": 10}, "sales")
        self.assertEqual(sum(r["after"] for r in result), 129)

    def test_reorganization(self):
        c = self.client
        for key in ("A", "B"):
            c.put("/api/segments", json=dict(code=key, name=key))
        test_api.ApiTest.product(self)
        for m, key in enumerate(["A", "B"], 1):
            self.assertEqual(c.put("/api/assign/A/" + key).status_code, 200)
            test_api.ApiTest.period(self, p="2025-0" + str(m), sold=70 + m)
        self.assertIsNone(c.get("/api/history").json()["drivers"][0]["mapped"])
        self.assertEqual(c.put("/api/correspondence/A?target=B").status_code, 200)
        row = c.get("/api/history").json()["drivers"][0]
        self.assertEqual((row["mapped"], row["sales"], row["margin"]), ("B", 1000, 550))

    def test_separate_verifier(self):
        c = self.client
        self.assertEqual(
            c.put("/api/policy", json=dict(solo=False, warning=15)).status_code, 200
        )
        test_api.ApiTest.product(self)
        test_api.ApiTest.period(self)
        expense = dict(period="2026-12", fixed_sga=1000, interest=0)
        c.put("/api/expenses/2026-12", json=expense)
        url = "/api/verify?period=2026-12"
        self.assertEqual(c.post(url).status_code, 403)
        user = dict(
            login="verify",
            password="sample-only-test",
            role="reviewer",
            company="DEFAULT",
        )
        self.assertEqual(c.put("/api/users", json=user).status_code, 200)
        auth = ("verify", user["password"])
        self.assertEqual(c.post(url, auth=auth).status_code, 200)
        self.assertEqual(
            c.post(url, auth=auth, json={"reason": "test"}).status_code, 403
        )
        self.assertEqual(c.put("/api/expenses/2026-12", json=expense).status_code, 409)
        test_api.ApiTest.period(self, expected=409)
        self.assertEqual(c.post(url, json={"reason": "訂正"}).status_code, 200)
        test_api.ApiTest.period(self, sold=70)
        self.assertEqual(c.post(url, auth=auth).status_code, 200)
        log = c.get("/api/history").json()["journal"]
        self.assertEqual([r["action"] for r in log[:3]], ["確定", "入力", "再確認待ち"])

    def test_legacy_correction_does_not_infer_segment(self):
        from app.db import connect

        test_api.ApiTest.product(self)
        with connect() as db:
            for p in ("2023-01", "2023-02"):
                db.execute(
                    "INSERT INTO monthly VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (p, "A", 10, 9, 700, 10, 5, 20, 5, 0, 0),
                )
        c = self.client
        self.assertEqual(
            c.put("/api/segments", json=dict(code="NOW", name="現行")).status_code, 200
        )
        self.assertEqual(c.put("/api/assign/A/NOW").status_code, 200)
        for p in ("2023-01", "2023-02"):
            test_api.ApiTest.period(self, p=p)
        row = c.get("/api/history").json()["drivers"][0]
        self.assertIsNone(row["mapped"])
        self.assertIsNone(row["segment"])
