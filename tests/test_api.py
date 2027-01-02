import os
import base64
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app

class ApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        os.environ["GENKA_SQLITE"]=self.tmp.name+"/data.db"
        os.environ["GENKA_USER"]="test"
        os.environ["GENKA_PASSWORD"]="test-password-123"
        self.auth="Basic "+base64.b64encode(b"test:test-password-123").decode()
        self.client=TestClient(app,headers={"Authorization":self.auth,"X-Genka-Request":"1"})
        self.client.__enter__()
    def tearDown(self):
        self.client.__exit__(None,None,None)
        self.tmp.cleanup()
    def save(self,path,data,expected=200):
        res=self.client.put(path,json=data)
        self.assertEqual(res.status_code,expected,res.text)
        return res
    def product(self,code="A",opening=5):
        return self.save("/api/products/"+code,{"code":code,"name":"製品 "+code,"opening_qty":opening})
    def period(self,p="2026-12",code="A",produced=100,sold=80,expected=200):
        return self.save(f"/api/monthly/{p}/{code}",{"period":p,"code":code,"produced":produced,"sold":sold,
        "price":1000,"material":200,"packaging":100,"labor":50,"overhead":30,"outsourcing":20,"variable_sales":50},expected)
    def test_auth(self):
        self.assertEqual(TestClient(app).get("/api/products").status_code,401)
        self.assertEqual(self.client.get("/healthz").status_code,200)
        self.assertEqual(self.client.get("/healthz").json()["version"],app.version)
        self.assertEqual(TestClient(app,headers={"Authorization":self.auth}).put("/api/products/A",json={}).status_code,403)
    def test_blank_and_short_passwords(self):
        for password in ("", "abc"):
            with self.subTest(password=password), patch.dict(os.environ, {"GENKA_PASSWORD": password}):
                with TestClient(app) as client:
                    self.assertEqual(client.get("/api/products", auth=("test", password)).status_code, 200)
                    self.assertEqual(client.get("/api/products", auth=("test", "wrong")).status_code, 401)
                    self.assertEqual(client.get("/api/products").status_code, 401)

    def test_blank_admin_can_switch_companies_when_enabled(self):
        self.save("/api/companies", {"code": "EXAMPLE", "name": "例", "closing": 3})
        with patch.dict(os.environ, {"GENKA_USER": "admin", "GENKA_PASSWORD": ""}):
            with TestClient(app) as client:
                with patch.dict(os.environ, {"GENKA_ALLOW_BLANK_ADMIN": "0"}):
                    response = client.get("/api/directory?company=EXAMPLE", auth=("admin", ""))
                    self.assertEqual(response.status_code, 403)
                with patch.dict(os.environ, {"GENKA_ALLOW_BLANK_ADMIN": "1"}):
                    response = client.get("/api/directory?company=EXAMPLE", auth=("admin", ""))
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.json()["current"], "EXAMPLE")
                    self.assertEqual(response.json()["role"], "admin")
                    self.assertEqual(response.json()["login"], "admin")
                    self.assertEqual(
                        {company["code"] for company in response.json()["companies"]},
                        {"DEFAULT", "EXAMPLE"},
                    )
                    self.assertEqual(client.get("/api/directory").status_code, 401)
                    self.assertEqual(
                        client.get("/api/directory", auth=("admin", "wrong")).status_code,
                        401,
                    )

    def test_profit_and_inventory(self):
        self.product();self.period()
        r=self.client.get("/api/report?period=2026-12").json()
        self.assertFalse(r["expense_entered"])
        self.save("/api/expenses/2026-12",{"period":"2026-12","fixed_sga":10000,"interest":1000})
        r=self.client.get("/api/report?period=2026-12").json()
        self.assertTrue(r["expense_entered"])
        t=r["totals"];p=r["rows"][0]
        for k,v in {"sales":80000,"cost":32000,"contribution":44000,"operating_profit":34000,"pretax_estimate":33000,"break_even":18182}.items():
            self.assertEqual(t[k],v,k)
        self.assertEqual(p["closing_qty"],25)
        self.assertEqual(p["allocated_profit"],33000)
        self.period("2027-01",produced=0,sold=26,expected=409)
        self.period("2027-01",produced=0,sold=25)
        self.period("2026-12",produced=99,sold=80,expected=409)
        self.assertEqual(self.client.get("/api/report?period=2027-01").json()["inventory"][0]["closing_qty"],0)
        self.assertTrue(self.client.get("/api/export?period=2026-12").content.startswith(b'\xef\xbb\xbf'))
    def test_historical_crud_and_inventory_adjustments(self):
        self.product(opening=5)
        self.period("2026-10", produced=10, sold=0)
        self.period("2026-11", produced=0, sold=10)
        self.assertEqual(len(self.client.get("/api/monthly").json()), 2)
        monthly = "/api/monthly/2026-10/A"
        self.assertEqual(self.client.delete(monthly).status_code, 409)
        self.assertEqual(len(self.client.get("/api/monthly?period=2026-10").json()), 1)

        adjustment = "/api/inventory-adjustments/2026-10/A"
        self.save(adjustment, {"delta": 9, "reason": "棚卸差異"})
        self.assertEqual(self.client.delete(monthly).status_code, 200)
        self.assertEqual(self.client.get("/api/monthly?period=2026-10").json(), [])
        self.assertEqual(self.client.delete(adjustment).status_code, 409)
        self.save(adjustment, {"delta": 7, "reason": "棚卸再確認"})
        inventory = self.client.get("/api/report?period=2026-11").json()["inventory"][0]
        self.assertEqual((inventory["opening_qty"], inventory["closing_qty"]), (12, 2))
        self.assertEqual(self.client.get("/api/inventory-adjustments").json()[0]["delta"], 7)
        self.assertEqual(self.client.delete("/api/monthly/2026-11/A").status_code, 200)
        self.assertEqual(self.client.delete(adjustment).status_code, 200)
        self.assertEqual(self.client.get("/api/inventory-adjustments").json(), [])

        expenses = "/api/expenses/2026-10"
        self.save(expenses, {"period": "2026-10", "fixed_sga": 1000, "interest": 10})
        self.save(expenses, {"period": "2026-10", "fixed_sga": 1200, "interest": 15})
        self.assertEqual(self.client.get("/api/expenses").json()[0]["fixed_sga"], 1200)
        self.assertEqual(self.client.delete(expenses).status_code, 200)
        self.assertEqual(self.client.get("/api/expenses").json(), [])
        self.assertEqual(self.client.delete(expenses).status_code, 404)

    def test_allocation_reconciles_and_zero_sales(self):
        self.product("A");self.product("B")
        self.period(code="A",sold=3);self.period(code="B",sold=4)
        self.save("/api/expenses/2026-12",{"period":"2026-12","fixed_sga":999,"interest":3})
        r=self.client.get("/api/report?period=2026-12").json()
        self.assertEqual(sum(x["allocated_fixed"] for x in r["rows"]),1002)
        self.assertEqual(sum(x["allocated_profit"] for x in r["rows"]),r["totals"]["pretax_estimate"])
        self.period(code="A",sold=0);self.period(code="B",sold=0)
        r=self.client.get("/api/report?period=2026-12").json()
        self.assertIsNone(r["totals"]["break_even"])
        self.assertEqual(r["totals"]["unallocated_fixed"],1002)
    def test_trend_missing_and_year_boundary(self):
        self.product()
        self.period("2026-11",sold=65)
        self.period("2027-01",sold=80)
        self.save("/api/expenses/2027-01",{"period":"2027-01","fixed_sga":10000,"interest":1000})
        trend=self.client.get("/api/trend?period=2027-01&months=4").json()
        self.assertEqual([x["period"] for x in trend],["2026-10","2026-11","2026-12","2027-01"])
        self.assertIsNone(trend[0]["sales"])
        self.assertEqual(trend[1]["sales"],65000)
        self.assertIsNone(trend[1]["operating_profit"])
        self.assertIsNone(trend[2]["sales"])
        self.assertEqual(trend[3]["operating_profit"],34000)
        self.assertEqual(trend[3]["pretax_estimate"],33000)
        export=self.client.get("/api/trend/export?period=2027-01&months=4")
        self.assertEqual(export.status_code,200)
        self.assertTrue(export.content.startswith(b'\xef\xbb\xbf'))
        self.assertIn("2026-12,,,,",export.text)
        self.assertEqual(self.client.get("/api/trend?period=2027-01&months=25").status_code,422)
    def test_simulation_baseline_scenarios_and_no_writes(self):
        self.product();self.period()
        self.assertEqual(self.client.get("/api/simulation?period=2026-12").status_code,409)
        self.save("/api/expenses/2026-12",{"period":"2026-12","fixed_sga":10000,"interest":1000})
        before=self.client.get("/api/report?period=2026-12").json()
        baseline=self.client.get("/api/simulation?period=2026-12").json()
        for k,v in baseline["base"].items():self.assertEqual(v,baseline["scenario"][k],k)
        r=self.client.get("/api/simulation?period=2026-12&price_change=10&quantity_change=25&cost_change=20&fixed_change=-10").json()
        # 100 units * (1100-480-50) - 9000 - 1000 = 47000
        self.assertEqual(r["scenario"]["sales"],110000)
        self.assertEqual(r["scenario"]["cost"],48000)
        self.assertEqual(r["scenario"]["pretax_estimate"],47000)
        self.assertEqual(r["delta"]["pretax_estimate"],14000)
        self.assertEqual(r["rows"][0]["supply_shortfall"],0)
        self.assertEqual(self.client.get("/api/report?period=2026-12").json(),before)
        zero=self.client.get("/api/simulation?period=2026-12&quantity_change=-100").json()
        self.assertEqual(zero["scenario"]["pretax_estimate"],-11000)
        self.assertIsNone(zero["scenario"]["break_even"])
        self.assertIsNone(zero["scenario"]["profit_rate"])
        self.assertEqual(self.client.get("/api/simulation?period=2026-12&price_change=-101").status_code,422)
    def test_annual_simulation_sums_complete_months_and_recalculates_ratios(self):
        self.product("A")
        self.period("2026-01", sold=40)
        self.period("2026-02", sold=25)
        self.period("2026-03", sold=10)
        for period, cost in (("2026-01", 1001), ("2026-02", 3001), ("2026-04", 5500)):
            self.save(f"/api/expenses/{period}", {"period": period, "fixed_sga": cost, "interest": 101})
        params = {"quantity_change": 10, "price_change": 5, "fixed_change": 10, "code": "A"}
        result = self.client.get("/api/simulation", params={"scope": "year", "period": "2026", **params})
        self.assertEqual(result.status_code, 200)
        annual = result.json()
        self.assertEqual(annual["included_months"], ["2026-01", "2026-02"])
        months = [self.client.get("/api/simulation", params={"period": period, **params}).json()
                  for period in annual["included_months"]]
        for key in ("sold", "sales", "contribution", "fixed_sga", "pretax_estimate"):
            self.assertEqual(annual["scenario"][key], sum(month["scenario"][key] for month in months))
        sales = annual["scenario"]["sales"]
        self.assertEqual(annual["scenario"]["profit_rate"], round(annual["scenario"]["pretax_estimate"] / sales * 100, 2))
        self.assertEqual(annual["rows"][0]["positive_share"], 100)
        self.assertEqual(self.client.get("/api/simulation?scope=year&period=2025").status_code, 409)
        self.assertEqual(self.client.get("/api/simulation?scope=year&period=2026-01").status_code, 422)

    def test_simulation_breakdown_keeps_losses_and_uses_recorded_segments(self):
        self.product("A")
        self.product("B")
        self.save("/api/segments", {"code": "OEM", "name": "受託"})
        self.save("/api/assign/A/OEM", {})
        self.period(code="A", sold=80)
        self.period(code="B", sold=20)
        self.save("/api/expenses/2026-12", {"period": "2026-12", "fixed_sga": 10000, "interest": 3000})
        result = self.client.get("/api/simulation?period=2026-12&code=B&price_change=-100").json()
        products = {row["code"]: row for row in result["rows"]}
        self.assertEqual(products["A"]["positive_share"], 100)
        self.assertLess(products["B"]["contribution"], 0)
        self.assertIsNone(products["B"]["positive_share"])
        self.assertEqual(result["segments"][0]["name"], "受託")
        self.assertIsNone(result["segments"][1]["code"])
        self.assertEqual(sum(item["amount"] for item in result["cost_breakdown"]),
                         result["scenario"]["sales"] - result["scenario"]["pretax_estimate"])
        self.assertAlmostEqual(sum(item["share"] for item in result["cost_breakdown"]), 100, delta=0.02)
        self.assertEqual(result["sales_percent"]["sales"], 100)
        zero_sales = self.client.get("/api/simulation?period=2026-12&price_change=-100").json()
        self.assertIsNone(zero_sales["sales_percent"]["sales"])
        self.assertTrue(all(row["positive_share"] is None for row in zero_sales["rows"]))

    def test_simulation_selected_product_supply_and_negative_contribution(self):
        self.product("A");self.product("B")
        self.period(code="A");self.period(code="B")
        self.save("/api/expenses/2026-12",{"period":"2026-12","fixed_sga":10000,"interest":1000})
        r=self.client.get("/api/simulation?period=2026-12&code=A&price_change=-100&quantity_change=100").json()
        self.assertEqual(r["rows"][0]["sold"],160)
        self.assertEqual(r["rows"][0]["supply_shortfall"],55)
        self.assertEqual(r["rows"][1]["sold"],80)
        self.assertEqual(r["rows"][1]["contribution"],44000)
        self.assertLess(r["scenario"]["contribution"],0)
        self.assertIsNone(r["scenario"]["break_even"])
        self.assertEqual(self.client.get("/api/simulation?period=2026-12&code=missing").status_code,404)
    def test_executive_pdf_single_page(self):
        import re
        url="/api/report/pdf?period=2026-12"
        self.assertEqual(TestClient(app).get(url).status_code,401)
        for demo in (False,True):
            if demo:
                self.assertEqual(self.client.post("/api/demo?period=2026-12").status_code,200)
            res=self.client.get(url)
            self.assertEqual(res.status_code,200)
            self.assertEqual(res.headers["content-type"],"application/pdf")
            self.assertIn("attachment",res.headers["content-disposition"])
            self.assertTrue(res.content.startswith(b"%PDF-"))
            self.assertEqual(len(re.findall(rb"/Type\s*/Page\b",res.content)),1)
    def test_demo(self):
        self.assertEqual(self.client.post("/api/demo?period=2026-12").status_code,200)
        self.assertEqual(len(self.client.get("/api/products").json()),4)
        self.assertEqual(self.client.post("/api/demo?period=2026-12").status_code,409)
        self.assertEqual(self.client.get("/api/report?period=2026-13").status_code,422)
if __name__=="__main__":
    unittest.main()
