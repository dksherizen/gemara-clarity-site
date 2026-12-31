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


def check_saved_words(page, go):
    loc = page.locator
    # Both spellings are identical, even with vowels. Save the second one.
    go("Berakhot/2a/s14")
    second = loc('#s14.cur [data-ph="4"] .fw[data-k="1"]')
    expect(second).to_have_text("פָּרֵישׁ")
    second.click()
    loc("#wfWord [data-x=save]").click()
    loc("#wfWord .wf-mw-open").click()
    expect(loc(".mw-source")).to_have_text("Berachos 2a · Step 14")
    loc(".mw-he").click()

    def check_source(target):
        expect(loc("#stepCounter")).to_contain_text("Step 14 of 19")
        expect(loc(".word-source")).to_have_count(1)
        expect(loc(".pa .word-source")).to_be_focused()
        expect(target).to_be_focused()
        expect(loc("#s14 .classic-mark.end")).to_be_visible()
        page.evaluate("document.fonts.ready")
        expect(target).to_be_in_viewport()
        assert target.evaluate("""el => {
          const r = el.getBoundingClientRect();
          return r.top >= document.querySelector('#topbar').getBoundingClientRect().bottom &&
                 r.bottom <= document.querySelector('#bottombar').getBoundingClientRect().top;
        }""")
        assert "/s14/word/" in page.url

    check_source(second)
    page.set_viewport_size(dict(width=320, height=568))
    page.reload(wait_until="domcontentloaded")
    check_source(second)
    assert loc("#flowBtn").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.set_viewport_size(dict(width=844, height=390))
    page.evaluate("localStorage.setItem('gc2-settings', JSON.stringify({nikud:false, scale:1.3}))")
    page.reload(wait_until="domcontentloaded")
    check_source(second)
    expect(second).to_have_text("פריש")
    page.evaluate("localStorage.removeItem('gc2-settings')")
    page.reload(wait_until="domcontentloaded")
    expect(second).to_be_focused()
    loc("#bbNext").click()
    expect(loc("#s15.cur")).to_be_visible()
    expect(loc(".word-source")).to_have_count(0)
    assert page.url.endswith("/s15")
    page.go_back()
    expect(loc("#mwList")).to_be_visible()
    page.once("dialog", lambda dialog: dialog.accept())
    loc(".mw-del").click()
    expect(loc(".mw-empty")).to_be_visible()

    # Save the first occurrence from Ameilus. Check flashcards, keyboard and mode preference.
    page.set_viewport_size(dict(width=390, height=844))
    go("Berakhot/2a/ameilus")
    loc('#amDaf [data-i="169"]').click(button="right")
    loc("#amWord [data-x=save]").click()
    go("words/cards")
    loc("#mwCard").click()
    loc(".mw-open a").press("Enter")
    first = loc('#s14.cur [data-ph="3"] .fw[data-k="0"]')
    check_source(first)
    assert page.evaluate("JSON.parse(localStorage.getItem('gc2-mode'))") == "ameilus"
    page.go_back()
    expect(loc("#mwK")).to_be_visible()
    loc("#mwK").click()
    expect(loc(".mw-done")).to_be_visible()
    print("Saved word, exact occurrence, reload, Back and flashcards passed")

    # Older records lack coordinates. Keep existing card marks and explain ambiguous matches.
    page.evaluate("""() => {
        const old = ["פריש", "אמר", "קורין"].map(raw => ({raw, id:"Berakhot_2_a"}));
        localStorage.setItem("gc-am3-mywords", JSON.stringify(old));
    }""")
    go("words")
    expect(loc(".mw-st").first).to_have_text("Knew it")
    loc(".mw-source").first.click()
    expect(loc("#s14.cur .pa .word-source")).to_have_count(2)
    expect(loc(".word-matches")).to_contain_text("2 matches")
    second.click()
    loc("#wfWord [data-position]").click()
    expect(loc(".word-matches")).to_have_count(0)
    expect(loc(".word-source")).to_have_count(1)
    loc("#wfWord .wf-mw-open").click()
    expect(loc(".mw-st").first).to_have_text("Knew it")
    loc(".mw-he").first.click()
    check_source(second)
    page.go_back()
    loc(".mw-he").nth(1).click()
    expect(loc("#s5.cur .word-source")).to_be_visible()
    loc(".word-matches a").click()
    expect(loc("#s15.cur .word-source")).to_be_visible()
    go("words")
    loc(".mw-he").nth(2).click()
    expect(loc("#s1.cur .word-source")).to_be_focused()
    expect(loc(".word-matches")).to_have_count(0)
    print("Older saves with one match, duplicates and multiple steps passed")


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

    def colors():
        return loc("#s7.cur .ph").first.evaluate("""row =>
          ['.pa','.pe'].map(s => getComputedStyle(row.querySelector(s)).color)""")

    step7()
    tinted = colors()
    assert tinted[0] == tinted[1]
    loc("#settingsBtn").click()
    loc('[data-pm="settings"]').click()
    for setting in ("kindtext", "colors"):
        toggle_color = loc(f'label:has([data-set="{setting}"])')
        toggle_color.click()
        step7()
        assert all(a != b for a,b in zip(tinted, colors()))
        toggle_color.click()
        step7()
        assert colors() == tinted
    loc("#sheetClose").click()
    step7()
    print("Hebrew and English step colors and position passed")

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
    check_saved_words(page, go)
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
