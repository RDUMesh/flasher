"""Check every staged download and simulate the actual transfer in Chromium."""
from hashlib import sha256


def exercise(page, url, previous=False):
    catalog = page.request.get(url+'/standalone.json').json()
    assert len(catalog) == 10
    page.fill('#model','LR1110')
    assert {card.get_attribute('value') for card in page.locator('.board:visible').all()} >= {
        'sensecap_t1000e','thinknode_m3','thinknode_m4','m9_lr1110'}
    page.fill('#model','')
    for key, entry in catalog.items():
        release = entry['release']
        if previous and 'previous' not in release:
            continue
        if previous:
            release = release['previous']
        parent = entry['hardware'].get('parent')
        if key == 'tlora_pager':
            page.fill('#model','LR1121')
            assert 'LR1121' in page.inner_text('.board[value=tlora_pager]:visible')
        page.click('.board[value='+(parent or key)+']')
        if parent:
            assert page.input_value('#options input:checked') == 'meshcore'
            page.select_option('#variant', key)
        assert page.input_value('#options input:checked') == entry['family'], key
        assert page.locator('#options small').count() == 1
        assert 'experimental' not in page.inner_text('#installation').lower()
        assert not page.is_visible('#on-radio')
        page.set_viewport_size({'width':320,'height':800})
        if previous:
            page.select_option('#revision', 'previous')
        page.click('#package-links summary')
        assert page.evaluate('document.body.scrollWidth') == 320
        hrefs = page.locator('#package-list a').evaluate_all('els=>els.map(el=>el.href)')
        assert len(hrefs)==6
        if key == 'tlora_pager':
            assert 'SX1262 / LR1121' in page.inner_text('#change')
            assert not page.is_visible('#hardware') and page.locator('#variant option').count()==0
            assert 'automatically detects' in page.inner_text('#validation')
            assert '915 MHz' in page.inner_text('#validation')
        prefix = url+'/firmware/'+release['folder']+'/'
        assert all(href.startswith(prefix) for href in hrefs)
        report = page.request.get(prefix+'report.json').json()
        assert report['target'] == entry['target']
        assert report['qualified'] is False
        for file,digest in release['files'].items():
            assert prefix+file in hrefs
            data = page.request.get(prefix+file).body()
            assert sha256(data).hexdigest()==digest
            assert report['files'][report['board']+file[len(key):]]==digest
            if file.endswith('-merged.bin'):
                page.evaluate("v => {window.chip='ESP32-S3';window.partition=v}",list(data[0x8000:0x9000]))
        for file,digest in report['sources'].items():
            assert prefix+file in hrefs
            if file != 'source.tar.gz':
                assert sha256(page.request.get(prefix+file).body()).hexdigest()==digest
            else:
                assert page.request.head(prefix+file).ok
        page.set_viewport_size({'width':1100,'height':800})
        for mode in (['update','new'] if key+'.bin' in release['files'] else ['dfu']):
            if mode=='new': page.click('#again-install')
            if mode!='dfu':
                page.select_option('#mode',mode)
                page.evaluate('delete window.espWrite')
            else:
                page.select_option('#mode','update')
                page.evaluate('window.writes = 0')
            page.check('#match')
            suffix = {'update':'.bin','new':'-merged.bin','dfu':'.zip'}[mode]
            with page.expect_response(prefix+key+suffix):
                page.click('#install')
            page.wait_for_selector('#on-radio')
            assert not page.is_visible('#pair') and '#test' in page.inner_text('#radio-help')
            if mode=='dfu':
                assert page.evaluate('window.writes')==1
            else:
                assert page.evaluate('window.espWrite')[:2]==[0 if mode=='new' else 65536, mode=='new']
        if parent:
            page.click('#again-install')
            page.select_option('#variant',parent)
            assert not page.is_visible('#on-radio') and not page.is_visible('#package-links')
        page.click('#change')
        print(key,release['version'],'passed',flush=True)
