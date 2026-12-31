import unittest
import test_api
from app.calculations import history


class History(unittest.TestCase):
    save=test_api.ApiTest.save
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
        self.assertEqual(c.post(url + "&reason=fix").status_code, 200)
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
        c=self.client
        for key in ("A","B"):
            c.put("/api/segments",json=dict(code=key,name=key))
        test_api.ApiTest.product(self)
        for m,key in enumerate(["A","B"],1):
            self.assertEqual(c.put("/api/assign/A/"+key).status_code,200)
            test_api.ApiTest.period(self,p="2025-0"+str(m),sold=70+m)
        self.assertIsNone(c.get("/api/history").json()["drivers"][0]["mapped"])
        self.assertEqual(c.put("/api/correspondence/A?target=B").status_code,200)
        row=c.get("/api/history").json()["drivers"][0]
        self.assertEqual((row["mapped"],row["sales"],row["margin"]),("B",1000,550))
