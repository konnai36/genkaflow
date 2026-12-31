import os, tempfile, unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.db import initialize


def samples(c):
    for i, code in enumerate(["SKY", "SEA", "FOREST"]):
        assert c.put(
            "/api/companies",
            json=dict(
                code=code,
                name="架空・" + ["空工業", "海商会", "森企画"][i],
                closing=[3, 6, 12][i],
            ),
        ).is_success
        params = {"company": code}
        for key in ["A", "B"]:
            assert c.put(
                "/api/segments", params=params, json=dict(code=key, name="事業" + key)
            ).is_success
            assert c.put(
                "/api/products/" + key,
                params=params,
                json=dict(code=key, name=code + key, opening_qty=0),
            ).is_success
            assert c.put(f"/api/assign/{key}/{key}", params=params, json={}).is_success
        from app.db import tenant, connect

        token = tenant.set(code)
        try:
            with connect() as db:
                for year in range(2022, 2026):
                    for month in range(1, 13):
                        p = f"{year}-{month:02}"
                        for key in ["A", "B"]:
                            db.execute(
                                "INSERT INTO monthly VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                                (
                                    p,
                                    key,
                                    250,
                                    100 + month + i * 30 + year - 2022,
                                    1000 if key == "A" else 1200,
                                    200,
                                    30,
                                    50,
                                    20,
                                    10,
                                    10,
                                ),
                            )
                            from app.history import capture
                            capture(db,p,key)
                        db.execute(
                            "INSERT INTO expenses VALUES(?,?,?)", (p, 110000, 1000)
                        )
        finally:
            tenant.reset(token)


class DirectoryTest(unittest.TestCase):
    def test_isolation(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(
                os.environ,
                GENKA_SQLITE=tmp + "/test.db",
                GENKA_USER="root",
                GENKA_PASSWORD="local-test-password",
            ),
        ):
            with TestClient(app, headers={"X-Genka-Request": "1"}) as c:
                c.auth = ("root", "local-test-password")
                samples(c)
                initialize()
                self.assertEqual(len(c.get("/api/periods?company=SEA").json()), 48)
                a = dict(
                    login="sample",
                    company="SEA",
                    role="viewer",
                    password="example-only-123",
                )
                self.assertEqual(c.put("/api/users", json=a).status_code, 200)
                auth = ("sample", a["password"])
                self.assertEqual(
                    c.get("/api/products", auth=auth).json()[0]["name"], "SEAA"
                )
                for path in [
                    "products",
                    "export",
                    "report/pdf",
                    "trend/export",
                    "monthly",
                    "simulation",
                ]:
                    self.assertEqual(
                        c.get(
                            "/api/" + path + "?company=SKY&period=2024-01", auth=auth
                        ).status_code,
                        403,
                    )
                self.assertEqual(
                    c.put("/api/segments", json={}, auth=auth).status_code, 403
                )
                c.put("/api/users", json=dict(a, role="editor"))
                self.assertEqual(
                    c.put("/api/users", json=a, auth=auth).status_code, 403
                )
                self.assertEqual(
                    c.put(
                        "/api/products/A?company=SKY", json={}, auth=auth
                    ).status_code,
                    403,
                )
                self.assertEqual(
                    c.get("/api/report/pdf?period=2024-01", auth=auth).content[:4],
                    b"%PDF",
                )
                c.put(
                    "/api/companies",
                    json=dict(code="SEA", name="休止", closing=6, active=False),
                )
                self.assertEqual(c.get("/api/products", auth=auth).status_code, 403)
