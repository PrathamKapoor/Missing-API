from __future__ import annotations

import re

import httpx
from playwright.sync_api import Browser, expect

BASE_URL = "http://127.0.0.1:8000"


def _reset_demo() -> None:
    resp = httpx.post(
        f"{BASE_URL}/api/demo/reset",
        headers={"X-Principal": "qa-runner (synthetic)", "X-Role": "service_owner"},
        timeout=30.0,
    )
    resp.raise_for_status()


def test_keyboard_skip_link_and_focus_outlines(browser: Browser) -> None:
    _reset_demo()
    context = browser.new_context(viewport={"width": 1366, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/workbench", wait_until="networkidle")

        # First Tab reaches the skip link
        page.keyboard.press("Tab")
        is_skip = page.evaluate(
            "() => document.activeElement?.classList.contains('skip-link') ?? false"
        )
        assert is_skip, "First Tab should focus .skip-link"

        # Enter moves focus to main
        page.keyboard.press("Enter")
        active_id = page.evaluate("() => document.activeElement?.id ?? ''")
        assert active_id == "main", f"Expected focus on #main, got {active_id!r}"

        # Tab through buttons and verify visible focus outline
        checked_buttons = 0
        for _ in range(30):
            page.keyboard.press("Tab")
            info = page.evaluate(
                """() => {
                    const el = document.activeElement;
                    if (!el) return null;
                    const tag = el.tagName.toLowerCase();
                    const style = window.getComputedStyle(el);
                    return { tag, outlineStyle: style.outlineStyle, outlineWidth: style.outlineWidth };
                }"""
            )
            if info and info["tag"] == "button":
                checked_buttons += 1
                assert info["outlineStyle"] != "none", (
                    f"Focused button has outline-style: none ({info})"
                )
        assert checked_buttons > 0, "Expected to reach at least one button via Tab"
    finally:
        context.close()


def test_reduced_motion_finding_strips(browser: Browser) -> None:
    _reset_demo()
    context = browser.new_context(
        viewport={"width": 1366, "height": 900},
        reduced_motion="reduce",
    )
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/workbench", wait_until="networkidle")
        page.get_by_label("Acting as role").select_option("service_owner")
        page.get_by_role("navigation", name="Audit steps").get_by_role(
            "button", name=re.compile("What the agent can see")
        ).click()

        run_checker = page.get_by_role("button", name="Run the checker")
        if run_checker.count() > 0 and run_checker.is_visible():
            run_checker.click()

        strips = page.get_by_role("listitem")
        expect(strips.first).to_be_visible(timeout=15000)

        styles = strips.evaluate_all(
            """items => items.map(el => {
                const s = window.getComputedStyle(el);
                return { opacity: s.opacity, transform: s.transform };
            })"""
        )
        assert len(styles) > 0
        for st in styles:
            assert st["opacity"] == "1", f"Expected opacity 1 under reduced motion, got {st}"
            assert st["transform"] in ("none", "matrix(1, 0, 0, 1, 0, 0)"), (
                f"Expected no transform under reduced motion, got {st}"
            )
    finally:
        context.close()


def test_narrow_width_320px_no_horizontal_overflow(browser: Browser) -> None:
    _reset_demo()
    context = browser.new_context(viewport={"width": 320, "height": 844})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/workbench", wait_until="networkidle")
        nav = page.get_by_role("navigation", name="Audit steps")
        buttons = nav.get_by_role("button")
        count = buttons.count()
        assert count > 0
        for i in range(count):
            buttons.nth(i).click()
            page.wait_for_timeout(150)
            overflow = page.evaluate(
                "() => ({ sw: document.scrollingElement.scrollWidth, iw: window.innerWidth })"
            )
            assert overflow["sw"] <= overflow["iw"] + 1, (
                f"Horizontal overflow on stage {i}: scrollWidth={overflow['sw']} > innerWidth={overflow['iw']}"
            )
    finally:
        context.close()


def test_contrast_and_status_chips(browser: Browser) -> None:
    _reset_demo()
    context = browser.new_context(viewport={"width": 1366, "height": 900})
    page = context.new_page()
    try:
        page.goto(f"{BASE_URL}/workbench", wait_until="networkidle")

        # Contrast check for body text and .fine text vs effective background
        ratios = page.evaluate(
            """() => {
                function parseRgb(str) {
                    const m = str.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([\\d.]+))?\\)/);
                    if (!m) return null;
                    return [Number(m[1]), Number(m[2]), Number(m[3]), m[4] === undefined ? 1 : Number(m[4])];
                }
                function lum(rgb) {
                    const [r, g, b] = rgb.slice(0, 3).map(v => {
                        const s = v / 255;
                        return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
                    });
                    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
                }
                function contrast(fg, bg) {
                    const l1 = lum(fg), l2 = lum(bg);
                    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
                }
                function effectiveBg(el) {
                    let cur = el;
                    while (cur) {
                        const c = parseRgb(window.getComputedStyle(cur).backgroundColor);
                        if (c && c[3] > 0.1) return c;
                        cur = cur.parentElement;
                    }
                    return [255, 255, 255, 1];
                }
                const body = document.body;
                const bodyFg = parseRgb(window.getComputedStyle(body).color);
                const bodyBg = effectiveBg(body);
                const out = [{ kind: 'body', ratio: contrast(bodyFg, bodyBg) }];

                const fines = Array.from(document.querySelectorAll('.fine')).slice(0, 10);
                for (const el of fines) {
                    const fg = parseRgb(window.getComputedStyle(el).color);
                    const bg = effectiveBg(el);
                    if (fg && bg) out.push({ kind: 'fine', ratio: contrast(fg, bg) });
                }
                return out;
            }"""
        )
        for item in ratios:
            assert item["ratio"] >= 4.5, f"Low contrast for {item['kind']}: {item['ratio']:.2f}"

        # Status chips: each .status element contains a non-empty glyph and a word
        nav = page.get_by_role("navigation", name="Audit steps")
        nav.get_by_role("button", name=re.compile("What the agent can see")).click()
        page.get_by_label("Acting as role").select_option("service_owner")
        run_checker = page.get_by_role("button", name="Run the checker")
        if run_checker.count() > 0 and run_checker.is_visible():
            run_checker.click()
            page.wait_for_timeout(500)

        statuses = page.evaluate(
            """() => Array.from(document.querySelectorAll('.status')).map(el => el.innerText.trim())"""
        )
        for text in statuses:
            assert len(text) > 0, "Empty .status chip"
            has_word = bool(re.search(r"[A-Za-z]{2,}", text))
            has_glyph = bool(re.search(r"[^A-Za-z0-9\\s]", text))
            assert has_word and has_glyph, f"Status chip missing glyph or word: {text!r}"
    finally:
        context.close()
