"""Test historical editing, filtering and inventory adjustments through the UI."""

import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.main import app

URL = "http://genkaflow.test"


with TemporaryDirectory() as data:
    os.environ.update(GENKA_SQLITE=str(Path(data) / "test.db"), GENKA_USER="admin", GENKA_PASSWORD="test")
    with TestClient(app, headers={"X-Genka-Request": "1", "Authorization": "Basic YWRtaW46dGVzdA=="}) as client, sync_playwright() as playwright:
        assert client.put("/api/products/A", json={"code": "A", "name": "商品A", "opening_qty": 20}).is_success
        assert client.put("/api/monthly/2025-05/A", json={
            "period": "2025-05", "code": "A", "produced": 10, "sold": 4,
            "price": 100, "material": 10, "packaging": 5, "labor": 1,
            "overhead": 1, "outsourcing": 0, "variable_sales": 0,
        }).is_success
        for period, costs in [("2025-05", 50), ("2025-06", 20)]:
            assert client.put(f"/api/expenses/{period}", json={
                "period": period, "fixed_sga": costs, "interest": 5,
            }).is_success

        def proxy(route):
            request = route.request
            url = urlsplit(request.url)
            headers = {"X-Genka-Request": request.headers.get("x-genka-request", "")}
            if request.post_data_buffer:
                headers["Content-Type"] = request.headers["content-type"]
            response = client.request(
                request.method, url.path + ("?" + url.query if url.query else ""),
                headers=headers, content=request.post_data_buffer,
            )
            route.fulfill(status=response.status_code, headers=dict(response.headers), body=response.content)

        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.route("**/*", proxy)
        page.on("dialog", lambda dialog: dialog.accept())

        tablet = browser.new_page(viewport={"width": 900, "height": 1000}, has_touch=True)
        tablet.route("**/*", proxy)
        tablet.goto(URL + "/")
        period = tablet.locator("#period")
        current_month = period.input_value()
        period.fill("2025-12")
        tablet.get_by_role("button", name="翌月").click()
        expect(period).to_have_value("2026-01")
        tablet.get_by_role("button", name="前月").click()
        expect(period).to_have_value("2025-12")
        tablet.keyboard.press("ArrowLeft")
        expect(period).to_have_value("2025-11")
        assert tablet.evaluate("document.activeElement.id") == "period-prev"
        box = period.bounding_box()
        session = tablet.context.new_cdp_session(tablet)
        y = round(box["y"] + box["height"] / 2)
        x = round(box["x"] + box["width"] - 8)
        session.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
        session.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x - 60, "y": y}]})
        session.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        expect(period).to_have_value("2025-12")
        tablet.get_by_role("button", name="今月").click()
        expect(period).to_have_value(current_month)
        tablet.unroute_all(behavior="wait")
        tablet.close()

        page.goto(URL + "/#view=monthly")
        monthly = page.locator("#monthly-list")
        expect(monthly.locator("tbody")).to_contain_text("2025-05")
        monthly.get_by_role("searchbox").fill("見つからない商品")
        expect(monthly.locator("tbody")).to_contain_text("該当する登録がありません")
        monthly.get_by_role("searchbox").fill("商品A")
        displayed = page.locator("#period").input_value()
        page.keyboard.press("ArrowLeft")
        expect(page.locator("#period")).to_have_value(displayed)
        monthly.get_by_role("button", name="編集").click()
        month_form = page.locator("#monthly-form")
        expect(month_form.locator("[name=period]")).to_have_value("2025-05")
        month_form.locator("[name=sold]").fill("6")
        month_form.get_by_role("button", name="月次実績を保存").click()
        expect(monthly.locator("tbody td").nth(3)).to_have_text("6")
        monthly.get_by_role("button", name="削除").click()
        expect(monthly.locator("tbody")).to_contain_text("該当する登録がありません")

        page.goto(URL + "/#view=expenses")
        expenses = page.locator("#expense-list")
        expect(expenses.locator("tbody tr")).to_have_count(2)
        expenses.get_by_role("button", name="固定販売管理費", exact=False).click()
        expect(expenses.locator("tbody tr").first).to_contain_text("2025-06")
        expenses.get_by_label("終了月").fill("2025-05")
        expect(expenses.locator("tbody tr")).to_have_count(1)
        expenses.get_by_role("button", name="編集").click()
        expense_form = page.locator("#expense-form")
        expense_form.locator("[name=fixed_sga]").fill("70")
        expense_form.get_by_role("button", name="経費を保存").click()
        expect(expenses.locator("tbody td").nth(1)).to_have_text("70")
        expenses.get_by_role("button", name="削除").click()
        expect(expenses.locator("tbody")).to_contain_text("該当する登録がありません")

        page.goto(URL + "/#view=inventory")
        form = page.locator("#adjustment-form")
        form.locator("[name=period]").fill("2025-05")
        form.locator("[name=code]").select_option("A")
        form.locator("[name=delta]").fill("3")
        form.locator("[name=reason]").fill("棚卸差異")
        form.get_by_role("button", name="在庫調整を保存").click()
        adjustments = page.locator("#adjustment-list")
        expect(adjustments.locator("tbody")).to_contain_text("棚卸差異")
        expect(page.locator("#inventory-list tbody td").nth(4)).to_have_text("23")
        adjustments.get_by_role("button", name="編集").click()
        form.locator("[name=delta]").fill("-2")
        form.get_by_role("button", name="在庫調整を保存").click()
        expect(page.locator("#inventory-list tbody td").nth(4)).to_have_text("18")
        adjustments.get_by_role("button", name="削除").click()
        expect(page.locator("#inventory-list tbody td").nth(4)).to_have_text("20")

        page.context.add_cookies([{"name": "genkaflow_language", "value": "en", "url": URL}])
        page.goto(URL + "/")
        expect(page.get_by_role("heading", name="Dashboard", exact=True)).to_be_visible()
        expect(page.get_by_role("button", name="Previous month")).to_be_visible()
        expect(page.get_by_role("button", name="This month")).to_be_visible()
        page.goto(URL + "/static/decisions.html")
        option = page.get_by_role("option", name="Continue", exact=True)
        expect(option).to_have_attribute("value", "継続")
        page.unroute_all(behavior="wait")
        browser.close()
