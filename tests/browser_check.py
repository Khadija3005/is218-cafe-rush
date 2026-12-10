"""Run with python tests/browser_check.py after installing Playwright and Chromium."""
import os
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:5783"

with tempfile.TemporaryDirectory() as scratch:
    with subprocess.Popen(
        [sys.executable, "-m", "flask", "--app", "app", "run", "--port", "5783"],
        cwd=ROOT, env={**os.environ, "CAFE_DATABASE": str(Path(scratch) / "browser.sqlite3")},
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    ) as server:
        try:
            for _ in range(60):
                if server.poll() is not None:
                    raise RuntimeError("Flask exited before the browser check. Check port 5783.")
                try:
                    with urllib.request.urlopen(BASE, timeout=0.5):
                        break
                except (TimeoutError, urllib.error.URLError):
                    time.sleep(0.2)
            else:
                raise RuntimeError("Flask did not start on port 5783.")
            with sync_playwright() as playwright:
                channel = os.environ.get("CAFE_BROWSER_CHANNEL")
                browser = playwright.chromium.launch(channel=channel, headless=True)
                page = browser.new_page(viewport={"width": 390, "height": 844})
                original_password = secrets.token_urlsafe(24)
                new_password = secrets.token_urlsafe(24)

                def sign_in(password):
                    page.get_by_label("Username").fill("browser_barista")
                    page.get_by_label("Password", exact=True).fill(password)
                    page.get_by_role("button", name="Sign in").click()

                page.goto(BASE)
                page.get_by_role("link", name="Sign up").click()
                page.get_by_label("Display name").fill("Browser Barista")
                page.get_by_label("Username").fill("browser_barista")
                page.get_by_label("Password", exact=True).fill(original_password)
                page.get_by_role("button", name="Sign up").click()
                expect(page.get_by_text("No rounds yet", exact=False)).to_be_visible()
                page.get_by_role("button", name="Classic game").click()
                for index in range(5):
                    expect(page.get_by_text(f"Order {index + 1} of 5")).to_be_visible()
                    order = page.locator("h1").inner_text()
                    if index < 4:
                        for ingredient in {"Espresso": ["Espresso"], "Latte": ["Espresso", "Milk"],
                                           "Mocha": ["Espresso", "Milk", "Chocolate"]}[order]:
                            page.get_by_label(ingredient, exact=True).check()
                    page.get_by_role("button", name="Serve drink").click()
                expect(page.get_by_role("heading", name="Round complete")).to_be_visible()
                expect(page.get_by_text("80 / 100")).to_be_visible()
                page.get_by_role("link", name="View dashboard").click()
                expect(page.get_by_text("80 / 100")).to_have_count(1)
                page.reload()
                expect(page.get_by_text("80 / 100")).to_have_count(1)
                page.get_by_role("link", name="Account", exact=True).click()
                page.get_by_label("Display name", exact=True).fill("New Barista")
                page.get_by_role("button", name="Save display name").click()
                expect(page.get_by_text("Display name saved.")).to_be_visible()
                page.get_by_label("Current password").fill(original_password)
                page.get_by_label("New password").fill(new_password)
                page.get_by_label("Confirm password").fill(new_password)
                page.get_by_role("button", name="Change password").click()
                expect(page.get_by_text("Sign in with your new password.")).to_be_visible()
                sign_in(original_password)
                expect(page.get_by_text("Username or password is incorrect.")).to_be_visible()
                sign_in(new_password)
                expect(page.get_by_role("heading", name="Welcome, New Barista")).to_be_visible()
                expect(page.get_by_text("80 / 100")).to_have_count(1)
                page.get_by_role("button", name="Sign out").click()
                page.goto(BASE + "/dashboard")
                expect(page).to_have_url(BASE + "/login")
                browser.close()
                print("PASS: mobile viewport signup, round, score persistence, profile, password and logout")
        finally:
            server.terminate()


