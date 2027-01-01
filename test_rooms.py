"""Exercise real room packages with simulated USB and radio replies."""
import json
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
from serial_fixture import mock, simulate_transfer

url = sys.argv[1].rstrip('/')
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(args=['--enable-blink-features=WebMCP,WebMCPTesting'])
    page = browser.new_page()
    page.set_default_timeout(16000)
    image = page.request.get(url+'/room-server.json').json()
    page.add_init_script(mock.replace('VERSION_PLACEHOLDER',image['version'].removeprefix('room-server-')))
    page.goto(url+'/?role=room-server')
    page.wait_for_selector('.board')
    def progress():
        state = json.loads(page.evaluate("navigator.modelContextTesting.executeTool('get_provisioning_status','{}')"))
        assert all(secret not in str(state) for secret in ['testAdmin','roomGuest','Oak Hill','3a7f92bc'])
        return state
    simulate_transfer(page)
    targets = page.evaluate("""() => [...document.querySelectorAll('.board')].flatMap(card => {
      card.click()
      const variants = [...document.querySelector('#variant').options].map(o=>o.value)
      document.querySelector('#change').click()
      return variants.length ? variants : [card.value]
    })""")
    assert sorted(targets) == sorted(json.loads(Path('rooms.json').read_text()))
    page.click('.board[value="rak_4631"]')
    assert page.input_value('#variant') == 'rak_4631'
    assert page.locator('#variant option').count() == 2
    assert page.input_value('#guest')=='hello'
    page.click('#hardware-title')
    page.select_option('#variant','rak_4631_ethernet')
    page.select_option('#variant','rak_4631')
    for board,guest in [('rak_4631','hello'),('heltec_v3','roomGuest')]:
        if board=='heltec_v3':
            page.click('#change')
            page.click('.board[value="heltec_v3"]')
            page.evaluate("window.chip='ESP32-S3'")
            page.select_option('#mode','new')
        page.evaluate("window.room=true;window.commands=[];window.policy='> none'")
        page.check('#match')
        assert page.input_value('#guest')=='hello'
        page.fill('#password','testAdmin')
        page.fill('#again','testAdmin')
        page.fill('#node','   ')
        assert page.is_disabled('#install')
        page.fill('#node','Oak Hill')
        page.fill('#guest','testAdmin')
        assert page.is_disabled('#install')
        page.fill('#guest',guest)
        if board=='rak_4631' and page.evaluate('window.room===true'):
            page.check('#fresh')
            assert not page.is_checked('#match')
            page.check('#match')
            page.evaluate('window.chainErase=true; window.startPid=0x8029')
        page.evaluate('window.requests=0;window.openFailures=2;window.closedPort=false')
        page.click('#install')
        page.wait_for_selector('#steps')
        assert not page.is_visible('#actions')
        page.wait_for_function("!document.querySelector('#change').disabled")
        assert page.evaluate('requests===1 && closedPort && openFailures===0')
        assert page.is_visible('#unplug'),page.text_content('#status')
        assert not page.is_visible('#installation')
        assert not page.is_visible('#key')
        assert 'Clock synchronized' in page.inner_text('#verified')
        assert 'Repeater mode is off' in page.inner_text('#verified')
        assert 'testAdmin' not in page.text_content('#done')
        page.click('#technical summary')
        assert page.is_visible('#done'),page.inner_text('#status')
        if board=='rak_4631':
            assert page.evaluate('window.erased>0 && writes===1 && resets===1')
            page.evaluate('window.startPid=0x002a')
        assert 'Oak Hill' in page.inner_text('#result')
        assert 'Repeater mode is off' in page.inner_text('#policy-result')
        assert 'Admin and guest credentials' in progress()['checks']
        commands=page.evaluate('commands')
        assert 'set guest.password '+guest in commands and 'get guest.password' in commands
        assert not any(cmd.startswith(('set repeat','set flood.rule','del flood.rule')) for cmd in commands)
        if image['boards'][board]['gpsControl']:
            assert 'gps advert prefs' in commands and commands.count('gps advert')==2
        assert 'advert.zerohop' in commands
    page.click('#change')
    page.click('.board[value="rak_4631"]')
    page.select_option('#revision','previous')
    page.evaluate("window.room=false")
    page.check('#keep')
    page.check('#match')
    page.evaluate("window.commands=[];window.forwarding='> on'")
    page.click('#install')
    page.wait_for_selector('#resume')
    assert progress()['phase']=='incomplete'
    assert page.evaluate('commands')==['ver','get role']
    page.evaluate("window.room=true;window.commands=[]")
    page.evaluate("v=>window.previousVersion=v",image['previous']['version'].removeprefix('room-server-'))
    page.click('#resume')
    page.wait_for_selector('#done')
    assert progress()['phase']=='verified'
    assert 'Repeater mode is on' in page.inner_text('#verified')
    assert 'password' not in page.inner_text('#verified')
    assert all(c.startswith(('get ','ver','region get','region default')) for c in page.evaluate('commands'))
    # Distinct bootloader handles must pause the chain without replaying erase.
    page.click('#change')
    page.click('.board[value="rak_4631"]')
    page.fill('#node','Oak Hill')
    page.fill('#password','testAdmin')
    page.fill('#again','testAdmin')
    page.check('#fresh')
    page.check('#match')
    page.evaluate('window.previousVersion=null;window.extraBootloader=true;window.chainErase=true;window.writes=0;window.requests=0')
    page.click('#install')
    page.wait_for_selector('#handoff')
    assert page.evaluate('writes===0 && requests===1')
    assert 'continue without erasing again' in page.inner_text('#handoff')
    assert page.input_value('#node')=='Oak Hill'
    page.click('#authorize')
    page.wait_for_selector('#done')
    assert page.evaluate('writes===1 && requests===2')
    # A disconnect after writing the password must never restart provisioning.
    page.click('#change')
    page.click('.board[value="rak_4631"]')
    page.fill('#node','Oak Hill')
    page.fill('#password','testAdmin')
    page.fill('#again','testAdmin')
    page.check('#match')
    page.evaluate("window.previousVersion=null;window.commands=[];window.disconnectAt='get password'")
    page.click('#install')
    page.wait_for_selector('#resume')
    assert progress()['phase']=='incomplete'
    assert page.evaluate("commands.filter(c=>c.startsWith('password ')).length") == 1
    assert not page.is_visible('#unplug')
    print(len(targets),'room targets, Nordic and ESP32 setup and preservation passed')
    browser.close()
