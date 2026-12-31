"""Exercise the shared sidebar in a browser without a running server."""

from pathlib import Path

from playwright.sync_api import expect, sync_playwright

STATIC = Path(__file__).resolve().parents[1] / "app/static"
URL = "http://genkaflow.test/static/plans.html?company=DEFAULT"
DOCUMENT = """<!doctype html><html lang="ja"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="/static/style.css">
<script defer src="/static/language.js"></script>
<script defer src="/static/sidebar.js"></script>
</head><body><main></main></body></html>"""


def serve(route):
    path = route.request.url.split("?", 1)[0].rsplit("/", 1)[-1]
    if path in {"sidebar.js", "style.css", "language.js"}:
        route.fulfill(path=STATIC / path)
    elif path == "directory":
        route.fulfill(json={
            "login": "admin",
            "current": "DEFAULT",
            "companies": [{"code": "DEFAULT", "name": "既存会社", "active": True}],
        })
    else:
        route.fulfill(content_type="text/html", body=DOCUMENT)


with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    page.route("**/*", serve)
    page.goto(URL)
    rail = page.locator("#rail")
    toggle = page.locator("#menu-toggle")
    expect(page.locator(".rail-login")).to_have_text("admin")
    expect(page.locator(".rail-avatar")).to_have_text("A")
    page.keyboard.press("m")
    current = page.locator('nav [aria-current="page"]')
    expect(current).to_be_focused()
    page.keyboard.press("ArrowDown")
    expect(page.get_by_role("link", name="投資・撤退判断")).to_be_focused()
    page.keyboard.press("ArrowUp")
    expect(current).to_be_focused()
    page.keyboard.press("Home")
    expect(page.locator("nav summary").first).to_be_focused()
    page.keyboard.press("End")
    expect(page.get_by_role("link", name="会社・事業・ユーザー")).to_be_focused()
    page.keyboard.press("?")
    guide = page.get_by_role("dialog", name="操作ガイド")
    expect(guide).to_be_visible()
    page.keyboard.press("Escape")
    expect(guide).to_be_hidden()
    page.locator("#shortcut-help-open").click()
    expect(guide).to_be_visible()
    guide.get_by_role("button", name="閉じる").click()
    expect(guide).to_be_hidden()
    width = page.locator("main").bounding_box()["width"]
    toggle.click()
    expect(rail).to_be_hidden()
    expect(toggle).to_be_focused()
    assert page.locator("main").bounding_box()["width"] >= width + 160
    page.reload()
    expect(rail).to_be_hidden()
    toggle.click()
    expect(toggle).to_be_focused()
    expect(toggle).to_have_text("◀")
    page.get_by_role("button", name="設定", exact=True).click()
    settings = page.get_by_role("dialog", name="ユーザー設定")
    expect(settings).to_be_visible()
    expect(settings.locator("#settings-login")).to_have_text("admin")
    settings.get_by_label("表示言語").select_option("en")
    settings.get_by_role("button", name="保存").click()
    expect(page.locator("html")).to_have_attribute("lang", "en")
    expect(page.get_by_role("navigation", name="Main menu")).to_be_visible()
    assert any(cookie["name"] == "genkaflow_language" and cookie["value"] == "en" for cookie in page.context.cookies())
    page.get_by_role("link", name="Companies, segments and users").click()
    expect(page).to_have_url("http://genkaflow.test/static/directory.html?company=DEFAULT")
    expect(page.locator("html")).to_have_attribute("lang", "en")
    page.get_by_role("button", name="Settings", exact=True).click()
    settings = page.get_by_role("dialog", name="User settings")
    expect(settings.get_by_label("Display language")).to_have_value("en")
    settings.get_by_label("Display language").select_option("ja")
    settings.get_by_role("button", name="Save").click()
    expect(page.locator("html")).to_have_attribute("lang", "ja")
    expect(rail).to_be_visible()
    page.set_viewport_size({"width": 390, "height": 844})
    expect(rail).to_be_hidden()
    toggle.click()
    expect(rail).to_be_visible()
    expect(page.locator("main")).to_have_attribute("inert", "")
    page.keyboard.press("Escape")
    expect(toggle).to_be_focused()
    expect(rail).to_be_hidden()
    page.set_viewport_size({"width": 1920, "height": 1080})
    expect(rail).to_be_visible()

    blocked = browser.new_page(viewport={"width": 1920, "height": 1080})
    blocked.add_init_script("""
        Object.defineProperty(window, "localStorage", {
            get() { throw new DOMException("Storage blocked", "SecurityError"); }
        });
    """)
    blocked.route("**/*", serve)
    blocked.goto(URL)
    blocked.locator("#menu-toggle").click()
    expect(blocked.locator("#rail")).to_be_hidden()
    blocked.locator("#menu-toggle").click()
    expect(blocked.locator("#rail")).to_be_visible()
    blocked.unroute_all(behavior="wait")
    page.unroute_all(behavior="wait")
    browser.close()
