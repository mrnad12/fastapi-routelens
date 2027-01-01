"""Opt-in Chromium interaction checks. Run ROUTELENS_BROWSER_TESTS=1 pytest."""

import json
import os
from pathlib import Path

import pytest
from fastapi import FastAPI

from fastapi_routelens import export_html

pytestmark = pytest.mark.skipif(
    os.getenv("ROUTELENS_BROWSER_TESTS") != "1", reason="Browser test is opt-in"
)


@pytest.fixture
def browser():
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as p:
        args = ["--disable-gpu", "--disable-dev-shm-usage", "--no-zygote"]
        exe = os.getenv("ROUTELENS_CHROMIUM")
        b = p.chromium.launch(executable_path=exe, args=args)
        yield b
        b.close()


def test_dashboard_interactions(browser, tmp_path):
    from examples.demo import app

    path = export_html(app, tmp_path / "demo.html")
    page = browser.new_page(viewport={"width": 1600, "height": 1000}, accept_downloads=True)
    errors, requests = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda req: requests.append(req.url))
    page.goto(path.as_uri())
    assert page.locator(".route-btn").count() == 8
    assert page.locator(".graph-node").count() == 12
    page.locator("#search").fill("health")
    assert page.locator(".route-btn").count() == 1
    assert page.locator(".graph-node").count() == 1
    page.locator("#search").fill("notfound")
    assert page.locator("#empty").is_visible()
    page.locator("#search").fill("")
    page.locator("#filters").get_by_role("button", name="POST", exact=True).click()
    assert page.locator(".route-btn").count() == 2
    page.locator("#filters").get_by_role("button", name="ALL", exact=True).click()
    page.locator(".route-btn").first.click()
    node = page.locator(".graph-node").filter(has_text="get_database").first
    node.click()
    assert "get_database" in page.locator("#details").inner_text()
    assert "async generator" in page.locator("#details").inner_text()
    page.locator("#index-tab").click()
    assert page.locator(".shared-row").count() == 5
    page.locator(".shared-row").first.get_by_role("button").click()
    assert page.locator("#graph").is_visible()
    page.locator("#theme").click()
    assert page.locator("html").get_attribute("data-theme") == "light"
    with page.expect_download() as download:
        page.locator("#export").click()
    assert json.loads(Path(download.value.path()).read_text())["schema_version"] == 1
    assert not errors
    assert all(not u.startswith(("http:", "https:")) for u in requests)
    page.close()


def test_mobile_and_empty(browser, tmp_path):
    path = export_html(FastAPI(), tmp_path / "empty.html")
    page = browser.new_page(viewport={"width": 390, "height": 844})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(path.as_uri())
    assert page.locator("#empty").is_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors
    page.close()
