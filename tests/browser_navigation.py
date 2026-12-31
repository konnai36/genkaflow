"""Exercise the shared sidebar in a browser without a running server."""

from pathlib import Path

from playwright.sync_api import expect, sync_playwright

STATIC = Path(__file__).resolve().parents[1] / "app/static"
URL = "http://genkaflow.test/static/plans.html?company=DEFAULT"
DOCUMENT = """<!doctype html><html lang="ja"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="/static/style.css">
<script defer src="/static/sidebar.js"></script>
</head><body><main></main></body></html>"""


def serve(route):
    path = route.request.url.split("?", 1)[0].rsplit("/", 1)[-1]
    if path in {"sidebar.js", "style.css"}:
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
    opened = page.locator("#menu-open")
    close = page.locator("#menu-close")
    expect(page.locator(".rail-login")).to_have_text("admin")
    expect(page.locator(".rail-avatar")).to_have_text("A")
    width = page.locator("main").bounding_box()["width"]
    expect(close).to_have_attribute("aria-checked", "true")
    close.click()
    expect(rail).to_be_hidden()
    expect(opened).to_be_focused()
    expect(opened).to_have_attribute("aria-checked","false")
    assert page.locator("main").bounding_box()["width"] >= width + 160
    page.reload()
    expect(rail).to_be_hidden()
    opened.click()
    expect(close).to_be_focused()
    page.get_by_role("link", name="設定", exact=True).click()
    expect(page).to_have_url("http://genkaflow.test/static/directory.html?company=DEFAULT")
    expect(rail).to_be_visible()
    page.set_viewport_size({"width": 390, "height": 844})
    expect(rail).to_be_hidden()
    opened.click()
    expect(rail).to_be_visible()
    expect(page.locator("main")).to_have_attribute("inert", "")
    page.keyboard.press("Escape")
    expect(opened).to_be_focused()
    expect(opened).to_have_attribute("aria-checked","false")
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
    blocked.locator("#menu-close").click()
    expect(blocked.locator("#rail")).to_be_hidden()
    blocked.locator("#menu-open").click()
    expect(blocked.locator("#rail")).to_be_visible()
