"""Integration checks with the library running and a Chromium browser."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import os,sys

with sync_playwright() as p:
    exe=os.environ.get('CHROME')
    browser=p.chromium.launch(executable_path=exe,headless=True,args=['--enable-unsafe-swiftshader'])
    page=browser.new_page(viewport={'width':1200,'height':860})
    errors=[]
    page.on('response',lambda r:errors.append((r.status,r.url)) if r.status>=400 else None)
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda m:print(m.text[:200],flush=True) if m.type=='error' else None)
    page.route('**/*',lambda route:route.continue_() if route.request.url.startswith(('http://127.0.0.1:18742/','http://127.0.0.1:18743/','blob:','data:')) else route.abort())
    page.goto('http://127.0.0.1:18742/')
    page.wait_for_function("document.querySelector('#summary').textContent.includes('PDF guides')")
    assert page.locator('.grid a').count()==len(page.request.get('http://127.0.0.1:18742/catalog').json()['pdf'])
    page.click('a[href="#docs"]')
    page.wait_for_selector('#entry h1',timeout=15000)
    for slug,query in [('python~3.12','itertools'),('javascript','Array.prototype.map')]:
        if page.locator('#language').input_value()!=slug:page.select_option('#language',slug)
        page.wait_for_function('s=>slug===s',arg=slug)
        page.fill('#term',query)
        page.locator('#topics button').filter(has_text=query.replace('.prototype.', '.')).first.click()
        assert query.lower() in page.locator('#entry').inner_text().lower()
        print(slug,query,'OK',flush=True)
    page.click('a[href="#map"]')
    for state,city in [('california','Sacramento'),('arizona','Phoenix'),('nevada','Reno'),('oregon','Portland')]:
        if any(x in sys.argv for x in ["california","nevada","arizona","oregon"]) and state not in sys.argv:continue
        if page.locator('#state').input_value()!=state:page.select_option('#state',state)
        page.wait_for_function('q=>places.some(p=>p[0]===q)',arg=city,timeout=10000)
        page.fill('#place',city)
        page.click('#go')
        page.wait_for_function('()=>map.loaded() && map.getZoom()===13 && map.queryRenderedFeatures({layers:["streets"]}).length>0',timeout=30000)
        page.wait_for_timeout(800)
        count=page.evaluate('map.queryRenderedFeatures({layers:["street_labels","place_labels"]}).length')
        print(state,city,page.inner_text('#coords'),count,'labels',flush=True)
        page.screenshot(path=f'logs/{state}.png')
        assert count>0
    if '--wiki' in sys.argv:
        page.goto('http://127.0.0.1:18743/')
        page.wait_for_function("()=>document.body.innerText.includes('Wikipedia')",timeout=20000)
        page.goto('http://127.0.0.1:18743/search?content=wikipedia_en_all_maxi_2026-08&pattern=Sacramento')
        assert page.locator('a[href*="/content/wikipedia"]').count()>0
        page.goto('http://127.0.0.1:18743/content/wikipedia_en_all_maxi_2026-08/Sacramento,_California')
        page.wait_for_function("()=>[...document.images].some(i=>i.naturalWidth>120)",timeout=20000)
        print('Kiwix catalogue, search, article and images OK')
    browser.close()
    # These paths are absent from the publisher's August 2026 ZIM.
    known={(404,'http://127.0.0.1:18743/content/wikipedia_en_all_maxi_2026-08/_mw_/'+name)
           for name in ['ext.testKitchen.js','mediawiki.storage.js']}
    for err in errors:
        if err in known:print('Missing ZIM script:',err)
    assert not set(errors)-known,errors
