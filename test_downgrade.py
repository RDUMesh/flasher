"""Exercise real production packages with a simulated Nordic transfer."""
import sys
from playwright.sync_api import sync_playwright
from serial_fixture import companion_mock

url = sys.argv[1].rstrip('/')
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={'width': 320, 'height': 800})
    page.add_init_script(companion_mock)
    page.goto(url)
    page.click('.board[value=rak_4631]')
    assert page.locator('#options strong').all_text_contents() == ['MeshCore', 'KeyMind Cascade']
    assert not page.is_visible('#version')
    page.evaluate("""async () => {
        const {Dfu} = await import('/lib/dfu.js')
        Dfu.prototype.sendImage = async function(image, progress) {
            window.written = image.firmware.length
            if(!window.missingStartup) usePort(appId)
            progress(window.written)
        }
    }""")
    for family, name in [('meshcore', 'manifest'), ('cascade', 'cascade')]:
        page.check('#options input[value=' + family + ']')
        current = page.request.get(url + '/' + name + '.json').json()
        assert page.input_value('#revision') == 'current'
        assert page.text_content('#revision option:checked').startswith('Latest stable · ')
        assert page.locator('#revision option').count() == 2
        page.select_option('#revision', 'previous')
        assert page.evaluate('document.body.scrollWidth') == 320
        previous = current['previous']
        assert previous['version'] != current['version']
        assert 'previous' not in previous and previous['folder'] != current['folder']
        prefix = '/firmware/' + previous['folder'] + '/rak_4631'
        assert page.get_attribute('#download', 'href') == prefix + '.uf2'
        page.select_option('#mode','update')
        page.check('#match')
        page.evaluate('missing=>{window.missingStartup=missing; window.requests=window.written=0}',family=='cascade')
        with page.expect_response(url + prefix + '.zip') as response:
            page.click('#install')
        assert response.value.ok
        page.wait_for_function('window.written > 0')
        page.wait_for_selector('#pair')
        assert page.is_visible('#delivery')
        assert page.evaluate('requests')==1
        if family=='cascade':
            assert page.is_visible('#startup') and 'Wait for' in page.inner_text('#disconnect')
            assert 'ready' not in page.inner_text('#delivery-title')
        else:
            assert 'now unplug' in page.inner_text('#disconnect')
        page.click('#again-install')
        print(family, previous['folder'], 'verified')
    page.click('#change')
    page.click('.board[value=tlora_pager]')
    pager = page.request.get(url+'/standalone.json').json()['tlora_pager']['release']
    page.select_option('#revision', 'previous')
    assert 'automatically detects' in page.inner_text('#validation')
    assert pager['previous']['folder'] in page.locator('#package-list a').first.get_attribute('href')
    page.select_option('#revision', 'current')
    assert pager['folder'] in page.locator('#package-list a').first.get_attribute('href')
    browser.close()
