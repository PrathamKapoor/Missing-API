"""The next-step button names what its click does, and the click does exactly that."""
from __future__ import annotations

import re

import httpx
from playwright.sync_api import Browser, expect

BASE_URL = "http://127.0.0.1:8000"


def test_next_step_button_names_its_action(browser: Browser) -> None:
    httpx.post(f"{BASE_URL}/api/demo/reset",
               headers={"X-Principal": "qa-runner (synthetic)", "X-Role": "service_owner"}, timeout=30.0).raise_for_status()
    context = browser.new_context(viewport={"width": 1366, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/workbench#case", wait_until="networkidle")
        role = page.get_by_label("Acting as role")
        role.select_option("investigator")
        # The entry screen states the decision and offers its action once, without a separate next-step bar.
        main = page.locator("main")
        # A direct visitor learns what the tool does before the airline case, once, as plain text.
        intro = main.get_by_text("See what an AI agent knew when it made a decision.")
        expect(intro).to_have_count(1)
        expect(main.get_by_text("Decision workbench", exact=True)).to_be_visible()
        assert intro.bounding_box()["y"] < main.get_by_role("heading", level=1).bounding_box()["y"]
        expect(main.get_by_role("heading", level=1)).to_have_text("Who gets the last seat on NV 417?")
        expect(main).to_contain_text("Both passengers need a flight departing before 18:00.")
        expect(page.get_by_role("region", name="Next step")).to_have_count(0)
        expect(main.get_by_role("button", name=re.compile("investigation"))).to_have_count(1)
        expect(main.get_by_role("button", name=re.compile("investigation"))).to_have_accessible_name("Start investigation")

        nav = page.get_by_role("navigation", name="Audit steps")
        nav.get_by_role("button", name=re.compile("Investigation")).click()
        bar = page.get_by_role("region", name="Next step")
        button = bar.get_by_role("button")

        def expect_label(name: str) -> None:
            expect(button).to_have_accessible_name(name, timeout=20000)
            expect(bar.get_by_role("button", name="Go", exact=True)).to_have_count(0)
            expect(bar.get_by_role("button", name="Approve this bundle")).to_have_count(0)

        # A run: as investigator the button starts the investigation, which pauses on the partner question.
        expect_label("Start investigation")
        button.click()
        expect(page.get_by_role("region", name="Open question for an owner")).to_be_visible(timeout=30000)

        # A role switch: the question belongs to the partner steward, so the button says who it switches to.
        expect_label("Act as partner data steward")
        button.click()
        expect(role).to_have_value("partner_steward")
        expect(page).to_have_url(re.compile(r"#investigation$"))
        page.get_by_role("region", name="Open question for an owner").get_by_role(
            "button", name="Confirmed", exact=True).click()

        # Back to the investigator, who resumes; the run then waits for the owners' approval.
        expect_label("Act as investigator")
        button.click()
        expect(role).to_have_value("investigator")
        expect_label("Continue investigation")
        button.click()
        expect(bar).to_contain_text("Approve the change request", timeout=30000)

        # Opening the approval screen is a review, not an approval.
        expect_label("Act as service owner")
        button.click()
        expect(role).to_have_value("service_owner")
        # The switch already opened the approval screen, so the bar offers no button that would do nothing.
        expect(page).to_have_url(re.compile(r"#approval$"))
        expect(button).to_have_count(0)

        # From another screen, the same step opens the approval screen and says so.
        page.get_by_role("navigation", name="Audit steps").get_by_role("button", name=re.compile("Repairs")).click()
        expect_label("Review change request")
        button.click()
        expect(page).to_have_url(re.compile(r"#approval$"))
        expect(page.get_by_role("heading", name="Rehearse and approve")).to_be_visible()
    finally:
        context.close()
