"""Exercise picker state against synthetic packages, without network or USB."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path('site')
boards = json.loads((root / 'boards.json').read_text())
target = 'wiotrackerl1'
files = {target + ext: 'a'*64 for ext in ['.zip', '.uf2']}
mesh = dict(version='companion-v1', files=files.copy())
cascade = dict(version='cascade-v2', files=files.copy())
fixtures = {'boards.json': boards, 'manifest.json': mesh, 'cascade.json': cascade}


def serve(route):
    path = route.request.url.split('?', 1)[0].split('/', 3)[3] or 'index.html'
    if path in fixtures:
        route.fulfill(json=fixtures[path])
    elif (root / path).is_file():
        route.fulfill(path=root / path)
    else:
        route.abort()


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={'width':320,'height':800})
    page.set_default_timeout(4000)
    page.route('**/*', serve)

    def pick(board=target):
        page.goto('https://preview.invalid/')
        page.click('.board[value=' + board + ']')

    checked = page.locator('#options input:checked')
    pick()
    assert checked.input_value() == 'meshcore'
    page.keyboard.press('ArrowDown')
    assert checked.input_value() == 'cascade'
    pick()
    assert checked.input_value() == 'cascade'
    assert 'cascade-v2' in page.get_attribute('#download','href')
    cascade['files'].pop(target+'.zip')
    pick()
    assert checked.count() == 0 and not page.is_visible('#setup')
    assert 'previous' in page.inner_text('#version')
    page.evaluate('sessionStorage.clear()')
    boards[target]['preferred'] = 'cascade'
    pick()
    assert checked.input_value() == 'meshcore'
    assert 'unavailable' in page.inner_text('#options'), page.inner_text('#options')
    boards[target]['preferred'] = 'meshcore'
    mesh['files'].clear()
    cascade['files'] = files
    pick()
    assert checked.count() == 0 and page.locator('#options input').count() == 1
    page.check('#options input')
    assert page.is_visible('#setup')
    page.click('#change')
    page.click('.board[value=heltec_v4]')
    assert not page.is_visible('#setup')
    # Simulate a qualified on-device build on the same board, using a fake DFU writer.
    import hashlib
    import io
    import zipfile
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as archive:
        archive.writestr('manifest.json', json.dumps({'manifest':{'application':{
            'bin_file':'test.bin', 'dat_file':'test.dat'}}}))
        archive.writestr('test.bin', b'test firmware')
        archive.writestr('test.dat', b'test metadata')
    payload = buf.getvalue()
    files[target+'.zip'] = hashlib.sha256(payload).hexdigest()
    page.route('**/firmware/**', lambda route: route.fulfill(body=payload))
    page.add_init_script("""Object.defineProperty(navigator, 'serial', {
        value:{requestPort:async()=>({})}})""")
    boards[target]['radioHelp'] = {'cascade':'Use the joystick to reply on #test.'}
    for profile in ['radio', 'radio-phone']:
        boards[target]['finish']['cascade'] = profile
        pick()
        page.evaluate("""async () => {
            const {Dfu} = await import('/lib/dfu.js')
            Dfu.prototype.dfuUpdate = async () => {}
        }""")
        assert not page.is_visible('#on-radio')
        page.check('#match')
        page.click('#install')
        page.wait_for_selector('#on-radio')
        assert not page.is_visible('#pair')
        assert page.is_visible('#optional-phone') == (profile == 'radio-phone')
        page.click('#change')
        assert not page.is_visible('#on-radio')
    del boards[target]['cascade']
    pick()
    assert page.locator('#options input').count() == 0
    assert not page.is_visible('#setup')
    browser.close()
    print('Picker keyboard, restore, fallback, variant and package checks passed')
