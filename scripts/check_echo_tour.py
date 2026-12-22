"""Run against the compiled, running ECHO HUD with the installed Edge browser.

Use a temporary browser context. Read only the public voice prompts from the
API, never the transcript, and never open the microphone or alter a profile.
"""

from urllib.parse import urlsplit

from playwright.sync_api import Page, Route, expect, sync_playwright

HUD = "http://localhost:8000/ultron?app=1"


def button(page: Page, label: str):
    return page.get_by_role("button", name=label, exact=True)


def check_tour(page: Page, enrolled: bool | None) -> None:
    """None simulates a failed voice request. Both enrollment states use real lines."""
    tour = page.locator(".jv-tour")
    count = tour.locator(".jv-tour-count")
    for index in range(1, 7):
        expect(count).to_contain_text(f"Step {index} of 6")
        if index == 5:
            expect(tour).to_contain_text("continue without recording")
            if enrolled is None:
                expect(tour).to_contain_text("unavailable")
            else:
                lines = tour.locator(".jv-voice-line")
                expect(lines).to_have_count(3)
                assert all("Hey ECHO" in s for s in lines.all_text_contents())
                expect(button(page, "Reset my voice")).to_have_count(int(enrolled))
        assert not any(s in tour.inner_text().lower() for s in ("ultron", "altron", "weather"))
        advance = button(page, "Next" if index < 6 else "Finish")
        expect(advance).to_be_in_viewport(ratio=1)
        if index == 6:
            button(page, "Back").click()
            expect(count).to_contain_text("Step 5 of 6")
            button(page, "Next").click()
            expect(count).to_contain_text("Step 6 of 6")
        advance.click()
    expect(tour).to_have_count(0)
    assert page.evaluate("localStorage.getItem('ultron.toured')") == "1"


def main() -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 720})
        page = context.new_page()
        writes = []
        errors = []
        page.on("pageerror", lambda error: errors.append(error.name))

        def local_only(route: Route):
            request = route.request
            path = urlsplit(request.url).path
            if not request.url.startswith("http://localhost:8000/"):
                return route.abort()
            if path == "/v1/ultron/voice":
                if request.method != "GET":
                    writes.append(request.method)
                    return route.abort()
                if enrolled is None:
                    return route.fulfill(status=503)
                data = route.fetch().json()
                return route.fulfill(json={**data, "enrolled": enrolled})
            if path.startswith("/v1/"):
                return route.fulfill(status=204)
            return route.continue_()

        context.route("**/*", local_only)
        context.add_init_script("""window.micRequests = 0;
            navigator.mediaDevices.getUserMedia = async () => {
              window.micRequests++;
              throw new Error('No mic in tour tests');
            };""")
        enrolled = False
        page.goto(HUD)
        check_tour(page, enrolled)
        assert page.evaluate("window.micRequests") == 0
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        page.close()
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(error.name))
        response = page.goto(HUD)
        assert response and not response.from_service_worker
        expect(button(page, "Settings")).to_be_visible()
        expect(page.locator(".jv-tour")).to_have_count(0)
        print("PASS  No voice profile, Back, Finish, then reopen on the live HUD")

        page.set_viewport_size({"width": 400, "height": 460})
        for enrolled in (True, None):
            button(page, "Settings").click()
            button(page, "Replay the setup tour").click()
            check_tour(page, enrolled)
        print("PASS  Replay, small window, saved profile and unavailable voice service")

        button(page, "Settings").click()
        button(page, "Record my voice").click()
        expect(page.locator(".jv-tour-count")).to_contain_text("Step 5 of 6")
        button(page, "Next").click()
        button(page, "Finish").click()
        expect(page.locator(".jv-tour")).to_have_count(0)
        # Clear only this temporary context's tour flag to exercise first-run Skip.
        page.evaluate("localStorage.removeItem('ultron.toured')")
        page.reload()
        button(page, "Next").press("Space")
        expect(page.locator(".jv-tour-count")).to_contain_text("Step 2 of 6")
        button(page, "Skip setup").click()
        expect(page.locator(".jv-tour")).to_have_count(0)
        assert page.evaluate("localStorage.getItem('ultron.toured')") == "1"
        button(page, "Settings").click()
        button(page, "Replay the setup tour").click()
        page.keyboard.press("Escape")
        expect(page.locator(".jv-tour")).to_have_count(0)
        assert page.url == HUD
        assert page.evaluate("window.micRequests") == 0
        assert not writes and not errors, (writes, errors)
        print("PASS  Direct voice setup, Space, Skip, Escape, no voice writes or errors")
        browser.close()


if __name__ == "__main__":
    main()
