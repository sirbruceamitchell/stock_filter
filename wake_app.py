#!/usr/bin/env python3
import time
from playwright.sync_api import sync_playwright

APP_URL = "https://stockfilter-hn5kpc81ndi.streamlit.app/"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto(APP_URL, wait_until="domcontentloaded", timeout=60000)

    deadline = time.time() + 60
    woke_clicked = False

    while time.time() < deadline:
        # 1. Check for a wake button on the main page or inside any iframe
        if not woke_clicked:
            for frame in page.frames:
                btn = frame.locator(
                    'button:has-text("Yes, get this app back up!"), button:has-text("Wake up")'
                )
                if btn.count() > 0 and btn.first.is_visible():
                    btn.first.click()
                    woke_clicked = True
                    break

        # 2. Check if the live Streamlit app container is visible inside any iframe
        app_ready = any(
            frame.locator('[data-testid="stAppViewContainer"]').count() > 0
            for frame in page.frames
        )
        if app_ready:
            break

        time.sleep(1)

    time.sleep(13)  # Hold WebSocket open briefly so the 12-hour timer resets
    browser.close()

