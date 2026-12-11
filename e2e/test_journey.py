from __future__ import annotations

import re
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import Browser, expect

BASE_URL = "http://127.0.0.1:8000"

ROLE_BY_LABEL = {
    "Investigator": "investigator",
    "Service owner": "service_owner",
    "Partner data steward": "partner_steward",
    "QA engineer": "qa",
}


def _shot(page, viewport_name: str, filename: str) -> None:
    out_dir = Path("e2e/artifacts") / viewport_name
    out_dir.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(out_dir / filename), full_page=True)


@pytest.mark.parametrize(
    "viewport_name,width,height",
    [
        ("desktop", 1366, 900),
        ("mobile", 390, 844),
    ],
)
def test_full_journey(browser: Browser, viewport_name: str, width: int, height: int) -> None:
    # 1. Reset demo and open "/"
    resp = httpx.post(
        f"{BASE_URL}/api/demo/reset",
        headers={"X-Principal": "qa-runner (synthetic)", "X-Role": "service_owner"},
        timeout=30.0,
    )
    resp.raise_for_status()

    context = browser.new_context(viewport={"width": width, "height": height})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/workbench", wait_until="networkidle")

        h1 = page.locator("h1")
        expect(h1).to_contain_text("Who gets the last seat on NV 417?")
        main = page.locator("main")
        expect(main).to_contain_text("departing before 18:00")
        expect(page.get_by_text("Rebooking rules", exact=True)).to_be_visible()
        investigate_btn = page.get_by_role("button", name="Start investigation")
        expect(investigate_btn).to_be_visible()
        _shot(page, viewport_name, "01-case.png")

        # 2. Investigation & clarifications
        role_select = page.get_by_label("Acting as role")
        role_select.select_option("investigator")
        investigate_btn.click()

        timeline = page.get_by_role("list", name="Investigation steps")
        expect(timeline.locator("li").first).to_be_visible(timeout=20000)

        clarify = page.get_by_role("region", name="Open question for an owner")
        expect(clarify).to_be_visible(timeout=20000)
        next_bar = page.get_by_role("region", name="Next step")
        expect(next_bar).to_contain_text("Answer the partner question")

        role_select.select_option("partner_steward")
        clarify.get_by_role("button", name="Confirmed", exact=True).click()
        expect(clarify).to_have_count(0, timeout=15000)

        role_select.select_option("investigator")
        page.get_by_role("button", name="Continue from the last checkpoint").click()
        expect(next_bar).to_contain_text("Approve the change request", timeout=20000)

        _shot(page, viewport_name, "02-investigation.png")

        # 3. What the agent can see
        nav = page.get_by_role("navigation", name="Audit steps")
        nav.get_by_role("button", name=re.compile("Evidence")).click()
        expect(main).to_contain_text("Visible to reviewers only")

        role_select.select_option("service_owner")
        strips = page.get_by_role("listitem")
        expect(strips.nth(1)).to_be_visible(timeout=15000)
        gap_chip = page.locator(".status", has_text="Information gap")
        expect(gap_chip.first).to_be_visible()
        page.wait_for_function(
            "() => { const els = document.querySelectorAll('.strip[role=listitem]'); return els.length > 0 && Array.from(els).every(el => getComputedStyle(el).opacity === '1'); }",
            timeout=5000,
        )
        _shot(page, viewport_name, "03-finding.png")

        # 4. Repairs compared
        nav.get_by_role("button", name=re.compile("Repairs")).click()
        compare_btn = page.get_by_role("button", name="Compare the permitted repairs")
        if compare_btn.count() > 0 and compare_btn.is_visible():
            compare_btn.click()

        expect(main).to_contain_text("Not allowed by the data owner", timeout=15000)
        expect(main).to_contain_text("Returns the decision itself")
        _shot(page, viewport_name, "04-repairs.png")

        # 5. Rehearse and approve
        rehearse_btn = page.get_by_role("button", name=re.compile("Rehearse", re.I)).first
        rehearse_btn.click()
        expect(main).to_contain_text("Rehearsal passed", timeout=15000)

        role_select.select_option("service_owner")
        page.get_by_role("button", name="Approve this bundle").click()
        expect(main).to_contain_text("Service owner", timeout=10000)

        role_select.select_option("partner_steward")
        page.get_by_role("button", name="Approve this bundle").click()

        role_select.select_option("service_owner")
        release_btn = page.get_by_role("button", name=re.compile("Release", re.I)).first
        release_btn.click()
        expect(main).to_contain_text("Released", timeout=15000)

        id_match_before = re.search(r"(rel-[a-zA-Z0-9_-]+|CR-[a-zA-Z0-9_-]+)", main.inner_text())
        again_btn = page.get_by_role("button", name="Send the release request again")
        again_btn.click()
        page.wait_for_timeout(500)
        if id_match_before:
            expect(main).to_contain_text(id_match_before.group(1))
        _shot(page, viewport_name, "05-approval-released.png")

        # 6. Opposite outcome: withdraw proposal by revealing existing lookup
        nav.get_by_role("button", name=re.compile("Repairs")).click()
        role_select.select_option("service_owner")
        page.get_by_role("button", name="Add it to the agent's inventory").first.click()
        expect(main).to_contain_text("Proposal withdrawn", timeout=15000)

        nav.get_by_role("button", name=re.compile("Approval")).click()
        expect(main).to_contain_text("Approvals that no longer count")
        _shot(page, viewport_name, "06-withdrawn.png")

        # 7. Failure drill
        nav.get_by_role("button", name=re.compile("Investigation")).click()
        role_select.select_option("qa")
        fault_select = page.locator("#fault-src")
        fault_select.select_option("nv_interline_lookup")
        page.get_by_role("button", name="Simulate a timeout").click()
        expect(main).to_contain_text("Source down", timeout=15000)

        nav.get_by_role("button", name=re.compile("Evidence")).click()
        expect(page.locator(".verdict-banner .status")).to_contain_text(re.compile("Unknown", re.I))

        nav.get_by_role("button", name=re.compile("Investigation")).click()
        page.get_by_role("button", name="Restore the source").click()
        expect(page.locator(".notice", has_text="Source down")).to_have_count(0, timeout=15000)
        _shot(page, viewport_name, "07-failure-drill.png")

        # 8. Report
        nav.get_by_role("button", name=re.compile("Report")).click()
        expect(page.locator("pre, code").first).to_be_visible(timeout=15000)
        expect(page.get_by_role("button", name="Download the replay bundle")).to_be_visible()
        _shot(page, viewport_name, "08-report.png")
    finally:
        context.close()
