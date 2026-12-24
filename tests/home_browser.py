"""Run against info-ark up --no-browser on an idle installation with a model and docs."""
import os
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,executable_path=os.environ.get("CHROME"))
    page=browser.new_page(viewport=dict(width=1240,height=860))
    errors=[]
    def handle(route):
        if route.request.url.startswith(('http://127.0.0.1:1874','data:','blob:')):
            return route.continue_()
        errors.append(route.request.url)
        route.abort()
    page.route('**/*',handle)
    page.on('pageerror',lambda exc:errors.append(str(exc)))
    page.goto('http://127.0.0.1:18740/')
    page.wait_for_selector('.card')
    page.screenshot(path='logs/home.png',full_page=True)
    page.set_viewport_size(dict(width=375,height=810))
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.screenshot(path='logs/mobile.png',full_page=True)
    page.get_by_text('Downloads',exact=True).first.click()
    page.wait_for_selector('#packages .row')
    assert page.locator('#packages button:enabled').count()==0
    page.get_by_text('Home',exact=True).click()
    page.locator('.card').first.click()
    page.wait_for_selector('textarea',timeout=150000)
    page.fill('textarea','Reply with the word OK.')
    page.click('form button')
    page.wait_for_selector('#history p:nth-child(2)',timeout=120000)
    print(page.inner_text('#history')[:150],flush=True)
    page.get_by_text('Home',exact=True).click()
    page.locator('#services .row').first.locator('button').click()
    page.wait_for_selector('#services .row:first-child button.start',timeout=90000)
    page.locator('.card').filter(has_text='Programming').click()
    page.wait_for_selector('#entry h1')
    assert not errors, errors
    browser.close()
