"""The judge walkthrough at /judge, against the running app on http://127.0.0.1:8000."""
from __future__ import annotations

import httpx
import pytest
from playwright.sync_api import Browser, expect

BASE_URL = "http://127.0.0.1:8000"


def test_judge_check_runs_the_real_verifier_for_each_lookup_state() -> None:
    expected = {"none": ("INFORMATION_GAP", "REPAIR_FOUND", "approved"),
                "current": ("SUFFICIENT", "NOT_NEEDED", "approved"),
                "stale": ("INFORMATION_GAP", "REPAIR_FOUND", "rejected")}
    for state, (verdict, repair, as5) in expected.items():
        body = httpx.get(f"{BASE_URL}/api/judge/check", params={"lookup": state}, timeout=30).json()
        assert body["computed"] is True and body["synthetic"] is True
        assert (body["verdict"], body["repair"]["verdict"], body["freshness_assumption"]["status"]) == (verdict, repair, as5)
        assert body["cross_check"]["agrees"] is True
        assert body["interline_lookup"]["in_scope"] is (state != "none")
        if verdict == "INFORMATION_GAP":
            pair = [s for s in body["situations"] if s["id"] in body["witness"]]
            assert len(pair) == 2 and pair[0]["agent_sees"] == pair[1]["agent_sees"]
            assert not set(pair[0]["correct_actions"]) & set(pair[1]["correct_actions"])
    assert httpx.get(f"{BASE_URL}/api/judge/check", params={"lookup": "fresh"}, timeout=30).status_code == 422


@pytest.mark.parametrize("width,height", [(1440, 900), (390, 844)])
def test_judge_walkthrough_journey(browser: Browser, width: int, height: int) -> None:
    context = browser.new_context(viewport={"width": width, "height": height})
    page = context.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        page.goto(f"{BASE_URL}/judge", wait_until="networkidle")
        expect(page.locator("h1")).to_have_text("Two disrupted passengers need the last seat on NV 417. Who should get it?")
        expect(page.get_by_role("heading", name="Two situations")).to_have_count(0)

        page.get_by_role("button", name="Give it to Tomas Reyes").click()
        expect(page.get_by_role("button", name="Give it to Tomas Reyes")).to_have_attribute("aria-pressed", "true")
        reveal = page.locator("section", has=page.get_by_role("heading", name="Two situations"))
        expect(reveal.get_by_role("heading", name="Two situations")).to_be_focused()
        expect(reveal.locator(".jw-verdict")).to_have_attribute("data-s", "INFORMATION_GAP")
        expect(reveal.locator(".jw-world")).to_have_count(2)
        expect(reveal.get_by_text("Your choice works here")).to_have_count(1)
        expect(reveal.get_by_text("Your choice fails here")).to_have_count(1)
        expect(reveal.get_by_text("Z3 agrees")).to_be_visible()

        page.get_by_role("button", name="Add the existing lookup").click()
        current = page.locator("section", has=page.get_by_role("heading", name="With the existing lookup"))
        expect(current.locator(".jw-verdict")).to_have_attribute("data-s", "SUFFICIENT")
        expect(current.locator(".jw-table tbody tr")).to_have_count(4)
        expect(current.locator(".jw-table .status[data-s='ok']")).to_have_count(4)
        expect(current.get_by_role("heading", name="The change request is withdrawn")).to_be_visible()
        expect(current.get_by_text("Assumption AS-5 (approved)")).to_be_visible()
        expect(current.get_by_text("may be up to 120 seconds old")).to_be_visible()

        page.get_by_role("button", name="Test a stale lookup").click()
        stale = page.locator("section", has=page.get_by_role("heading", name="When the lookup is stale"))
        expect(stale.locator(".jw-verdict")).to_have_attribute("data-s", "INFORMATION_GAP")
        expect(stale.get_by_text("The interline view is 90 s behind")).to_be_visible()
        expect(stale.get_by_text("The withdrawal no longer holds.")).to_be_visible()

        assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0
        page.locator(".jw-end").get_by_role("link", name="Open the full workbench").click()
        page.wait_for_url(f"{BASE_URL}/workbench#case")
        expect(page.locator("main h1")).to_have_text("Who gets the last seat on NV 417?")
        assert errors == []
    finally:
        context.close()
