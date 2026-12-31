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
        research_only=c.post("/api/plans",json=dict(a,capital=0,research=100)).json()
        self.assertEqual(research_only["標準"]["payback"],3)
        self.assertEqual(c.get("/api/plans").json()[1]["projection"], r)
