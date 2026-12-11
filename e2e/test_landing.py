from __future__ import annotations

import re

from playwright.sync_api import Browser, TimeoutError as PlaywrightTimeoutError, expect

BASE_URL = "http://127.0.0.1:8000"


def test_hero_first_paint(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1366, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")

        h1 = page.locator("h1")
        expect(h1).to_have_text("Could the agent have known?", timeout=2000)

        cta = page.get_by_role("link", name="Open the workbench")
        expect(cta).to_have_attribute("href", "/workbench", timeout=2000)

        box = cta.bounding_box()
        assert box is not None, "Expected CTA link 'Open the workbench' to have a bounding box"
        cx = box["x"] + box["width"] / 2
        cy = box["y"] + box["height"] / 2
        is_hit = page.evaluate(
            """({ x, y }) => {
                const el = document.elementFromPoint(x, y);
                const link = el?.closest('a.cta');
                return link?.textContent?.trim() === 'Open the workbench';
            }""",
            {"x": cx, "y": cy},
        )
        assert is_hit, "CTA link 'Open the workbench' should be the topmost element at its centre point"

        secondary = page.get_by_role("link", name="See the last-seat case")
        expect(secondary).to_have_attribute("href", "#case", timeout=2000)
    finally:
        context.close()


def test_pointer_reveals_and_leave_restores(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1366, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")

        scene = page.locator(".orb-scene")
        scene_box = scene.bounding_box()
        assert scene_box is not None, "Expected .orb-scene to have a bounding box"

        target_x = scene_box["x"] + scene_box["width"] / 2 + 0.34 * scene_box["width"]
        target_y = scene_box["y"] + scene_box["height"] / 2
        page.mouse.move(target_x, target_y, steps=12)

        orb = page.locator("figure.orb")
        expect(orb).to_have_attribute("data-mode", "focus", timeout=2000)
        assert page.locator('.node[data-labelled="true"]').count() >= 1, (
            "Expected at least one .node[data-labelled='true'] when hovering middle orbit"
        )
        expect(page.locator('.node[data-selected="true"]')).to_have_count(1, timeout=2000)
        expect(page.locator("#orb-caption")).to_contain_text("→", timeout=2000)

        hero_box = page.locator("section.hero").bounding_box()
        assert hero_box is not None, "Expected section.hero to have a bounding box"
        page.mouse.move(10, hero_box["y"] + hero_box["height"] / 2)

        expect(orb).to_have_attribute("data-mode", "calm", timeout=2000)
        expect(page.locator('.node[data-labelled="true"]')).to_have_count(0, timeout=2000)
    finally:
        context.close()


def test_tap_and_keyboard_expose_component(browser: Browser) -> None:
    mobile_ctx = browser.new_context(
        viewport={"width": 390, "height": 844},
        has_touch=True,
        is_mobile=True,
    )
    mobile_page = mobile_ctx.new_page()
    try:
        mobile_page.goto(f"{BASE_URL}/", wait_until="networkidle")
        inventory_btn = mobile_page.locator("button.node", has_text="Inventory")
        inventory_btn.tap()

        expect(mobile_page.locator("figure.orb")).to_have_attribute("data-mode", "diagram", timeout=2000)
        expect(mobile_page.locator("#orb-caption")).to_contain_text("Inventory → Verifier", timeout=2000)
    finally:
        mobile_ctx.close()

    desktop_ctx = browser.new_context(viewport={"width": 1366, "height": 900})
    desktop_page = desktop_ctx.new_page()
    try:
        desktop_page.goto(f"{BASE_URL}/", wait_until="networkidle")
        reached_label: str | None = None
        for _ in range(30):
            desktop_page.keyboard.press("Tab")
            info = desktop_page.evaluate(
                """() => {
                    const el = document.activeElement;
                    if (!el || !el.classList.contains('node')) return null;
                    return {
                        ariaPressed: el.getAttribute('aria-pressed'),
                        label: el.querySelector('.node-label')?.textContent?.trim() ?? ''
                    };
                }"""
            )
            if info is not None:
                assert info["ariaPressed"] == "true", (
                    f"Expected focused .node to have aria-pressed='true', got {info['ariaPressed']!r}"
                )
                reached_label = info["label"]
                break

        assert reached_label, "Expected Tab navigation to reach a button.node"
        expect(desktop_page.locator("#orb-caption")).to_contain_text(reached_label, timeout=2000)
    finally:
        desktop_ctx.close()


def test_show_architecture_and_reset(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1366, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")

        show_btn = page.get_by_role("button", name="Show architecture")
        show_btn.click()

        arch_btn = page.locator(".orb-controls button.chip").first
        expect(arch_btn).to_have_attribute("aria-pressed", "true", timeout=2000)
        expect(page.locator("figure.orb")).to_have_attribute("data-mode", "diagram", timeout=2000)
        expect(page.locator('.node[data-labelled="true"]')).to_have_count(9, timeout=2000)
        expect(page.locator("line.edge")).to_have_count(8, timeout=2000)

        page.get_by_role("button", name="Reset").click()
        expect(page.locator("figure.orb")).to_have_attribute("data-mode", "calm", timeout=2000)
    finally:
        context.close()


def test_reduced_motion_shows_stable_diagram(browser: Browser) -> None:
    context = browser.new_context(
        viewport={"width": 1366, "height": 900},
        reduced_motion="reduce",
    )
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")

        expect(page.locator("figure.orb")).to_have_attribute("data-mode", "diagram", timeout=2000)
        expect(page.locator("canvas.aurora-canvas")).to_have_count(0, timeout=2000)

        initial_x = page.evaluate(
            "() => Array.from(document.querySelectorAll('.node')).map(el => el.style.getPropertyValue('--x'))"
        )
        page.wait_for_timeout(1000)
        later_x = page.evaluate(
            "() => Array.from(document.querySelectorAll('.node')).map(el => el.style.getPropertyValue('--x'))"
        )
        assert initial_x == later_x, f"Expected node --x values to remain unchanged under reduced motion: {initial_x} != {later_x}"
    finally:
        context.close()


def test_backup_switch_changes_allocation_not_agent_view(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1366, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        case_section = page.locator("#case")
        case_section.scroll_into_view_if_needed()

        expect(page.locator('.record[data-gets="true"] h3')).to_have_text("Tomas Reyes", timeout=2000)
        before_facts = page.locator(".record .fact:not([data-hidden]) dd").all_inner_texts()
        assert len(before_facts) > 0, "Expected visible agent-view facts in #case"

        ines_radio = page.locator('input[name="backup-holder"][value="ines"]')
        ines_radio.focus()
        page.keyboard.press("ArrowRight")

        active_val = page.evaluate(
            "() => ({ name: document.activeElement?.getAttribute('name'), value: document.activeElement?.getAttribute('value') })"
        )
        assert active_val == {"name": "backup-holder", "value": "tomas"}, (
            f"Expected ArrowRight from Ines radio to focus Tomas radio, got {active_val}"
        )

        expect(page.locator('.record[data-gets="true"] h3')).to_have_text("Ines Moreau", timeout=2000)
        after_facts = page.locator(".record .fact:not([data-hidden]) dd").all_inner_texts()
        assert after_facts == before_facts, (
            f"Agent-view facts should not change when switching backup holder: {before_facts} != {after_facts}"
        )
    finally:
        context.close()


def test_lookup_current_versus_lagging(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1366, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        lookup = page.locator("#lookup")
        lookup.scroll_into_view_if_needed()

        expect(lookup).to_contain_text("Enough information", timeout=2000)

        lookup.get_by_label("Lagging behind Coastline").check()
        expect(lookup).to_contain_text("Information gap", timeout=2000)
        expect(lookup.locator('[data-stale="true"]')).to_have_count(1, timeout=2000)
    finally:
        context.close()


def test_320px_no_overflow(browser: Browser) -> None:
    context = browser.new_context(
        viewport={"width": 320, "height": 640},
        has_touch=True,
        is_mobile=True,
    )
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")

        scroll_width = page.evaluate("() => document.documentElement.scrollWidth")
        assert scroll_width <= 320, f"Expected scrollWidth <= 320 at load, got {scroll_width}"

        page.get_by_role("button", name="Show architecture").click()
        expect(page.locator("figure.orb")).to_have_attribute("data-mode", "diagram", timeout=2000)

        scroll_width_after = page.evaluate("() => document.documentElement.scrollWidth")
        assert scroll_width_after <= 320, (
            f"Expected scrollWidth <= 320 after Show architecture, got {scroll_width_after}"
        )

        # Nodes glide to their diagram positions; judge the settled layout, not a frame mid-transition.
        try:
            page.wait_for_function(
                """() => [...document.querySelectorAll('.node, .decision')].every(el => {
                    const r = el.getBoundingClientRect();
                    return r.left >= -0.5 && r.right <= 320.5;
                })""",
                timeout=2000,
            )
        except PlaywrightTimeoutError:
            pass  # reported with coordinates below
        out_of_bounds = page.evaluate(
            """() => {
                const bad = [];
                for (const el of document.querySelectorAll('.node, .decision')) {
                    const r = el.getBoundingClientRect();
                    if (r.left < -0.5 || r.right > 320.5) {
                        bad.push({ cls: el.className, left: r.left, right: r.right });
                    }
                }
                return bad;
            }"""
        )
        assert not out_of_bounds, f"Expected all .node and .decision rects within 0..320, found {out_of_bounds}"
    finally:
        context.close()


def test_routes_and_deep_links(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1366, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        expect(page.locator("h1")).to_have_text("Could the agent have known?", timeout=2000)

        page.goto(f"{BASE_URL}/workbench#approval", wait_until="networkidle")
        page.reload(wait_until="networkidle")
        expect(page).to_have_url(re.compile(r"/workbench#approval$"), timeout=2000)
        expect(page.locator("html")).to_have_attribute("data-view", "workbench", timeout=2000)

        page.goto(f"{BASE_URL}/#approval", wait_until="networkidle")
        expect(page).to_have_url(re.compile(r"/workbench#approval$"), timeout=2000)

        page.goto(f"{BASE_URL}/workbench", wait_until="networkidle")
        page.locator("a.brand").click()
        expect(page).to_have_url(f"{BASE_URL}/", timeout=2000)
        expect(page.locator("h1")).to_have_text("Could the agent have known?", timeout=2000)
    finally:
        context.close()


def test_no_console_errors_and_cta_while_animating(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1366, "height": 900})
    page = context.new_page()
    errors: list[str] = []
    page.on("console", lambda msg: errors.append(f"console.{msg.type}: {msg.text}") if msg.type == "error" else None)
    page.on("pageerror", lambda err: errors.append(f"pageerror: {err}"))
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        page.wait_for_timeout(1500)

        page.get_by_role("link", name="Open the workbench").click()
        expect(page).to_have_url(re.compile(r"/workbench$"), timeout=2000)

        page.go_back(wait_until="networkidle")
        expect(page.locator("h1")).to_have_text("Could the agent have known?", timeout=2000)
        # Aurora mounts only on hardware WebGL2 (headless SwiftShader gets the static gradient); either way, coming
        # back must not leave a second canvas behind.
        background = page.locator("section.hero").get_attribute("data-background")
        expect(page.locator("canvas.aurora-canvas")).to_have_count(1 if background == "aurora" else 0, timeout=2000)

        assert not errors, f"Expected zero console/page errors, got: {errors}"
    finally:
        context.close()
