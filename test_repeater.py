"""Browser check against a built site. Uses a simulated serial port only."""
import sys
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

mock = """
window.commands=[]
window.radioName=''
window.identity='3a7f92bc'
window.local='120'
window.regions={us:'us F','us-southeast':'us-southeast F','us-nc':'us-nc F',rdu:'rdu F'}
window.rules=['1 type=grp_txt hops=all channel=public in=none stop']
Object.defineProperty(navigator,'serial',{value:{requestPort:async()=>{
 let queue
 return {getInfo:()=>({usbVendorId:123}),open:async()=>{}, close:async()=>{},
 readable:new ReadableStream({start(c){queue=c}}),
 writable:new WritableStream({write(bytes){
 const query=new TextDecoder().decode(bytes).trim()
 commands.push(query)
 const replies={'advert.zerohop':'OK - zerohop advert sent','get radio':'> '+(window.radioValue||'910.5250244,62.500,7,5'),'get repeat':'> on','gps advert none':'ok','gps advert':window.policy||'> prefs','get lat':'> 0.0000000','get lon':'> 0',
 'set gps clock':'OK - GPS clock (saved)','get gps':window.gpsState||'off, unpowered','get password':'> '+window.secret,'ver':'VERSION_PLACEHOLDER (Build: test)','get role':'> repeater',
  'get public.key':'> '+identity.repeat(8),'get name':'> '+window.radioName,'region default':'default scope is '+(window.defaultRegion||'*'),
  'region get *':window.wildcard||'* except-text','get path.hash.mode':'> 2','get advert.interval':'> '+local,
  'get flood.advert.interval':'> 47','get flood.rule':'> '+(rules.map((_,i)=>(i+1)+'=rule').join(' ')||'off')}
 for(const [key,val] of Object.entries(regions))replies['region get '+key]=val
 if(query==='region put us-east us'){
  regions['us-east']='us-east (us) F'
  replies[query]='OK - (flood allowed)'
 }
 if(query.startsWith('time ')){
   const date=new Date(Number(query.slice(5))*1000)
   window.utc=date.toISOString().slice(11,16)+' - '+date.getUTCDate()+'/'+(date.getUTCMonth()+1)+'/'+date.getUTCFullYear()+' UTC'
   replies[query]='OK - clock set: '+window.utc
 }
 if(query==='clock')replies[query]=window.utc
 if(query.startsWith('set radio '))replies[query]='OK'
 if(query.startsWith('password ')){window.secret=query.slice(9);replies[query]='password now: '+secret}
 if(query.startsWith('set name ')){window.radioName=query.slice(9);replies[query]='OK'}
 if(query==='get flood.rule.5'&&rules.length<5)replies[query]='Err - empty filter slot'
 if(window.longTable&&query==='get flood.rule')replies[query]='> 1=grp_txt~stop ...'
 if(query.startsWith('get flood.rule.')){
  const rule=rules[Number(query.split('.').pop())-1]
  replies[query]=rule?'> '+rule:'Err - empty filter slot'
 }
 if(window.longTable&&query==='get flood.rule.255')replies[query]='Err - filter slot must be 1-63'
 if(window.longTable&&query==='get flood.rule.63')replies[query]='set fr.63 0 24'
 if(query==='set advert.interval 240'){
  if(!window.mismatch)window.local='240'
  replies[query]='OK'
 }
 if(query==='region default *'){window.defaultRegion='<null>';replies[query]='default scope is now *'}
 if(query==='del flood.rule all'){window.rules=[]; replies[query]='OK - all flood filters removed'}
 if(query.startsWith('set flood.rule')){
  const rule=(rules.length+1)+' '+query.slice(query.indexOf('type=')).replace('in=none drop','channel=* in=none drop')
  rules.push(rule.replace('in=none pri=200 stop','channel=* prefix=* in=none priority=200 stop').replace(' hops=', ' mode=radio hops=').replace(' in=none stop',' prefix=* in=none  priority=0 stop').replace(' in=none drop',' prefix=* in=none drop priority=0'))
  replies[query]='OK - '+rule
 }
 if(query==='region denyf * except-text except-advert'){
  window.wildcard='* except-advert except-text'
  replies[query]='OK'
 }
 if(query==='region save')replies[query]='OK'
 if(query==='set gps clock' && !window.rejectCommand)window.gpsState='clock, powered'
 if(query==='gps advert none' && query!==window.rejectCommand)window.policy='> none'
 if(query===window.rejectCommand)replies[query]='Err - rejected'

 if(window.drop && query==='get name'){queue.close();return}
 const line=query+'\\r\\n  -> '+(replies[query]||'Err - unknown region')+'\\r\\n'
 for(const part of [line.slice(0,-3),line.slice(-3)])queue.enqueue(new TextEncoder().encode(part))
 }})}
}}})
"""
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
    page.on('pageerror',lambda e:print(e,flush=True))
    if '--preview' in sys.argv:
        for filename in ('index.html','app.js','repeater.js','style.css','img/repeater.svg'):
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
    page.check('#match')
    page.select_option('#variant','rak_4631_ethernet')
    assert not page.is_checked('#match')
    assert 'RAK13800' in page.inner_text('#change')
    page.click('#change')
    assert not page.is_visible('#installation')
    page.fill('#model','SenseCAP Solar')
    assert page.locator('.board:visible').count()==1
    page.fill('#model','')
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
    page.evaluate("window.writes=0")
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
            page.once('dialog',lambda dialog:dialog.accept())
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
            page.evaluate("window.rejectCommand='gps advert none';window.gpsState='GPS unavailable'")
            page.click('#dfu')
            page.wait_for_selector('text=Look for the radio’s USB drive')
            page.once('dialog',lambda dialog:dialog.accept())
            page.evaluate('window.sendingEraser=true')
            page.click('#erase')
            page.wait_for_selector('text=Erase utility sent')
            page.evaluate('window.sendingEraser=false')
            assert page.evaluate('window.erased')>0
            assert page.is_checked('#match') and page.is_enabled('#install')
            assert not page.input_value('#node')
            assert page.input_value('#again')==page.input_value('#password')

        page.evaluate('window.commands=[]')
        page.click('#install')
        page.wait_for_function("!document.querySelector('#change').disabled")
        if board=='rak_4631':
            assert any(url.endswith('/rak_4631_unified.zip') for url in downloads)
            commands=page.evaluate('commands')
            assert 'gps advert none' in commands and 'gps advert' in commands
            assert 'set gps clock' not in commands and 'get gps' in commands
            assert 'get lat' in commands and 'get lon' in commands
            assert page.inner_text('#status')=='Setup complete. No GPS clock detected.'
            assert not page.is_visible('#resume')
            assert page.inner_text('#gps-result')=='No saved position configured.'
            page.evaluate('window.rejectCommand=null;window.gpsState=null')
        name='RDU-3A7F92BC' if board=='rak_4631' else 'Oak Hill'
        assert page.evaluate('radioName')==name
        assert page.inner_text('#result').startswith(name+' ·')
        assert page.evaluate('commands').index('set name '+name)<page.evaluate('commands').index('advert.zerohop')
        assert page.inner_text('#time-result').startswith('Clock verified')
        assert page.is_visible('#policy-result')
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
    page.evaluate("window.commands=[];window.rejectCommand='get role'")
    page.click('#install')
    page.wait_for_selector('#resume')
    assert not page.is_visible('#done')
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
