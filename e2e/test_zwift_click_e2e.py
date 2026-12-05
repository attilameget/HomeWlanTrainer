"""Zwift Click settings section. No Bluetooth scan."""

from __future__ import annotations

import json

from playwright.sync_api import Page, expect

from e2e.helpers import wait_for_home


def test_zwift_click_settings_controls(page: Page, e2e_base_url: str) -> None:
    scanned: list[str] = []

    def _track(request) -> None:  # type: ignore[no-untyped-def]
        if "/api/click/" in request.url:
            scanned.append(request.url)

    page.on("request", _track)

    page.request.post(
        f"{e2e_base_url}/api/trainer/mode",
        data=json.dumps({"mode": "simulated"}),
        headers={"Content-Type": "application/json"},
    )
    status = page.request.get(f"{e2e_base_url}/api/status").json()
    supported = bool(status.get("click_supported"))

    page.reload(wait_until="domcontentloaded")
    wait_for_home(page)
    page.locator('[data-nav="settings"]').click()
    expect(page.locator("#view-settings")).to_be_visible(timeout=10_000)

    section = page.locator("#click-settings")
    if not supported:
        expect(section).to_be_hidden()
    else:
        expect(section).to_be_visible(timeout=10_000)
        expect(page.locator("#btn-click-discover")).to_be_enabled()
        expect(page.locator("#btn-click-connect")).to_be_enabled()
        expect(page.locator("#btn-click-disconnect")).to_be_disabled()
        expect(page.locator("#click-settings-heading")).to_have_text("Zwift Click")
        expect(page.locator("#click-settings p").first).to_contain_text("intensity 5%")

    assert scanned == []
