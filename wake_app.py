#!/usr/bin/env python3
import time
from playwright.sync_api import sync_playwright

APP_URL = "https://stockfilter-hn5kpc81ndi.streamlit.app/"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto(APP_URL, wait_until="networkidle", timeout=60000)

    # If the app is asleep, click the wake button and wait for the app container
    wake_btn = page.get_by_role("button", name="Yes, get this app back up!")
    if wake_btn.is_visible():
        wake_btn.click()
        page.wait_for_selector('[data-testid="stAppViewContainer"]', timeout=60000)

    time.sleep(13)  # Hold WebSocket open briefly so the 12-hour timer resets
    browser.close()

