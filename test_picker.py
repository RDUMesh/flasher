"""Exercise picker state against synthetic packages, without network or USB."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
from serial_fixture import companion_mock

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
    elif path.endswith('.json'):
        route.abort()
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
    assert not page.is_visible('#revision')
    mesh.update(folder='rdu2-companion-v1', previous=dict(
        folder='rdu1-companion-v1', version='companion-v1', files=files.copy()))
    pick()
    assert not page.is_visible('#revision')
    mesh['previous'].update(version='companion-v0',folder='rdu1-companion-v0')
    pick()
    # Use known IDs independent of the browser fixture's chooser filters.
    usb = page.evaluate('''async () => {
      const {profiles,modeOf}=await import('/nordic-usb.js')
      const tests=[
        ['standard',0x239a,0x002a,0x8029], ['tracker',0x2886,0x0057],
        ['heltec',0x239a,0x0071], ['think',0x239a,0x00da,0x4405],
        ['micro',0x239a,0x00b3], ['wio',0x2886,0x1667,0x1668],
        ['xiao',0x2886,0x0044,0x8044], ['pocket',0x239a,0x0029,0x4405]
      ]
      for(const [name,usbVendorId,boot,app] of tests){
        const mode=usbProductId=>modeOf(profiles[name],{getInfo:()=>({usbVendorId,usbProductId})})
        if(mode(boot)!=='boot'||(app && mode(app)!=='application')||mode(0xffff)) throw Error(name)
      }
      return Object.keys(profiles)
    }''')
    assert all(board['usbProfile'] in usb for board in boards.values() if board['chip']=='nrf52')
    page.select_option('#mode','update')
    page.check('#match')
    page.select_option('#revision', 'previous')
    assert not page.is_checked('#match')
    assert page.is_visible('#downgrade')
    assert '/rdu1-companion-v0/' in page.get_attribute('#download', 'href')
    pick()
    assert page.input_value('#revision') == 'current'
    assert '/rdu2-companion-v1/' in page.get_attribute('#download', 'href')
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
    urls = []
    def transfer(route):
        urls.append(route.request.url)
        route.fulfill(body=payload)
    page.route('**/firmware/**', transfer)
    page.add_init_script(companion_mock)
    page.evaluate('sessionStorage.clear()')
    del boards[target]['cascade']
    version = 'mishmesh-v2.0.0-'+target
    folder = 'rdu1-'+version
    boards[target].update(preferred='mishmesh', mishmesh='joystick',
                          approved={'mishmesh':{'tag':folder}})
    fixtures['mishmesh-'+target+'.json'] = dict(version=version, board=target,
        family='mishmesh', target='joystick', qualified=True, folder=folder, files=files)
    boards[target]['radioHelp'] = {'mishmesh':'Use the joystick to reply on #test.'}
    for profile in ['radio', 'radio-phone']:
        boards[target]['finish']['mishmesh'] = profile
        pick()
        page.evaluate("""async () => {
            const {Dfu} = await import('/lib/dfu.js')
            Dfu.prototype.dfuUpdate = async () => {usePort(appId)}
        }""")
        assert not page.is_visible('#on-radio')
        page.select_option('#mode','update')
        page.check('#match')
        page.click('#install')
        page.wait_for_selector('#on-radio')
        assert urls[-1].endswith('/firmware/'+folder+'/'+target+'.zip')
        assert not page.is_visible('#pair')
        assert page.is_visible('#optional-phone') == (profile == 'radio-phone')
        page.click('#change')
        assert not page.is_visible('#on-radio')
    del boards[target]['mishmesh']
    pick()
    assert page.locator('#options input').count() == 0
    assert not page.is_visible('#setup')
    # Synthetic catalog only. Never make unqualified images available on the host.
    import copy
    original = json.loads((root / 'boards.json').read_text())
    page.evaluate('sessionStorage.clear()')
    for base, variant, family, label in [
        ('lilygo_t_echo_lite','techo_lite_keyshield','solo','KeyShield'),
        ('heltec_v4','v4_tft_chsc6x','wadamesh','TFT with CHSC6x'),
        ('gat562_30s_mesh_kit','gat562_30s_joystick_buzzer','mishmesh','Joystick and buzzer'),
        ('wiotrackerl1','l1_pro','mishmesh',None),
        ('wiotrackerl1eink','l1_eink','mishmesh',None),
        ('heltec_v4','l2_pro','mishmesh',None),
        ('heltec_v4','tdeck','wadamesh',None),
        ('heltec_v4','tdeck_plus','wadamesh',None),
        ('heltec_v4','m9_lr1110','squatch',None),
        ('heltec_v4','pager_sx1262','squatch',None),
    ]:
        board = copy.deepcopy(original[base])
        for key in ('meshcore','cascade'):
            del board[key]
        board.update(preferred=family, reason='Test controls', finish={family:'radio'},
                     radioHelp={family:'Try a reply on the radio.'})
        board[family] = 'fixture'
        if label:
            board.update(parent=base, accessory=label)
        boards[variant] = board
        suffixes = ['.zip','.uf2'] if board['chip']=='nrf52' else ['.bin','-merged.bin']
        version = family+'-v1-'+variant
        board['approved'] = {family: {'tag':'rdu1-'+version}}
        path = family+'-'+variant+'.json'
        fixtures[path] = dict(version=version, folder='rdu1-'+version, board=variant, family=family,
                              qualified=True, target='fixture',files={variant+ext:'a'*64 for ext in suffixes})
        pick(base if label else variant)
        if label:
            assert not page.locator('#options input').count()
            page.select_option('#variant',variant)
        assert checked.input_value() == family
        assert page.locator('#options small').count() == 1
        assert page.locator('#options label').inner_text().splitlines()[1].strip()
        if not label:
            fixtures[path]['target'] = 'wrong-variant'
            pick(variant)
            assert not page.is_visible('#setup')
            fixtures[path]['target'] = 'fixture'
        if label:
            page.select_option('#variant',base)
            assert not page.is_visible('#setup')
            assert not page.is_visible('#on-radio')
    browser.close()
    print('Picker keyboard, restore, fallback, variant and package checks passed')
