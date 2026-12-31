import os
import base64
import tempfile
import unittest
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
        self.assertEqual(TestClient(app,headers={"Authorization":self.auth}).put("/api/products/A",json={}).status_code,403)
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
    def test_demo(self):
        self.assertEqual(self.client.post("/api/demo?period=2026-12").status_code,200)
        self.assertEqual(len(self.client.get("/api/products").json()),4)
        self.assertEqual(self.client.post("/api/demo?period=2026-12").status_code,409)
        self.assertEqual(self.client.get("/api/report?period=2026-13").status_code,422)
if __name__=="__main__":
    unittest.main()
