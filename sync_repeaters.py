"""Stage the reviewed Cascade repeater and room server targets. Switch the entire catalog atomically."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import io, json, re, struct, zipfile
from sync import site, get

api = 'https://api.github.com/repos/mikecarper/MeshCore/releases'
catalog = site.parent / 'repeaters.json'
chips = {0:'ESP32', 5:'ESP32-C3', 9:'ESP32-S3', 13:'ESP32-C6'}

def require(ok, label):
    if not ok:
        raise ValueError(label)

def publish(tag, assets, cache=None, *, role='repeater', previous=False):
    room = role == 'room-server'
    source = catalog.with_name('rooms.json') if room else catalog
    rows = json.loads(source.read_text())
    if room and not previous:
        # Only LoRa devices for the RDUMesh band. Reduced and bootloader
        # bundles are alternatives for the same devices.
        suffix = '-'+tag+'.capabilities.json'
        upstream = {name[:-len(suffix)] for name in assets
                    if name.endswith(suffix) and '_room_server' in name.lower()
                    and '-full-' in name and 'with-bootloader' not in name
                    and '400m33s' not in name.lower()}
        reviewed = {item['target'] for item in rows.values()}
        require(len(rows) == len(reviewed) and reviewed == upstream,
                'Review Cascade room targets: '+str(sorted(upstream ^ reviewed)))
    if room and previous:
        rows = {k:v for k,v in rows.items() if v['target']+'-'+tag+'.capabilities.json' in assets}
        require(rows, 'No previous room builds')
    companions = json.loads((site/'boards.json').read_text())
    folder = 'rdu1-' + role + '-' + tag
    out = site/'firmware'/folder
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    def data(name):
        asset = assets[name]
        url = asset['browser_download_url']
        require(url.startswith('https://github.com/mikecarper/MeshCore/releases/download/'), name)
        content = (cache/name).read_bytes() if cache and (cache/name).exists() else get(url)
        require(asset['digest']=='sha256:'+sha256(content).hexdigest(), name)
        return content

    def save(name, content):
        staged = out/(name+'.next')
        staged.write_bytes(content)
        staged.replace(out/name)
        files[name] = sha256(content).hexdigest()

    notices = set()
    def check(key):
        item = rows[key]
        target = item['target']
        stem = target+'-'+tag
        caps = json.loads(data(stem+'.capabilities.json'))
        require(caps['verified'] is True and role.replace('-', '_') in target.lower(), target)
        if room:
            require(caps['artifact_target'] in (target, target.split('-full-')[0]), target)
        for notice in caps.get('third_party_notices', []):
            notices.add((notice['file'],notice['sha256']))
        if 'shared' in item:
            b = companions[item['shared']]
            item.update({k:b[k] for k in ['name','maker','image','upstream'] if k in b})
        if stem+'.zip' in assets:
            chip = 'nrf52'
            archive = data(stem+'.zip')
            with zipfile.ZipFile(io.BytesIO(archive)) as z:
                manifest = json.loads(z.read('manifest.json'))['manifest']
                require(set(manifest)-{'dfu_version'}=={'application'}, target)
                app = manifest['application']
                binary = z.read(app['bin_file'])
                require(z.read(app['dat_file']), target)
                sd, = app['init_packet_data']['softdevice_req']
                erase = {182:'v6',291:'v7'}[sd]
                item['erase'] = companions.get(key,{}).get('erase',erase)
                require(item['erase'].endswith('.zip') or erase==item['erase'], target+' erase')
            uf2 = data(stem+'.uf2')
            require(len(uf2)%512==0 and binary in b''.join(uf2[i+32:i+288] for i in range(0,len(uf2),512)),target+' UF2')
            save(key+'.zip',archive)
            save(key+'.uf2',uf2)
        else:
            binary = data(stem+'.bin')
            merged = data(stem+'-merged.bin')
            chip = chips[int.from_bytes(binary[12:14],'little')]
            require(binary[0]==233 and merged[0x8000:0x8002]==b'\xaaP' and
                    merged[65536:65536+len(binary)]==binary, target+' layout')
            save(key+'.bin',binary)
            save(key+'-merged.bin',merged)
        if room:
            require(b'room-server' in binary and b'guest.password' in binary, target+' room CLI')
        version = tag
        if room and '_observer_mqtt' in target and tag.encode() not in binary:
            version = tag.replace('-dev-', '-dev-observer-')
            item['consoleVersion'] = version
        require(version.encode() in binary, target+' version')
        require(all(x in binary for x in (b'flood.rule',b'path.hash.mode',struct.pack('<f',910.525))),target)
        require(key not in companions or companions[key]['chip']==chip, target+' chip')
        item.update(chip=chip, gpsControl=b'gps advert' in binary)
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(check,rows))
    for name,digest in notices:
        require(Path(name).name==name and name.endswith('.txt'),name)
        text=data(name)
        require(sha256(text).hexdigest()==digest,name)
        save(name,text)
    staged=site/(role+'.next')
    staged.write_text(json.dumps(dict(version=role+'-'+tag,folder=folder,boards=rows,files=files,
        catalog=sha256(source.read_bytes()).hexdigest()),indent=2))
    staged.replace(site/(role+'.json'))
    print('Published',tag,len(rows))

def sync():
    versions={}
    for r in json.loads(get(api+'?per_page=100')):
        m=re.fullmatch(r'v(\d+\.\d+\.\d+\.\d+)-halo-keymind-cascade-dev-[a-f0-9]{8,40}',r['tag_name'])
        if m and not r['draft'] and not r['prerelease']:
            versions[tuple(map(int,m[1].split('.')))]=r['tag_name']
    version=max(versions)
    tag=versions[version]
    current=site/'repeater.json'
    if current.exists():
        old=json.loads(current.read_text())
        if old['version']=='repeater-'+tag and old['catalog']==sha256(catalog.read_bytes()).hexdigest():
            return
        require(version>tuple(map(int,old['version'].split('-')[1][1:].split('.'))),'Review same-version catalog change or downgrade')
    fetch(tag)


def fetch(tag, *, rooms=False, previous=False):
    assets = release_assets(tag)
    publish(tag,assets)
    if rooms:
        publish(tag,assets,role="room-server",previous=previous)

def release_assets(tag):
    assets={}
    for prefix in ['full-profiles','lora-ota','lora-ota-2','lora-ota-3']:
        release=json.loads(get(api+'/tags/'+prefix+'-'+tag))
        require(not release['draft'] and not release['prerelease'],prefix)
        assets.update({a['name']:a for a in release['assets']})
    return assets

if __name__=='__main__':
    sync()
