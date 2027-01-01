"""Native WebMCP through Chromium. Never open a physical device."""
import json
import sys
from playwright.sync_api import sync_playwright

base = sys.argv[1].rstrip('/')
with sync_playwright() as pw:
    browser = pw.chromium.launch(args=['--enable-blink-features=WebMCP,WebMCPTesting'])
    page = browser.new_page(accept_downloads=False)
    page.add_init_script("""
      window.attempts = 0
      for (const api of ['serial','usb','bluetooth','hid']) {
        const reject = () => { window.attempts++; throw Error('Device access forbidden') }
        Object.defineProperty(navigator,api,{value:{requestPort:reject,requestDevice:reject,getPorts:reject,getDevices:reject}})
      }
    """)
    violations=[]
    page.on('request',lambda req: violations.append(req.url) if '/firmware/' in req.url else None)
    page.on('download',lambda file:violations.append(file.suggested_filename))
    page.on('pageerror',lambda e:violations.append(str(e)))
    def data(key):
        return page.request.get(base+'/data/v1/'+key+'.json').json()
    manifest=data('manifest')
    hardware=data('hardware')
    releases=data('releases')
    def call(name,/,**args):
        raw=page.evaluate("([name,args])=>navigator.modelContextTesting.executeTool(name,JSON.stringify(args))",[name,args])
        result=json.loads(raw)
        assert result['revision']==manifest['revision'] and result['source']=='https://flasher.rdumesh.org/data/v1/manifest.json'
        return result

    for role in ('companion','repeater','room-server'):
        page.goto(base+'/?role='+role)
        info = page.request.get(base+'/agents/capabilities.json').json()
        context = next(c for c in info['contexts'] if c['role']==role)
        page.wait_for_function('count=>navigator.modelContextTesting?.listTools().length>=count',
                               arg=len(context['tools']),timeout=15000)
        native = page.evaluate('navigator.modelContextTesting.listTools()')
        for tool in native:
            tool['inputSchema'] = json.loads(tool['inputSchema'])
        expected = [{k:t[k] for k in ('name','description','inputSchema')} for t in context['tools']]
        assert sorted(native,key=lambda t:t['name']) == sorted(expected,key=lambda t:t['name'])
        devices=call('list_supported_devices')['devices']
        assert [{k:v for k,v in d.items() if k!='families'} for d in devices]==[d for d in hardware if d['role']==role]
        assert 'error' in call('get_device_capabilities',id='ambiguous')
        assert 'error' in call('list_supported_devices',search=' ')
        assert call('get_provisioning_status')['phase']=='picker'
        target=next(d for d in devices if d['id']=='rak_4631')
        first=call('list_firmware_releases',id=target['id'])['releases'][0]
        public=dict(id=target['id'],family=first['family'],folder=first['folder'])
        defaults=call('get_configuration_defaults',**public)['defaults']
        assert defaults['radio']['frequencyHz']==910525000
        if role=='repeater':
            policy=defaults['forwarding']
            assert policy['verified'] is False and defaults['pathBytes']==3
            assert len(policy['readback'])==8 and policy['commands'][-2:] == ['region allowf *','region save']
        else:
            assert 'commands' not in defaults.get('forwarding','')
        assert not call('validate_configuration',**public,scope='invalid')['valid']
        if role=='room-server':
            assert not call('validate_configuration',**public)['valid']
            assert 'hello' in defaults['guest']
        if role!='companion':
            assert not call('validate_configuration',**public,name='bad/name')['valid']
            public['name']='Oak Hill'
        for scope in (None,defaults['scope'],'invalid'):
            for width in (None,str(defaults['pathBytes']),'1'):
                supplied={k:v for k,v in dict(scope=scope,pathBytes=width).items() if v is not None}
                result=call('validate_configuration',**public,**supplied)
                assert result['hardwareVerified'] is False
                assert result['valid']==(scope!='invalid' and width!='1')
                for key in ('scope','pathBytes'):
                    expected=defaults[key]
                    status='assumed' if key not in supplied else 'validated' if supplied[key]==str(expected) else 'mismatch'
                    assert result[key]==dict(value=expected,status=status)
        assert call('prepare_configuration',**public)['confirmed'] is False
        state=call('get_provisioning_status')
        assert state['phase']=='review' and state['id']==target['id']
        assert not page.is_checked('#match') and page.is_disabled('#install')
        if role!='companion':
            assert page.input_value('#node')=='Oak Hill'
            page.fill('#password','test-only-987')
            assert 'test-only-987' not in str(call('get_provisioning_status'))
            assert 'error' in call('prepare_configuration',**public)
        page.click('#change')
        count=0
        for d in devices:
            id=d['id']
            assert call('get_device_capabilities',id=id)['device']==d
            builds=call('list_firmware_releases',id=id)['releases']
            expected=[{k:v for k,v in item.items() if k not in ('files','id','role')}
                      for item in releases if item['id']==id and item['role']==role]
            assert builds==expected
            for build in builds:
                args=dict(id=id,family=build['family'],folder=build['folder'])
                if not count:
                    assert 'error' in call('prepare_flash',**dict(args,folder='expired'))
                # Check every UI option in CI, sample each variant and transport over HTTPS.
                if '--sample' in sys.argv and count and not d['variant'] and id not in ('pocket_ranger','heltec_v4','pico_w'):
                    continue
                result=call('prepare_flash',**args)
                assert result.get('confirmed') is False and result['build']==build,(args,result)
                assert page.input_value('#options input:checked')==build['family']
                if d['variant']:
                    assert page.input_value('#variant')==id
                if build['previous']:
                    assert page.input_value('#revision')=='previous'
                assert not page.is_checked('#match') and page.is_disabled('#install')
                assert not page.evaluate('window.attempts') and not violations,violations
                count+=1
        assert count
        page.route('**/data/v1/manifest.json',lambda route:route.fulfill(json={'revision':'old'}))
        assert 'error' in call('prepare_flash',**args)
        assert page.is_visible('#picker') and page.is_hidden('#installation')
        page.unroute('**/data/v1/manifest.json')
        assert not page.evaluate('window.attempts') and not violations,violations
        print(browser.version,role,len(devices),'devices',count,'selections, zero downloads or device requests')
