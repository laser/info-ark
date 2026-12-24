"""Exercise California address search against a running info-ark library."""
import json, os, re
from pathlib import Path
from playwright.sync_api import sync_playwright

folder = Path('library/maps/ca')
counties = json.loads((folder/'counties.json').read_text())
assert len(counties)==58
samples = {}
for index in range(512):
    for street,num,zipcode,city,x,y,code in json.loads((folder/f'points/{index}.json').read_text()):
        if code in samples or not re.fullmatch('[0-9]+',num) or not re.fullmatch('[A-Za-z ]+',street):
            continue
        samples[code] = (f'{num} {street}, CA {zipcode or ""}'.strip(), x, y)
    if len(samples)==58:
        break
assert samples.keys()==counties.keys()
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROME'),args=['--enable-unsafe-swiftshader'])
    page=browser.new_page()
    page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(('http://127.0.0.1:18742/','blob:','data:')) else r.abort())
    page.goto('http://127.0.0.1:18742/#map')
    page.wait_for_selector('#map canvas')
    for code,(query,x,y) in samples.items():
        assert page.evaluate("""async ([q,x,y])=>(await searchAddress(q)).some(h=>!h.estimate && h.x===x && h.y===y)""",[query,x,y]),counties[code]
    print('Offline lookup matched stored coordinates in all 58 counties',flush=True)
    for query,county in [('1 Dr Carlton B Goodlett Pl, San Francisco CA 94102','San Francisco'),
                         ('1000 Broadway, Oakland CA 94607','Alameda')]:
        page.fill('#place',query)
        page.click('#go')
        page.wait_for_function("c=>document.querySelector('#result').textContent.includes(c+' County')",arg=county)
        page.wait_for_function("()=>map.loaded() && map.getZoom()===17 && map.queryRenderedFeatures({layers:['streets']}).length>0")
        print(county,'marker and street rendering OK',flush=True)
    # A range match must never be presented as a verified house.
    page.fill('#place','401 Virginia St Exd, 94710')
    page.click('#go')
    page.wait_for_selector('#matches button',timeout=5000)
    assert 'Estimated street segment' in page.inner_text('#matches')
    page.locator('#matches button').first.click()
    assert 'Estimated street segment' in page.inner_text('#result')
    page.fill('#place','99999999 Missing Example Street, CA 90291')
    page.click('#go')
    page.wait_for_function("()=>document.querySelector('#result').textContent.startsWith('No address found')")
    assert page.locator('.maplibregl-marker').count()==0
    print('Street estimate and missing address OK')
    browser.close()
