"""Browser check against a built site. Uses a simulated serial port only."""
import sys
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

from serial_fixture import mock, simulate_transfer

with sync_playwright() as p:
    url=sys.argv[1].rstrip('/')
    browser=p.chromium.launch()
    page=browser.new_page()
    page.set_default_timeout(16000)
    image = page.request.get(url+'/repeater.json').json()
    if '--previous' in sys.argv:
        image = image['previous']
    version = image['version'].removeprefix('repeater-')
    page.add_init_script(mock.replace('VERSION_PLACEHOLDER',version))
    dialogs=[]
    def accept(dialog):
        dialogs.append(dialog.message)
        dialog.dismiss()
    page.on('dialog',accept)
    page.on('pageerror',lambda e:print(e,flush=True))
    if '--preview' in sys.argv:
        for filename in ('index.html','app.js','catalog.js','repeater.js','style.css','img/repeater.svg'):
            import re
            path = url + ('/?role=repeater' if filename=='index.html' else '/'+filename)
            page.route(re.compile('^'+re.escape(path)+r'(?:[?].*)?$'),
                       lambda route,req,file=filename:route.fulfill(path=Path('site')/file))
    page.on('console',lambda msg:print(msg.text[:110],flush=True) if msg.type=='error' else None)
    page.goto(url+'/?role=repeater')
    page.wait_for_selector('.board')
    catalog=json.loads(Path('repeaters.json').read_text())
    targets=page.evaluate("""() => {
      const targets=[]
      for (const card of document.querySelectorAll('.board')) {
        card.click()
        const variants=document.querySelector('#variant')
        if (variants.options.length) targets.push(...Array.from(variants.options,o=>o.value))
        else targets.push(card.value)
        document.querySelector('#change').click()
      }
      return targets
    }""")
    assert sorted(targets)==sorted(catalog)
    for search in ('4631','RAK 4631','rak4631','RAK13800','RAK15001'):
        page.fill('#model',search)
        assert page.locator('.board:visible').count()==1
    page.click('.board:visible')
    assert page.input_value('#variant')=='rak_4631_unified'
    assert not page.is_visible('#variant')
    page.click('#hardware-title')
    assert page.locator('#variant option').count()==6
    for target in page.locator('#variant option').evaluate_all('options=>options.map(o=>o.value)'):
        page.select_option('#variant',target)
        for revision in ['previous','current']:
            page.select_option('#revision',revision)
            page.check('#keep')
            assert 'OTAFIX 2.4.25' in page.inner_text('#ble-guide')
            assert page.is_visible('#ble-guide')
    page.check('#match')
    page.select_option('#variant','rak_4631_ethernet')
    assert not page.is_checked('#match')
    assert 'RAK13800' in page.inner_text('#change')
    page.click('#change')
    assert not page.is_visible('#installation')
    page.fill('#model','SenseCAP Solar')
    assert page.locator('.board:visible').count()==1
    page.fill('#model','')
    simulate_transfer(page)
    downloads=[]
    page.on('request',lambda r: downloads.append(r.url))
    for board in ['rak_4631','heltec_v3']:
        page.click('.board[value="'+board+'"]')
        assert not page.is_visible('#firmware')
        if '--previous' in sys.argv:
            page.select_option('#revision', 'previous')
            assert version.split('-')[0] in page.text_content('#revision option:checked')
        if board=='heltec_v3':
            page.evaluate("window.chip='ESP32-S3'")
            page.select_option('#mode','new')
        page.check('#match')
        assert not dialogs
        if board=='heltec_v3':
            page.evaluate("window.rules=[];window.wildcard='* except-text'")
        if '--previous' in sys.argv or board=='heltec_v3':
            assert page.is_hidden('#replace-filters')
        else:
            page.check('#replace-filters')
            page.check('#fresh')
            assert page.is_hidden('#replace-filters') and not page.is_checked('#replace-filters')
            page.uncheck('#fresh')
            assert page.is_visible('#replace-filters') and not page.is_checked('#replace-filters')
            page.check('#replace-filters')
            page.check('#match')
        page.fill('#node','bad/name')
        assert 'Start the name' in page.inner_text('#node-error')
        page.fill('#node','' if board=='rak_4631' else 'Oak Hill')
        page.fill('#password','1234567890123456')
        assert '15 characters' in page.inner_text('#password-error')
        page.fill('#password','abc123')
        page.fill('#again','abc123')
        assert page.is_disabled('#install') and page.is_disabled('#erase')
        assert 'Add 2 more characters' in page.inner_text('#password-error')
        assert page.get_attribute('#password','aria-invalid')=='true'
        page.fill('#password','abc1234')
        assert 'Add 1 more character.' in page.inner_text('#password-error')
        page.fill('#password','abc12345')
        assert 'do not match' in page.inner_text('#again-error')
        assert page.is_disabled('#install') and page.is_disabled('#erase')
        page.fill('#again','abc12345')
        assert page.inner_text('#password-error')==''
        assert page.is_enabled('#install')
        if board=='rak_4631':
            assert not page.locator('#gps-option').count()
            page.evaluate("window.policy='> none';window.gpsState='GPS unavailable'")
            assert not page.is_visible('#dfu')
            assert page.is_visible('#auto-dfu')
            page.evaluate('window.sendingEraser=true')
            page.click('#erase')
            page.wait_for_selector('text=Erase utility sent')
            page.evaluate('window.sendingEraser=false')
            assert page.evaluate('window.erased')>0
            assert page.evaluate('resets')==0
            assert page.is_checked('#match') and page.is_enabled('#install')
            assert not page.input_value('#node')
            assert page.input_value('#again')==page.input_value('#password')

        page.evaluate('window.commands=[]')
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
        page.click('#technical summary')
        if board=='rak_4631':
            assert any(url.endswith('/rak_4631_unified.zip') for url in downloads)
            commands=page.evaluate('commands')
            assert 'gps advert prefs' in commands and 'gps advert' in commands
            assert 'set gps clock' not in commands and 'get gps' in commands
            assert page.evaluate("window.policy") == '> prefs'
            assert page.text_content('#status')=='Setup complete. No GPS clock detected.'
            assert not page.is_visible('#resume')
            assert page.inner_text('#gps-result')=='Adverts use saved coordinates when set.'
            page.evaluate('window.rejectCommand=null;window.gpsState=null')
        name='RDU-3A7F92BC' if board=='rak_4631' else 'Oak Hill'
        assert page.evaluate('radioName')==name
        assert page.inner_text('#result')==name
        assert page.evaluate('commands').index('set name '+name)<page.evaluate('commands').index('advert.zerohop')
        assert page.inner_text('#time-result').startswith('Clock verified')
        assert page.is_visible('#policy-result')
        assert ('Eight rules' in page.inner_text('#policy-result'))==('--previous' not in sys.argv)
        assert 'del flood.rule all' not in page.evaluate('commands')
        assert not dialogs
        if board=='heltec_v3' and '--previous' not in sys.argv:
            assert page.evaluate('JSON.stringify(rules)===JSON.stringify(factory.readback)')
        assert sum(c.startswith('time ') for c in page.evaluate('commands'))==1
        print(board,name,page.inner_text('#status'),flush=True)
        assert page.is_visible('#done') and not page.is_visible('#pair')
        assert page.evaluate('commands').count('advert.zerohop')==1
        assert page.evaluate('commands.at(-1)')=='advert.zerohop'
        assert 'Zero-hop announcement queued' in page.inner_text('#announcement')
        assert not page.input_value('#password')
        assert not set(page.evaluate('commands')).intersection(['advert','clock sync','gps sync'])
        page.click('#change')
    assert not any(c.startswith('set radio ') for c in page.evaluate('commands'))
    page.click('.board[value="rak_4631"]')
    if '--previous' in sys.argv:
        page.select_option('#revision', 'previous')
    page.check('#keep')
    page.check('#match')
    page.evaluate("window.expectUpdateLoader=true;window.imageModes=[];window.commands=[];window.rejectCommand='get role'")
    page.click('#install')
    page.wait_for_selector('#resume')
    assert not page.is_visible('#done')
    assert page.evaluate('imageModes')==[2,4]
    assert page.evaluate('commands')==['ver','get role']
    page.evaluate("window.rejectCommand=null;window.radioValue='910.5250244,62.5,7,6'")
    page.click('#resume')
    page.wait_for_function("document.querySelector('#status').textContent.includes('Radio preset mismatch')")
    text=page.inner_text('#status')
    assert text.count('Setup incomplete.')==1 and '7,6' in text
    page.evaluate("window.radioValue='910.525,62.5,7,5'")
    page.click('#resume')
    page.wait_for_selector('#done')
    assert not any(c.startswith(('set ','password ','del ','advert','time ')) for c in page.evaluate('commands'))
    assert page.evaluate('radioName')=='Oak Hill'
    print('Wrong role, retry and preservation passed')

    if '--previous' not in sys.argv:
        page.click("#change")
        page.click('.board[value="rak_4631"]')
        page.check('#keep')
        assert page.is_hidden('#node')
        page.check('#replace-filters')
        page.check('#match')
        page.evaluate("""async () => {
            window.commands=[]; window.imageModes=[]; window.erased=false
            window.startPid=0x8029; window.wildcard='* except-text'
            window.rules=[]; delete window.regions.rdu
            const {Dfu}=await import('/lib/dfu.js')
            const touch=Dfu.forceDfuMode
            Dfu.forceDfuMode=async port=>{
                Dfu.forceDfuMode=touch
                window.ambiguous=true
                reenumerate(0x002a)
            }
            const request=navigator.serial.requestPort
            navigator.serial.requestPort=async options=>{
                if(window.ambiguous){
                    if(!options.filters.some(f=>f.usbProductId===0x8029))throw Error('Application excluded')
                    reenumerate(0x8029)
                }
                return request(options)
            }
        }""")
        page.click('#install')
        page.click('#authorize')
        page.wait_for_selector("#done:visible, #resume:visible")
        assert page.is_visible("#done"),page.evaluate("[document.querySelector('#status').textContent, imageModes,commands.slice(-5)]")
        assert page.evaluate('imageModes')==[2,4]
        assert page.evaluate('radioName')=='Oak Hill'
        assert page.evaluate("JSON.stringify(rules)===JSON.stringify(factory.readback) && wildcard==='* F'")
        writes=[c for c in page.evaluate('commands') if not c.startswith(('get ','ver','region get ','region default'))]
        assert writes==page.evaluate('factory.commands'),writes
        assert not dialogs
        assert page.is_visible('#rule-backup')
        assert page.evaluate("async()=> (await (await fetch(document.querySelector('#rule-backup').href)).json()).rules.length===0")
        assert 'OTAFIX 2.4.25 verified' in page.inner_text('#verified')
        commands=page.evaluate('commands')
        assert commands.index('get bootloader.ver') < commands.index(writes[0])
        page.evaluate("window.regions.rdu='rdu F'")
        print('RAK boot retry, automatic OTAFIX and rule replacement during update passed')

    # A T096 changes USB handles after erase even when its boot PID stays the same.
    if '--previous' not in sys.argv:
        for pid,fresh in [(0x8029,True),(0x0071,False)]:
            page.click('#change')
            page.click('.board[value="heltec_t096"]')
            assert page.is_hidden('#dfu') and page.is_visible('#auto-dfu')
            page.evaluate('''([pid,fresh])=>{
                window.startPid=pid
                window.bootPid=0x0071
                window.chainErase=fresh
                window.requests=window.resets=window.writes=0
                window.imageModes=[]
                window.rules=[...factory.readback]
                window.wildcard='* F'
            }''',[pid,fresh])
            if fresh:
                page.check('#fresh')
                page.fill('#node','T096')
                page.fill('#password','mock-test')
                page.fill('#again','mock-test')
            else:
                page.check('#keep')
            page.check('#match')
            page.click('#install')
            page.wait_for_selector('#done')
            assert page.evaluate('[requests,resets,writes]')==[1,int(fresh),1]
            assert page.evaluate('imageModes')==([4,4] if fresh else [4])
        print('T096 automatic reset, erase, reconnect and bootloader recovery passed')
