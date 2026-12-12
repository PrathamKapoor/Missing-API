from __future__ import annotations

import re

from playwright.sync_api import Browser, expect

BASE_URL = "http://127.0.0.1:8000"


def test_hero_first_paint(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        expect(page.locator("h1")).to_have_count(1)
        expect(page.locator("h1")).to_have_text("Could the agent have known?")

        hero = page.locator("section.ma-hero")
        # one dominant action into the walkthrough, a quiet link into the workbench, and the mode disclosure
        cta = hero.get_by_role("link", name="Try the walkthrough")
        expect(cta).to_have_attribute("href", "/judge")
        expect(hero.get_by_role("link", name="Open workbench")).to_have_attribute("href", "/workbench")
        expect(hero.get_by_role("link")).to_have_count(2)
        expect(hero.get_by_text("what your AI could see, what it missed, and which check would have changed the decision")).to_be_visible()
        expect(hero.get_by_text("Recorded mode by default · no API key")).to_be_visible()
        # the example stays one step away, from the navigation
        expect(page.get_by_role("navigation", name="Main").get_by_role("link", name="Example")).to_have_attribute("href", "#example")

        # Nothing drawn over the hero (the ribbon canvas included) may take the button's clicks.
        on_top = cta.evaluate(
            """el => { const r = el.getBoundingClientRect();
                const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
                return el === hit || el.contains(hit); }"""
        )
        assert on_top, "The walkthrough button is covered at its centre"
    finally:
        context.close()


def test_hero_is_full_bleed_with_the_cta_on_first_paint(browser: Browser) -> None:
    for width, height in ((1920, 1080), (1366, 768), (390, 844), (320, 568)):
        context = browser.new_context(viewport={"width": width, "height": height})
        page = context.new_page()
        try:
            page.goto(f"{BASE_URL}/", wait_until="networkidle")
            box = page.locator("section.ma-hero canvas").evaluate(
                """c => { const r = c.getBoundingClientRect();
                    return {left: r.left, right: r.right, cssW: Math.round(r.width), w: c.width, dpr: Math.min(2, devicePixelRatio)}; }"""
            )
            # The ribbon artwork spans the viewport, and its drawing buffer matches its rendered size.
            assert box["left"] == 0 and box["right"] == width, f"{width}px: canvas spans {box['left']}..{box['right']}"
            assert box["w"] == round(box["cssW"] * box["dpr"]), f"{width}px: backing {box['w']} for {box['cssW']} CSS px"
            cta = page.locator("section.ma-hero").get_by_role("link", name="Try the walkthrough")
            expect(cta).to_be_visible()
            bottom = cta.evaluate("el => el.getBoundingClientRect().bottom")
            assert bottom <= height, f"{width}x{height}: the walkthrough button ends at {bottom}px, below the first screen"
        finally:
            context.close()


def test_modules_scroll_and_the_live_preview_is_the_real_workbench(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        section = page.locator("#components")
        section.scroll_into_view_if_needed()
        scroller = section.get_by_role("region", name=re.compile("components, scroll sideways"))
        assert scroller.evaluate("e => e.scrollWidth > e.clientWidth"), "The module cards should overflow into a scroller"
        before = scroller.evaluate("e => e.scrollLeft")
        section.get_by_role("button", name="Next components").click()
        page.wait_for_function("(b) => document.querySelector('.ma-ext__viewport').scrollLeft > b", arg=before)
        # the closing card is the labelled canvas flow, not a static picture
        expect(section.locator(".ma-flow canvas")).to_have_attribute("role", "img")
        expect(section.locator(".ma-flow canvas")).to_have_attribute("aria-label", re.compile("nine components"))

        page.locator("#modes").scroll_into_view_if_needed()
        frame = page.frame_locator(".ma-live iframe")
        expect(frame.get_by_role("heading", level=1)).to_have_text("Who gets the last seat on NV 417?", timeout=10000)
    finally:
        context.close()


def test_example_link_moves_scroll_and_focus(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        page.get_by_role("navigation", name="Main").get_by_role("link", name="Example").click()
        expect(page).to_have_url(re.compile(r"#example$"))
        expect(page.locator("#example")).to_be_in_viewport()
        expect(page.locator("#example")).to_be_focused()
        # the airline case keeps its own entry and its links into the walkthrough and the workbench
        expect(page.locator("#case").get_by_role("link", name=re.compile("run the verifier yourself"))).to_have_attribute("href", "/judge")
    finally:
        context.close()


def test_product_loop_dock_switches_demo(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        dock = page.get_by_role("toolbar", name="Product loop demos")
        buttons = dock.get_by_role("button")
        assert buttons.count() == 5, f"Expected 5 loop steps, got {buttons.count()}"
        caption = page.locator(".ma-feature__caption")
        before = caption.inner_text()

        buttons.nth(3).click()
        expect(buttons.nth(3)).to_have_attribute("aria-pressed", "true")
        for i in (0, 1, 2, 4):
            expect(buttons.nth(i)).to_have_attribute("aria-pressed", "false")
        expect(caption).not_to_have_text(before)
    finally:
        context.close()


def test_component_tabs_and_arrows(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        tabs = page.get_by_role("tablist", name="Component groups").get_by_role("tab")
        assert tabs.count() >= 2
        tabs.nth(1).click()
        expect(tabs.nth(1)).to_have_attribute("aria-selected", "true")
        expect(tabs.nth(0)).to_have_attribute("aria-selected", "false")

        previous = page.get_by_role("button", name="Previous components")
        following = page.get_by_role("button", name="Next components")
        expect(previous).to_be_visible()
        following.click()
        previous.click()
    finally:
        context.close()


def test_results_strip_selects_a_result(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        detail = page.locator(".ma-testimonial")
        detail.scroll_into_view_if_needed()
        before = detail.inner_text()
        # The strip repeats the list to loop; only the middle copy is reachable and exposed.
        cards = page.locator(".ma-people__track .ma-person[tabindex='0']")
        pressed = [cards.nth(k).get_attribute("aria-pressed") for k in range(cards.count())]
        current = pressed.index("true") if "true" in pressed else -1
        target = cards.nth((current + 1) % cards.count())
        target.click()
        expect(target).to_have_attribute("aria-pressed", "true")
        expect(detail).not_to_have_text(before)
    finally:
        context.close()



def test_results_strip_stays_legible_centred_and_keyboard_operable(browser: Browser) -> None:
    for width, height in ((1440, 900), (2560, 1440), (390, 844)):
        context = browser.new_context(viewport={"width": width, "height": height})
        page = context.new_page()
        try:
            page.goto(f"{BASE_URL}/", wait_until="networkidle")
            page.evaluate("document.fonts.ready")
            section = page.locator("#verdicts")
            section.scroll_into_view_if_needed()
            # the subtitle shares the title's centre
            centres = section.evaluate(
                """s => [s.querySelector('h2'), s.querySelector('.ma-heading p')].map(e => { const r = e.getBoundingClientRect(); return (r.left + r.right) / 2; })"""
            )
            assert abs(centres[0] - centres[1]) <= 2, f"{width}px: title centre {centres[0]:.0f}, subtitle centre {centres[1]:.0f}"
            # neighbouring results are not faded away: any edge fade stays within 64px or 12% of the width, whichever is larger (it was 30%)
            fade = section.locator(".ma-people").evaluate(
                """el => { const m = getComputedStyle(el).maskImage || getComputedStyle(el).webkitMaskImage || 'none';
                    if (m === 'none') return 0; const px = [...m.matchAll(/(\\d+(?:\\.\\d+)?)(px|%)/g)].map(x => x[2] === '%' ? +x[1] / 100 * el.clientWidth : +x[1]);
                    return Math.max(0, ...px.filter(v => v < el.clientWidth / 2)); }"""
            )
            assert fade <= max(64, 0.12 * width), f"{width}px: the strip fades {fade:.0f}px in from each side"
            # every visible card's secondary line keeps body-text contrast against the dark card
            low = section.evaluate(
                """s => { const lum = c => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
                    const out = [];
                    for (const c of s.querySelectorAll('.ma-person')) { const r = c.getBoundingClientRect(); const mid = (r.left + r.right) / 2; if (mid < 0.12 * innerWidth || mid > 0.88 * innerWidth) continue;
                      for (const el of c.querySelectorAll('.ma-person__role, .ma-person__handle')) { const fg = getComputedStyle(el).color.match(/[\\d.]+/g).map(Number);
                        const cr = (lum(fg) + 0.05) / (lum([14, 15, 17]) + 0.05); if (cr < 4.5 || +getComputedStyle(c).opacity < 1) out.push(el.textContent + ' ' + cr.toFixed(2)); } }
                    return out; }"""
            )
            assert not low, f"{width}px: low-contrast or dimmed cards: {low}"
            # keyboard selection centres the chosen result in the strip
            cards = section.locator(".ma-people__track .ma-person[tabindex='0']")
            pressed = [cards.nth(k).get_attribute("aria-pressed") for k in range(cards.count())]
            target = cards.nth((pressed.index("true") + 2) % cards.count())
            target.focus()
            page.keyboard.press("Enter")
            expect(target).to_have_attribute("aria-pressed", "true")
            # the strip glides for about half a second; wait for it to settle rather than sleeping a fixed time
            off = 1e9
            for _ in range(30):
                page.wait_for_timeout(100)
                off = target.evaluate(
                    "el => { const r = el.getBoundingClientRect(), v = el.closest('.ma-people').getBoundingClientRect(); return (r.left + r.right) / 2 - (v.left + v.right) / 2; }"
                )
                # offsetLeft and offsetWidth are whole pixels, so allow a few pixels of rounding
                if abs(off) <= 4:
                    break
            assert abs(off) <= 4, f"{width}px: the selected result sits {off:.0f}px off the strip's centre"
        finally:
            context.close()


def test_copy_replay_command(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    context.grant_permissions(["clipboard-read", "clipboard-write"], origin=BASE_URL)
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        field = page.get_by_role("textbox", name="Replay command")
        command = field.input_value()
        assert "missingapi.replay" in command, command
        page.get_by_role("button", name="Copy", exact=True).click()
        expect(page.get_by_role("button", name="Copied")).to_be_visible()
        assert page.evaluate("navigator.clipboard.readText()") == command
    finally:
        context.close()


def test_mobile_menu_carries_the_workbench(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        toggle = page.get_by_role("button", name="Open menu")
        toggle.tap()
        expect(page.get_by_role("button", name="Close menu")).to_have_attribute("aria-expanded", "true")
        sheet = page.locator("#ma-mobile-menu")
        expect(sheet).to_have_attribute("data-open", "true")
        workbench = sheet.locator('a[href="/workbench"]')
        expect(workbench).to_be_visible()
        workbench.tap()
        expect(page).to_have_url(re.compile(r"/workbench$"))
    finally:
        context.close()


def test_reduced_motion_keeps_the_hero_still(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        canvas = page.locator("section.ma-hero canvas")
        expect(canvas).to_have_count(1)
        page.wait_for_timeout(500)
        first = canvas.evaluate("c => c.toDataURL()")
        page.wait_for_timeout(1200)
        assert canvas.evaluate("c => c.toDataURL()") == first, "The hero ribbons moved under reduced motion"
    finally:
        context.close()


def test_320px_no_overflow(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 320, "height": 640}, has_touch=True, is_mobile=True)
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        for position in ("top", "bottom"):
            if position == "bottom":
                page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
                page.wait_for_timeout(300)
            width = page.evaluate("() => document.documentElement.scrollWidth")
            assert width <= 320, f"Expected scrollWidth <= 320 at the {position}, got {width}"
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


def test_no_console_errors_and_back_navigation(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1366, "height": 900})
    page = context.new_page()
    errors: list[str] = []
    page.on("console", lambda msg: errors.append(f"console.{msg.type}: {msg.text}") if msg.type == "error" else None)
    page.on("pageerror", lambda err: errors.append(f"pageerror: {err}"))
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        page.wait_for_timeout(1000)
        page.locator("section.ma-hero").get_by_role("link", name="Open workbench").click()
        expect(page).to_have_url(re.compile(r"/workbench$"), timeout=2000)

        page.go_back(wait_until="networkidle")
        expect(page.locator("h1")).to_have_count(1)
        expect(page.locator("h1")).to_have_text("Could the agent have known?", timeout=2000)
        expect(page.locator("section.ma-hero canvas")).to_have_count(1)
        assert not errors, f"Expected zero console/page errors, got: {errors}"
    finally:
        context.close()


def test_refund_fork_checks_settlement_with_the_verifier(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        example = page.locator("#example")
        expect(example.get_by_role("heading", name="Would you retry the refund?")).to_be_visible()
        expect(example).to_contain_text("Synthetic example")
        expect(example).to_contain_text("The payment processor timed out. The customer is still waiting.")
        expect(example.get_by_role("heading", name="Already paid")).to_be_visible()
        expect(example).to_contain_text("Retrying could pay twice.")
        expect(example.get_by_role("heading", name="Never received")).to_be_visible()
        expect(example).to_contain_text("Doing nothing could leave the customer unpaid.")
        # nothing is claimed as computed before the verifier answers
        expect(example.locator(".ma-refund__resolve").first).to_be_hidden()
        expect(example).not_to_contain_text("Computed by the verifier")
        check = example.get_by_role("button", name="Check settlement")
        check.focus()
        page.keyboard.press("Enter")
        expect(example.get_by_role("button", name="Reset")).to_have_attribute("aria-pressed", "true")
        expect(example.locator(".ma-refund__resolve").nth(0)).to_contain_text("Settled")
        expect(example.locator(".ma-refund__resolve").nth(1)).to_contain_text("Not settled")
        # the claims come from /api/judge/refund: hidden ledger is a gap, the authorised lookup is sufficient
        computed = example.locator(".ma-refund__computed").first
        expect(computed).to_contain_text("Computed by the verifier on this synthetic case")
        expect(computed).to_contain_text("Information gap")
        expect(computed).to_contain_text("Sufficient")
        example.get_by_role("button", name="What if the ledger is down?").click()
        expect(example.locator(".ma-refund__computed").nth(1)).to_contain_text("Unknown")
        expect(example.locator(".ma-refund__computed").nth(1)).to_contain_text("Escalate to payments ops")
        expect(example.get_by_role("link", name=re.compile("Try the interactive walkthrough"))).to_have_attribute("href", "/judge")
    finally:
        context.close()


def test_refund_fork_reports_a_service_failure_and_retries(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 390, "height": 844})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        failing = {"on": True}

        def handle(route):
            if failing["on"]:
                route.fulfill(status=503, body="unavailable")
            else:
                route.continue_()

        page.route("**/api/judge/refund**", handle)
        example = page.locator("#example")
        example.get_by_role("button", name="Check settlement").click()
        # a service failure is not presented as a computed result or as the modelled outage
        expect(example).to_contain_text("didn't answer")
        expect(example).not_to_contain_text("Computed by the verifier")
        failing["on"] = False
        example.get_by_role("button", name="Try again").click()
        expect(example.locator(".ma-refund__computed").first).to_contain_text("Information gap")
        # phones get the vertical fork
        expect(example.locator(".ma-refund__lines--tall")).to_be_visible()
        expect(example.locator(".ma-refund__lines--wide")).to_be_hidden()
    finally:
        context.close()


def test_use_case_selector_switches_by_keyboard_and_reveals_the_check(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        uses = page.locator("#uses")
        expect(uses).to_contain_text("Illustrative use cases")
        expect(uses.get_by_role("heading", name="What would you check first?")).to_be_visible()
        delivery = uses.get_by_role("tab", name="Delivery")
        access = uses.get_by_role("tab", name="Access")
        expect(delivery).to_have_attribute("aria-selected", "true")
        panel = uses.get_by_role("tabpanel")
        expect(panel.get_by_role("heading", name="It says delivered. Where's the parcel?")).to_be_visible()
        expect(panel).to_contain_text("Tracking can't distinguish a locker delivery from a wrong address.")
        check = panel.locator(".ma-uses2__check")
        expect(check).to_be_hidden()
        panel.get_by_role("button", name="What settles it?").click()
        expect(check).to_have_text("Ask the customer to check the locker before sending a replacement.")
        # arrow keys move between situations; the reveal resets for the new one
        delivery.focus()
        page.keyboard.press("ArrowRight")
        expect(access).to_be_focused()
        expect(access).to_have_attribute("aria-selected", "true")
        expect(delivery).to_have_attribute("tabindex", "-1")
        expect(panel.get_by_role("heading", name="Approved yesterday. Still valid today?")).to_be_visible()
        expect(panel).to_contain_text("An approval can outlive the access it granted.")
        expect(panel.locator(".ma-uses2__check")).to_be_hidden()
        page.keyboard.press("Tab")
        page.keyboard.press("Enter")
        expect(panel.locator(".ma-uses2__check")).to_have_text("Check scope and expiry. Ask a reviewer if either is unclear.")
        page.keyboard.press("Shift+Tab")
        page.keyboard.press("Home")
        expect(delivery).to_have_attribute("aria-selected", "true")
    finally:
        context.close()


def test_faq_direct_link_first_answer_open_and_keyboard_toggle(browser: Browser) -> None:
    for width, height in ((1440, 900), (390, 844)):
        context = browser.new_context(viewport={"width": width, "height": height})
        page = context.new_page()
        try:
            page.goto(f"{BASE_URL}/#faq", wait_until="networkidle")
            faq = page.locator("#faq")
            expect(faq).to_be_in_viewport()
            expect(faq).to_be_focused()
            buttons = faq.get_by_role("button")
            first = buttons.first
            expect(first).to_have_text("What does the AI actually add?")
            expect(first).to_have_attribute("aria-expanded", "true")
            expect(faq.get_by_role("region", name="What does the AI actually add?")).to_contain_text("deterministic verifier")
            assert buttons.count() == 7
            stale = faq.get_by_role("button", name="What happens when the data is stale?")
            expect(stale).to_have_attribute("aria-expanded", "false")
            stale.focus()
            page.keyboard.press("Enter")
            expect(stale).to_have_attribute("aria-expanded", "true")
            expect(faq.get_by_role("region", name="What happens when the data is stale?")).to_contain_text("90 seconds")
            page.keyboard.press("Space")
            expect(stale).to_have_attribute("aria-expanded", "false")
        finally:
            context.close()


def test_nav_and_footer_reach_the_faq_and_the_walkthrough(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        nav = page.get_by_role("navigation", name="Main")
        expect(nav.get_by_role("link", name="Walkthrough")).to_have_attribute("href", "/judge")
        nav.get_by_role("link", name="FAQ").click()
        expect(page).to_have_url(re.compile(r"#faq$"))
        expect(page.locator("#faq")).to_be_in_viewport()

        footer = page.locator("footer")
        expect(footer.get_by_role("link", name="FAQ")).to_have_attribute("href", "#faq")
        footer.get_by_role("link", name="Interactive walkthrough").click()
        expect(page).to_have_url(re.compile(r"/judge$"))
        expect(page.locator("h1")).to_be_visible()
    finally:
        context.close()


def test_mobile_menu_carries_the_faq_and_walkthrough(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        page.get_by_role("button", name="Open menu").tap()
        sheet = page.locator("#ma-mobile-menu")
        expect(sheet.locator('a[href="/judge"]')).to_be_visible()
        sheet.locator('a[href="#faq"]').tap()
        expect(page).to_have_url(re.compile(r"#faq$"))
        expect(page.locator("#faq")).to_be_in_viewport()
    finally:
        context.close()


HERO_RED_CENTRE = """c => { const x = c.getContext('2d'); const d = x.getImageData(0, 0, c.width, c.height).data;
    let sx = 0, sw = 0;
    for (let y = 0; y < c.height; y += 3) for (let i = 0; i < c.width; i += 3) { const r = d[(y * c.width + i) * 4]; if (r > 40) { sx += i * r; sw += r; } }
    const k = c.width / c.getBoundingClientRect().width;
    const h = document.querySelector('.ma-hero h1').getBoundingClientRect();
    return { red: sw ? sx / sw / k : -1, title: (h.left + h.right) / 2 }; }"""


def test_hero_artwork_is_centred_on_the_headline(browser: Browser) -> None:
    for width, height in ((1440, 900), (1920, 1080), (390, 844)):
        context = browser.new_context(viewport={"width": width, "height": height})
        page = context.new_page()
        try:
            page.goto(f"{BASE_URL}/", wait_until="networkidle")
            page.evaluate("document.fonts.ready")
            canvas = page.locator("section.ma-hero canvas")
            for _ in range(3):
                page.wait_for_timeout(700)
                m = canvas.evaluate(HERO_RED_CENTRE)
                assert m["red"] >= 0, f"{width}px: no red artwork drawn"
                off = abs(m["red"] - m["title"]) / width
                assert off <= 0.03, f"{width}px: red centre {m['red']:.0f} vs title centre {m['title']:.0f} ({off:.1%} of the width)"
        finally:
            context.close()



def test_more_menu_reaches_the_remaining_sections_by_keyboard(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        nav = page.get_by_role("navigation", name="Main")
        more = nav.get_by_role("button", name="More")
        expect(more).to_have_attribute("aria-expanded", "false")
        more.focus()
        page.keyboard.press("Enter")
        expect(more).to_have_attribute("aria-expanded", "true")
        panel = page.locator("#ma-more-menu")
        expect(panel.get_by_role("link", name="Replay")).to_have_attribute("href", "#replay")
        expect(panel.get_by_role("link", name="GitHub")).to_be_visible()
        page.keyboard.press("Tab")
        expect(panel.get_by_role("link", name="Airline case")).to_be_focused()
        page.keyboard.press("Escape")
        expect(more).to_have_attribute("aria-expanded", "false")
        expect(more).to_be_focused()
        page.keyboard.press("Enter")
        page.keyboard.press("Tab")
        page.keyboard.press("Enter")
        expect(page).to_have_url(re.compile(r"#case$"))
        expect(page.locator("#case")).to_be_in_viewport()
        expect(panel).to_be_hidden()
    finally:
        context.close()


def test_pages_name_the_official_domain_and_a_social_preview(browser: Browser) -> None:
    context = browser.new_context(viewport={"width": 1280, "height": 800})
    page = context.new_page()
    try:
        for path, canonical in (("/", "https://missingapi.mpst.me/"), ("/judge", "https://missingapi.mpst.me/judge"),
                                ("/workbench", "https://missingapi.mpst.me/workbench")):
            page.goto(f"{BASE_URL}{path}", wait_until="networkidle")
            expect(page.locator('link[rel="canonical"]')).to_have_attribute("href", canonical)
            expect(page.locator('meta[property="og:image"]')).to_have_attribute("content", "https://missingapi.mpst.me/og-image.png")
        image = page.request.get(f"{BASE_URL}/og-image.png")
        assert image.ok and image.headers["content-type"].startswith("image/png")
    finally:
        context.close()
