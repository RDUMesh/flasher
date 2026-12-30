"""Run against a deployed release with Playwright. No physical port is opened."""
import hashlib, base64, io, zipfile, json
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
        return {getInfo:()=>({usbVendorId:123,usbProductId:100})}
      }}})
    """)
    page.on('pageerror',lambda error:print('JS error',error))
    page.on('console',lambda msg:print(msg.text[:170]) if msg.type=='error' else None)
    if '--preview' in sys.argv:
        from pathlib import Path
        local = json.loads(Path('site/boards.json').read_text())
        published = page.request.get(url+'/boards.json').json()
        page.route(url+'/boards.json',lambda route:route.fulfill(json={k: local[k] for k in published}))
        for filename in ('index.html','app.js','style.css','img/standalone.svg'):
            page.route(url + ('/' if filename=='index.html' else '/'+filename+'*'),
                       lambda route,req,file=filename:route.fulfill(path=Path('site')/file))
    page.goto(url)
    page.wait_for_selector('.board')
    page.evaluate("""async () => {
      const {Dfu} = await import('/lib/dfu.js')
      const {ESPLoader, Transport} = await import('/lib/esp32.js')
      ESPLoader.prototype.main = async function(){ this.chip = {CHIP_NAME:window.chip} }
      ESPLoader.prototype.flashId = ESPLoader.prototype.after = Transport.prototype.disconnect = async () => {}
      ESPLoader.prototype.readFlash = async function(address, length) {
        if (address !== 0x8000 || length !== 4096) throw Error('Wrong partition address')
        return window.partition
      }
      ESPLoader.prototype.writeFlash = async function(options) {
        const file = options.fileArray[0]
        if (file.data[options.eraseAll && window.chip==='ESP32' ? 4096 : 0] !== 0xe9) throw Error('Invalid ESP image')
        window.espWrite = [file.address, options.eraseAll, file.data.length]
      }
      Dfu.forceDfuMode = async () => { window.dfu = true }
      Dfu.prototype.sendImage = async function(image, report) {
        if (window.sendingEraser) {
          window.erased = image.firmware.length
          report(image.firmware.length)
          return
        }
        window.writes++
        report(image.firmware.length)
      }
    }""")
    if '--standalone' in sys.argv:
        from test_standalone import exercise
        exercise(page, url, previous='--previous' in sys.argv)
        browser.close()
        sys.exit(0)
    cascade = '--cascade' in sys.argv
    manifest = page.request.get(url + ('/cascade.json' if cascade else '/manifest.json')).json()
    boards = {k:local[k] for k in published} if '--preview' in sys.argv else page.request.get(url+'/boards.json').json()
    cards = [card for card in page.locator('.board').all() if card.get_attribute('value') in boards]
    assert len(cards) == len(boards)
    assert not page.is_visible('#pair') and not page.is_visible('#installation')
    def visible_ids():
        return page.locator('.board:visible').evaluate_all('rows => rows.map(row => row.value)')
    expected = ['heltec_v4','heltec_t096','pocket_ranger','rak_4631','rak_wismesh_tag','meshtracker_x1','sensecap_t1000e']
    assert [b for b in visible_ids() if b in expected] == expected
    page.fill('#model','rak')
    assert set(visible_ids()) == {key for key in boards if key.startswith('rak_')}
    page.fill('#model','t1000e')
    assert page.locator('.board:visible').count()==1
    page.fill('#model','unknown')
    assert 'No matches' in page.inner_text('#count')
    page.fill('#model','rak 4631')
    page.keyboard.press('Tab')
    page.keyboard.press('Enter')
    assert 'RAK4631' in page.inner_text('#change')
    assert not page.is_visible('#picker')
    assert page.locator("#directory, #area").count() == 0
    page.click('#change')
    assert page.evaluate("Array.from(document.links).every(a=>a.origin===location.origin||a.target==='_blank')")
    for name, digest in manifest['files'].items():
        if name.endswith('.uf2') or name.endswith('-merged.bin'):
            continue
        payload = page.request.get(url+'/firmware/'+manifest.get('folder',manifest['version'])+'/'+name).body()
        assert hashlib.sha256(payload).hexdigest()==digest
        if name.endswith('.zip'):
            with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                app=json.loads(archive.read('manifest.json'))['manifest']['application']
                payload=archive.read(app['bin_file'])
        assert b'us-nc' in payload, name
        for channel in [b'#test',b'#rdumesh']:
            assert channel in payload and base64.b64encode(hashlib.sha256(channel).digest()[:16]) in payload, name
    transfers = 0
    for i, card in enumerate(cards):
        if i: page.click('#change')
        card.click()
        board = card.get_attribute('value')
        chip = boards[board]['chip']
        esp = chip.startswith('ESP32')
        manual = chip == 'uf2'
        assert not page.is_visible('#pair')
        if page.locator('#options input[value=mishmesh]').count():
            assert page.input_value('#options input:checked') == 'mishmesh'
            page.check('#options input[value=meshcore]')
        assert page.input_value('#firmware input:checked') == 'meshcore'
        assert page.locator('#options small').count() == 1
        assert page.locator('#alternate').count() == 0
        if cascade:
            if esp:
                page.select_option('#mode','update')
            if not manual: page.check('#match')
            assert page.locator('#firmware input[value=meshcore], #firmware input[value=cascade]').count() == 2
            page.check('#firmware input[value=cascade]')
            assert page.input_value('#firmware input:checked') == 'cascade'
            assert not page.is_checked('#match') and not page.input_value('#mode')
            page.check('#firmware input[value=meshcore]')
            assert page.input_value('#firmware input:checked') == 'meshcore'
            page.check('#firmware input[value=cascade]')
            assert not page.is_checked('#match') and not page.input_value('#mode')
            assert page.locator('#options strong').all_text_contents()[:2] == ['MeshCore', 'KeyMind Cascade']
            version_label = '#revision option:checked' if page.is_visible('#revision') else '#version'
            assert manifest['version'].split('-')[1] in page.text_content(version_label)
            if not esp:
                assert manifest['version'] in page.get_attribute('#download','href')
        if board == 'pocket_ranger':
            for image in (card.locator('img'), page.locator('#change img')):
                assert image.get_attribute('src') == '/img/pocket_ranger.jpg'
        assert page.is_visible('#ranger') == (board == 'pocket_ranger')
        assert page.is_disabled('#install')
        assert card.locator('img').evaluate('i=>i.naturalWidth>0')
        for width in (320, 390, 768, 1280):
            page.set_viewport_size({'width':width, 'height':850})
            assert page.evaluate('document.body.scrollWidth') == width
        if esp:
            assert page.is_disabled('#match') and not page.is_visible('#download')
            merged = page.request.get(url+'/firmware/'+manifest.get('folder',manifest['version'])+'/'+board+'-merged.bin').body()
            assert hashlib.sha256(merged).hexdigest() == manifest['files'][board+'-merged.bin']
            page.evaluate("chip => {window.chip = chip; window.partition = []; delete window.espWrite}", chip)
            page.select_option('#mode','update')
            page.check('#match')
            page.click('#install')
            page.wait_for_selector('text=Radio storage layout differs')
            assert page.evaluate("window.espWrite === undefined")
            assert not page.is_visible('#pair')
            page.evaluate("bytes => {window.partition = bytes}",list(merged[0x8000:0x9000]))
            for mode, address in [('update',65536), ('new',0)]:
                page.select_option('#mode',mode)
                assert not page.is_visible('#pair') and not page.is_checked('#match')
                assert page.is_visible('#warning') == (mode=='new')
                page.check('#match')
                if mode == 'new':
                    page.once('dialog',lambda d:d.accept())
                page.click('#install')
                page.wait_for_function("document.querySelector('#status').innerText.startsWith('Transfer complete')")
                assert page.is_visible('#pair')
                assert page.locator('a[href^="/usb"]').count()==0
                write = page.evaluate('window.espWrite')
                assert write[:2] == [address,mode=='new'] and write[2]>65536
            print(board, 'update and explicit fresh install verified')
            continue
        href = page.locator('#download').get_attribute('href')
        assert href.endswith('/'+board+'.uf2')
        data = page.request.get(url+href).body()
        assert hashlib.sha256(data).hexdigest() == manifest['files'][board+'.uf2']
        if manual:
            assert not page.is_visible('#install') and not page.is_visible('#pair')
            assert page.is_visible('#download') and page.is_visible('#pico')
            print(board, 'manual download verified')
            continue
        page.check('#match')
        page.click('#dfu')
        page.wait_for_selector('text=Look for the radio’s USB drive')
        assert page.evaluate('window.dfu') and not page.is_visible('#pair')
        page.evaluate('window.erased = 0')
        page.once('dialog', lambda d:d.dismiss())
        page.click('#erase')
        assert page.evaluate('window.erased') == 0
        eraser = boards[board]['erase']
        if not eraser.endswith('.zip'):
            eraser = 'FLASH_ERASE_nrf52_softdevice_' + eraser + '.zip'
        page.once('dialog',lambda d:d.accept())
        page.evaluate("window.sendingEraser = true")
        with page.expect_response(url + '/' + eraser):
            page.click('#erase')
        page.wait_for_selector('text=Erase utility sent')
        page.evaluate("window.sendingEraser = false")
        assert page.evaluate('window.erased') > 0 and not page.is_visible('#pair')
        page.click('#install')
        page.wait_for_function("document.querySelector('#status').innerText.startsWith('Transfer complete')")
        transfers += 1
        assert page.evaluate('writes') == transfers
        assert page.is_visible('#pair')
        assert page.locator('a[href^="/usb"]').count()==0
        print(board, 'verified UF2 and decoded DFU')
    page.click('#change')
    page.locator('.board[value="meshtracker_x1"]').click()
    page.evaluate('window.cancelPort = true')
    page.check('#match')
    page.click('#install')
    page.wait_for_selector('text=No port selected')
    assert not page.is_visible('#pair')
    page.evaluate('window.cancelPort = false')
    page.route('**/*.zip', lambda route: route.fulfill(body='broken'))
    page.check('#match')
    page.click('#install')
    page.wait_for_selector('text=Nothing was written')
    assert page.evaluate('writes') == transfers
    assert not page.is_visible('#pair')
    print('Cancellation and failed integrity check prevented transfer')
    browser.close()
