"""Run python test/reader_browser.py with Playwright and Chromium installed."""
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from shutil import which
from threading import Thread

from playwright.sync_api import sync_playwright, expect


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check(browser, base):
    context = browser.new_context(viewport={"width": 1024, "height": 576})
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(8000)
    loc = page.locator
    # Fail just the upstream source. The local analysis must still work.
    context.route("https://www.sefaria.org/**", lambda route: route.abort())

    def go(path):
        page.goto(base + "#/" + path, wait_until="domcontentloaded")

    go("Berakhot/2a/s7")
    expect(loc("#discOk")).to_be_focused()
    for key in ("Tab", "Shift+Tab", "Escape"):
        page.keyboard.press(key)
        expect(loc("#discOk")).to_be_focused()
    loc("#discOk").click()
    expect(loc("#view")).to_be_focused()
    loc("#settingsBtn").click()
    for key in ["Shift+Tab"] + ["Tab"] * 9:
        page.keyboard.press(key)
        assert page.evaluate("document.activeElement.closest('#pfMenu') !== null")
    page.keyboard.press("Escape")
    expect(loc("#settingsBtn")).to_be_focused()
    loc("#settingsBtn").click()
    loc('[data-pm="settings"]').click()
    loc("#discAgain").click()
    expect(loc("#discOk")).to_be_focused()
    loc("#discOk").click()
    expect(loc("#settingsBtn")).to_be_focused()
    print("Notice and menu focus passed")

    def step7():
        expect(loc("#s7.cur")).to_be_visible()
        expect(loc("#stepCounter")).to_contain_text("Step 7 of 19")
        assert page.url.endswith("/s7")

    for state in ("true", "false"):
        step7()
        loc("#bmBtn").click()
        expect(loc("#bmBtn")).to_have_attribute("aria-pressed", state)
        step7()
        page.reload(wait_until="domcontentloaded")
        step7()
        expect(loc("#bmBtn")).to_have_attribute("aria-pressed", state)
    go("Berakhot/61b/s26")
    expect(loc("#s26.cur .sbody > .classic-mark.end:first-child")).to_be_visible()
    go("Berakhot/2a/s14")
    expect(loc("#s14.cur .sbody > .classic-mark.end:first-child")).to_be_visible()
    loc("#bbNext").click()
    expect(loc("#s15.cur")).to_be_visible()
    print("Bookmark, deep link, reload and Classic continuation passed")

    page.evaluate("localStorage.setItem('gc-am3-walk','1')")
    go("Shabbat/50a/ameilus")
    hints = loc('[data-act="hints"]')
    hints.click()
    for w, h in [(320,568), (375,667), (390,844), (844,390), (512,288)]:
        page.set_viewport_size(dict(width=w, height=h))
        page.wait_for_function("""() => {
          const r = s => document.querySelector(s).getBoundingClientRect();
          return r('#amDafWrap').bottom <= r('#amBar').top + 1
            && r('#amDafWrap').height >= Math.min(120,innerHeight * .4);
        }""")
        word = loc('#amDaf [data-i="0"]')
        word.click()
        expect(loc("#amDaf .mark")).to_be_visible()
        expect(loc('[data-act="commit"]')).to_be_in_viewport()
        hints.click()
        print(w, h, "selection passed")
    loc('[data-act="reveal"]').click()
    expect(loc("#amSub")).to_contain_text("1 revealed")
    page.set_viewport_size(dict(width=390, height=844))

    def toggle():
        loc("#settingsBtn").click()
        loc('[data-pm="settings"]').click()
        loc("label:has(#amBare)").click()
        loc("#sheetClose").click()
        expect(loc("#settingsBtn")).to_be_focused()

    toggle()
    page.reload(wait_until="domcontentloaded")
    expect(loc("#amSub")).to_contain_text("Bare")
    expect(hints).to_have_count(0)
    expect(loc('[data-act="reveal"],[data-act="wordmode"]')).to_have_count(0)
    loc('#amDaf [data-i="0"]').click()
    loc('[data-act="commit"]').click()
    page.reload(wait_until="domcontentloaded")
    expect(loc("#amSub")).to_contain_text("1 mark")
    toggle()
    expect(loc("#amSub")).to_contain_text("1 revealed")
    print("Bare mode persistence and progress isolation passed")
    page.set_viewport_size(dict(width=1100, height=760))
    go("Berakhot/2a/daf")
    expect(loc("#dafRetry")).to_be_visible(timeout=20000)
    print("Upstream-only failure passed")
    page.wait_for_function("!!navigator.serviceWorker.controller", timeout=30000)
    context.set_offline(True)
    go("Yoma/30a/s3")
    expect(loc("#retryAmud")).to_be_visible(timeout=20000)
    expect(loc("#dafBody")).to_contain_text("offline", timeout=20000)
    expect(loc("#view")).not_to_contain_text("here is the full text")
    context.set_offline(False)
    loc("#retryAmud").click()
    expect(loc("#s3.cur")).to_be_visible(timeout=20000)
    expect(loc("#retryAmud")).to_have_count(0)
    assert not errors, errors
    print("Service worker offline and whole-amud recovery passed")
    context.close()


if __name__ == "__main__":
    handler = partial(QuietHandler, directory=str(Path(__file__).resolve().parents[1]))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as p:
        Thread(target=server.serve_forever, daemon=True).start()
        check(p.chromium.launch(executable_path=which("chromium")),
              f"http://127.0.0.1:{server.server_port}/")
