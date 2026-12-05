"""Generate report screenshots with an isolated fake profile (requires Playwright Chromium)."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import httpx
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/ui"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        code = f"import uvicorn; from aiana.ui.engine import GloveEngine; from aiana.ui.server import create_app; uvicorn.run(create_app(GloveEngine(user='studio-demo',root={folder!r})),host='127.0.0.1',port=8766,log_level='error')"
        server = subprocess.Popen(
            [sys.executable, "-c", code],
            cwd=ROOT,
            env=os.environ | {"PYTHONPATH": str(ROOT / "src")},
        )
        try:
            client = httpx.Client(base_url="http://127.0.0.1:8766", timeout=30)
            for _ in range(100):
                try:
                    client.get("/api/status").raise_for_status()
                    break
                except httpx.ConnectError:
                    time.sleep(0.1)

            def post(path, data=None):
                response = client.post("/api" + path, json=data)
                response.raise_for_status()
                return response.json()

            def wait_capture():
                deadline = time.monotonic() + 60
                while client.get("/api/status").json()["mode"] != "idle":
                    if time.monotonic() > deadline:
                        raise TimeoutError("Capture stalled")
                    time.sleep(0.1)

            post("/calibrate")
            wait_capture()
            for name in ("idle", "hello", "point"):
                post("/train/start", {"word": name, "reps": 2})
                wait_capture()
                print("Recorded", name, flush=True)
            post("/process")
            with sync_playwright() as p:
                browser = p.chromium.launch()
                page = browser.new_page(
                    viewport={"width": 1440, "height": 900}, reduced_motion="reduce"
                )
                page.route("https://fonts.googleapis.com/**", lambda route: route.abort())
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto("http://127.0.0.1:8766", wait_until="domcontentloaded")
                page.wait_for_function(
                    "document.getElementById('connection').textContent.includes('Fake glove')"
                )

                def shot(name):
                    page.screenshot(path=str(OUT / name), full_page=True)

                assert "FINISHED" not in page.locator("#home").inner_text()
                assert page.locator("select, input[type=checkbox]").count() == 0
                assert page.locator("#speaker").get_attribute("aria-checked") == "true"
                poses = []
                for gesture in ("open", "fist", "point"):
                    post("/fake/hand", {"gesture": gesture})
                    page.wait_for_timeout(350)
                    poses.append(
                        page.locator('[data-hand="home"] svg path').evaluate_all(
                            "nodes => JSON.stringify(nodes.map(n => n.getAttribute('d')))"
                        )
                    )
                assert len(set(poses)) == 3, "Finger must visibly change across open/fist/point"
                post("/fake/hand", {"gesture": "idle"})
                shot("home.png")
                page.locator("nav button", has_text="Monitor").click()
                page.wait_for_timeout(5200)
                assert not page.locator(".library-card:visible").count()
                assert not page.locator("[data-hand]:visible").count()
                page.locator("#pause").click()
                assert page.locator("#pause").inner_text() == "Resume"
                page.locator("#pause").click()
                page.locator(".channel-chips button").first.click()
                assert (
                    page.locator(".channel-chips button").first.get_attribute("aria-pressed")
                    == "false"
                )
                page.locator(".channel-chips button").first.click()
                shot("monitor.png")
                page.locator("nav button", has_text="Train").click()
                page.locator("#laptop-choice").click()
                assert page.locator("#phrase-field").is_hidden()
                page.locator("#laptop .select-trigger").click()
                page.locator("#laptop-list").get_by_text("Scroll up", exact=True).click()
                page.locator("#confirm-action").click()
                assert page.locator("#confirm-action").get_attribute("aria-checked") == "true"
                page.locator("#speak-choice").click()
                post("/train/start", {"word": "hello", "reps": 7})
                page.wait_for_function("document.getElementById('phase').textContent==='3'")
                shot("train-countdown.png")
                page.wait_for_function("document.querySelector('#segments .done') !== null")
                post("/train/cancel")
                page.get_by_text("Process & train", exact=True).click()
                page.get_by_text("Self-test on your own recordings", exact=True).wait_for()
                shot("train-results.png")
                page.locator("nav button", has_text="Interpret").click()
                post("/interpret/start")
                post("/fake/hand", {"gesture": "hello"})
                page.wait_for_function(
                    "document.getElementById('prediction').textContent==='hello'"
                )
                page.locator("#feed .history-row").first.wait_for()
                assert not page.locator(".library-card:visible").count()
                assert page.locator("#simulate button", has_text="idle").count() == 1
                assert page.locator("#candidates .threshold-marker").count() == 3
                shot("interpret.png")
                page.set_viewport_size({"width": 1280, "height": 800})
                shot("interpret-1280.png")
                page.get_by_role("button", name="Settings", exact=True).click()
                page.locator("#settings").wait_for(state="visible")
                shot("settings-1280.png")
                assert not errors, errors
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    main()
