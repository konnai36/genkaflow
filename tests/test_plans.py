import unittest, test_api


class Plans(unittest.TestCase):
    setUp = test_api.ApiTest.setUp
    tearDown = test_api.ApiTest.tearDown

    def test_forecast(self):
        a = dict(
            name="架空",
            source="仮定",
            start=2026,
            quantity=100,
            price=10,
            material=5,
            payroll=100,
            maintenance=50,
            other=50,
            repayment=200,
            cash=100,
            reserve=50,
            capital=80,
            budget=100,
            research=30,
            duration=1,
            launch=2,
            growth=0,
            low=-10,
            base=10,
            high=20,
        )
        c = self.client
        r = c.post("/api/plans", json=a).json()
        self.assertEqual(len(r), 4)
        self.assertEqual(len(r["標準"]["years"]), 10)
        self.assertTrue(r["標準"]["short"] and r["標準"]["over"])
        self.assertEqual(r["標準"]["payback"], 4)
        self.assertEqual(r["見送り"]["years"][0]["cash"], 200)
        research_only = c.post(
            "/api/plans", json=dict(a, capital=0, research=100)
        ).json()
        self.assertEqual(research_only["標準"]["payback"], 3)
        self.assertEqual(c.get("/api/plans").json()[1]["projection"], r)

    def test_decisions(self):
        a = dict(
            name="試験",
            source="架空",
            start=2026,
            quantity=50,
            price=10,
            material=3,
            payroll=5,
            maintenance=1,
            other=1,
            repayment=0,
            cash=20,
            reserve=5,
            capital=10,
            budget=50,
            research=1,
            duration=1,
            launch=2,
            growth=0,
            low=-5,
            base=0,
            high=10,
        )
        c = self.client
        for i in range(2):
            self.assertEqual(c.post("/api/plans", json=a).status_code, 200)
        data = dict.fromkeys(
            "criteria technology market risk beneficiary value evidence resource reuse reason outcome lesson".split(),
            "架空の記録",
        )
        data.update(plan=1, next_review="2027-03-31", action="検討")
        self.assertEqual(c.post("/api/decisions", json=data).status_code, 200)
        self.assertIsNone(c.get("/api/suggest?plan=1").json())
        self.assertEqual(c.get("/api/suggest?plan=2").json()["id"], 1)
        self.assertEqual(
            c.post(
                "/api/decisions", json=dict(data, plan=2, reference=1, adoption="採用")
            ).status_code,
            200,
        )
        self.assertEqual(len(c.get("/api/decisions").json()), 2)
