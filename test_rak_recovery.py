"""Exercise the production picker and real ZIP parser with synthetic serial ports."""
import sys
from playwright.sync_api import sync_playwright
from serial_fixture import mock, simulate_transfer

def exercise(browser, url, role, manifest, setup=None):
    board = 'rak_4631' if role == 'room-server' else 'rak_4631_unified'
    loader = manifest['boards'][board].get('freshBootloader')
    if not loader:
        assert '86ece2b4' not in manifest['version']
        return
    page = browser.new_page()
    if setup:
        setup(page)
    page.add_init_script(mock.replace('VERSION_PLACEHOLDER',manifest['version'].removeprefix(role+'-')))
    page.goto(url+'/?role='+role)
    page.click('.board[value="rak_4631"]')
    assert page.input_value('#variant') == board
    simulate_transfer(page)
    page.evaluate('room => {window.room=room; window.startPid=0x8029; window.chainErase=true}',role=='room-server')
    page.check('#fresh')
    assert page.is_visible('#ble-guide')
    assert page.is_hidden('#replace-filters')
    page.select_option('#revision','previous')
    assert page.is_visible('#ble-guide') == (role == 'repeater')
    page.select_option('#revision','current')
    page.fill('#node','Oak Hill')
    page.fill('#password','testAdmin')
    page.fill('#again','testAdmin')
    page.check('#fresh')
    page.check('#match')
    path = '**/'+loader
    page.route(path,lambda route: route.fulfill(body=b'bad digest'))
    page.click('#install')
    page.wait_for_function("document.querySelector('#status').textContent.includes('Nothing was written')")
    assert page.evaluate('resets===0 && imageModes.length===0')
    page.unroute(path)
    if role=='repeater':
        page.evaluate('window.afterLoaderPrompt=true')
    page.evaluate("window.loaderVersion='0.4.3'")
    page.check('#match')
    page.click('#install')
    if role=='repeater':
        page.wait_for_selector('#handoff')
        assert page.evaluate('imageModes')==[4,2]
        assert page.inner_text('#authorize')=='Reconnect'
        note=page.inner_text('#handoff-note')
        assert 'first update' in note and 'RAK4631' in note and 'Connect' in note
        assert 'bootloader' not in note and 'OTAFIX' not in note
        page.evaluate('''() => {
          const request=navigator.serial.requestPort
          navigator.serial.requestPort=async opts=>{
            navigator.serial.requestPort=request
            throw new DOMException('Canceled','NotFoundError')
          }
        }''')
        page.click('#authorize')
        page.wait_for_selector('text=No radio selected.')
        assert page.evaluate('imageModes')==[4,2]
        page.click('#authorize')
    page.wait_for_selector('#resume')
    assert 'Expected OTAFIX' in page.inner_text('#status'),page.inner_text('#status')
    assert not any(cmd.startswith(('set ','password ')) for cmd in page.evaluate('commands'))
    page.evaluate("window.loaderVersion='OTAFIX2.4.25';window.startPid=0x8029")
    page.evaluate("window.identity='abcdef01'")
    page.click('#resume')
    page.wait_for_function("document.querySelector('#status').textContent.includes('Different radio')")
    assert not any(cmd.startswith(('set ','password ')) for cmd in page.evaluate('commands'))
    page.evaluate("window.identity='3a7f92bc'")
    page.click('#resume')
    page.wait_for_selector('#done')
    assert page.evaluate('imageModes') == [4,2,4]
    assert page.evaluate('[resets,requests,writes]')==[1,5 if role=='repeater' else 4,1]
    assert 'OTAFIX 2.4.25 verified' in page.inner_text('#verified')
    commands = page.evaluate('commands')
    assert commands.index('get bootloader.ver') < commands.index('password testAdmin')
    print(role, 'verified erase, bootloader, application and readback')
    page.close()

if __name__ == '__main__':
    url = sys.argv[1].rstrip('/')
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        request = pw.request.new_context()
        for role in ('repeater','room-server'):
            exercise(browser,url,role,request.get(url+'/'+role+'.json').json())
