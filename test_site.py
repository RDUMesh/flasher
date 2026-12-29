"""Run against a deployed release with Playwright. No physical port is opened."""
import hashlib
import sys
from playwright.sync_api import sync_playwright

url = sys.argv[1].rstrip('/')
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    page.set_default_timeout(15000)
    page.add_init_script("""
      window.writes = 0
      Object.defineProperty(navigator, 'serial', {value: {requestPort:async () => {
        if (window.cancelPort) throw new DOMException('Cancelled','NotFoundError')
        return {}
      }}})
    """)
    page.goto(url)
    page.wait_for_selector('.board')
    page.evaluate("""async () => {
      const {Dfu} = await import('/lib/dfu.js')
      Dfu.prototype.sendImage = async function(image, report) {
        if (image.firmware.length < 65536) throw Error('empty image')
        window.writes++
        report(image.firmware.length)
      }
    }""")
    manifest = page.request.get(url + '/manifest.json').json()
    assert page.locator('.board').count() == 4
    assert page.evaluate("Array.from(document.links).every(a=>a.origin===location.origin||a.target==='_blank')")
    for i, card in enumerate(page.locator('.board').all()):
        card.click()
        board = card.locator('input').get_attribute('value')
        assert page.is_disabled('#install')
        assert card.locator('img').evaluate('i=>i.naturalWidth>0')
        for width in (320, 390, 768, 1280):
            page.set_viewport_size({'width':width, 'height':850})
            assert page.evaluate('document.body.scrollWidth') == width
        href = page.locator('#download').get_attribute('href')
        assert href.endswith('/'+board+'.uf2')
        data = page.request.get(url+href).body()
        assert hashlib.sha256(data).hexdigest() == manifest['files'][board+'.uf2']
        page.check('#match')
        page.click('#install')
        page.wait_for_function("document.querySelector('#status').innerText.startsWith('Transfer complete')")
        assert page.evaluate('writes') == i + 1
        print(board, 'verified UF2 and decoded DFU')
    page.evaluate('window.cancelPort = true')
    page.check('#match')
    page.click('#install')
    page.wait_for_selector('text=No port selected')
    page.evaluate('window.cancelPort = false')
    page.route('**/*.zip', lambda route: route.fulfill(body='broken'))
    page.check('#match')
    page.click('#install')
    page.wait_for_selector('text=Nothing was written')
    assert page.evaluate('writes') == 4
    print('Cancellation and failed integrity check prevented transfer')
    browser.close()
