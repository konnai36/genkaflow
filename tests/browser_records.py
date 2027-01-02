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
        from unittest.mock import patch
        with patch.dict(os.environ, GENKA_AI_PROVIDER="ollama", GENKA_AI_MODEL="mock"), patch("app.advice.infer",return_value=(21,8,"テスト回答")) as ai:
            page.goto(URL + "/#view=advice")
            page.locator("#latest-month").click()
            expect(page.locator("#period")).to_have_value("2025-05")
            expect(page.locator("#comparisons")).to_contain_text("400 円")
            ai.assert_not_called()
            page.locator("#generate-review").click()
            expect(page.locator("#review-text")).to_have_text("テスト回答")
            page.locator("#question").fill("利益は？")
            page.get_by_role("button", name="AIに聞く").click()
            expect(page.locator("#answer")).to_contain_text("テスト回答")
            expect(page.locator("#ai-meter")).to_contain_text("入力 42")
            page.reload()
            expect(page.locator("#review-text")).to_have_text("テスト回答")
            expect(page.locator("#answer")).to_be_empty()
            assert ai.call_count == 2
            page.get_by_role("link", name="月次経費").click()
            expect(page.locator("#expense-form [name=fixed_sga]")).to_have_value("50")

        page.goto(URL + "/#view=monthly")
        monthly = page.locator("#monthly-list")
        expect(monthly.locator("tbody")).to_contain_text("2025-05")
        monthly.get_by_role("searchbox").fill("見つからない商品")
        expect(monthly.locator("tbody")).to_contain_text("該当する登録がありません")
        monthly.get_by_role("searchbox").fill("商品A")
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

        # All editable master fields live in a dialog, not in every table row.
        page.goto(URL + "/#view=products")
        grid=page.locator("#grid-products")
        expect(grid.locator("tbody")).to_contain_text("商品A")
        grid.get_by_role("button",name="＋ 新規").click()
        modal=page.locator("dialog")
        modal.locator("[name=code]").fill("B")
        modal.locator("[name=name]").fill("商品B")
        modal.locator("[name=opening_qty]").fill("40")
        modal.get_by_role("button",name="保存").click()
        expect(grid.locator("tbody tr")).to_have_count(2)
        grid.get_by_role("button",name="初期在庫").click()
        grid.get_by_role("button",name="初期在庫").click()
        expect(grid.locator("tbody tr").first).to_contain_text("商品B")
        grid.get_by_role("searchbox").fill("商品A")
        expect(grid.locator("tbody tr")).to_have_count(1)
        from io import BytesIO
        from openpyxl import load_workbook
        book=load_workbook(BytesIO(client.get("/api/excel/products").content))
        book.active["B2"]="変更済み"
        buf=BytesIO()
        book.save(buf)
        grid.locator("input[type=file]").set_input_files({"name":"test.xlsx","mimeType":"application/octet-stream","buffer":buf.getvalue()})
        expect(modal).to_contain_text("変更済み")
        modal.get_by_role("button",name="変更を反映").click()
        expect(grid.locator("tbody")).to_contain_text("変更済み")
        page.goto(URL+"/static/directory.html")
        page.locator("input[type=color]").fill("#ad3142")
        page.get_by_role("button",name="外観を保存").click()
        expect(page.locator("#rail .nav.active")).to_have_css("background-color","rgb(173, 49, 66)")
        expect(page.locator("#grid-companies tbody input")).to_have_count(0)
        page.goto(URL+"/#view=reports")
        expect(page.get_by_role("heading",name="月次経営レポート",exact=True)).to_have_count(1)
        assert client.put("/api/segments", json={"code": "OEM", "name": "受託製造"}).is_success
        assert client.put("/api/assign/A/OEM", json={}).is_success
        assert client.put("/api/monthly/2025-07/A", json={
            "period": "2025-07", "code": "A", "produced": 10, "sold": 4,
            "price": 100, "material": 10, "packaging": 5, "labor": 1,
            "overhead": 1, "outsourcing": 0, "variable_sales": 0,
        }).is_success
        assert client.put("/api/expenses/2025-07", json={
            "period": "2025-07", "fixed_sga": 50, "interest": 5,
        }).is_success
        page.goto(URL + "/#view=simulation")
        page.locator("#period").fill("2025-07")
        expect(page.locator("#sim-contribution-top")).to_contain_text("変更済み")
        expect(page.locator("#sim-contribution-breakdown")).to_contain_text("100%")
        expect(page.locator("#sim-cost-breakdown")).to_contain_text("%")
        expect(page.locator("#sim-comparison")).to_contain_text("100%")
        page.locator("#sim-group").select_option("segments")
        expect(page.locator("#sim-contribution-top")).to_contain_text("受託製造")
        expect(page.locator("#sim-contribution-pie")).to_be_visible()
        assert page.locator("#sim-contribution-pie").evaluate(
            "c => c.getContext('2d').getImageData(c.width/2, c.height/2, 1, 1).data[3]"
        ) > 0
        page.set_viewport_size({"width": 390, "height": 844})
        expect(page.locator("#sim-cost-pie")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.get_by_role("button", name="前月", exact=True).click()
        expect(page.locator("#period")).to_have_value("2025-06")
        page.get_by_role("button", name="翌月", exact=True).click()
        expect(page.locator("#period")).to_have_value("2025-07")
        page.locator("#sim-scope").select_option("year")
        expect(page.locator("#sim-status")).to_contain_text("集計 1/12か月")
        expect(page.locator("#sim-contribution-top")).to_contain_text("受託製造")
        page.get_by_role("button", name="前年", exact=True).click()
        expect(page.locator("#simulation-year")).to_have_value("2024")
        expect(page.locator("#sim-status")).to_contain_text("入力済みの月がありません")
        page.get_by_role("button", name="翌年", exact=True).click()
        expect(page.locator("#sim-status")).to_contain_text("集計 1/12か月")
        page.locator("#sim-scope").select_option("month")
        expect(page.locator("#period")).to_have_value("2025-07")
        page.unroute_all(behavior="wait")
