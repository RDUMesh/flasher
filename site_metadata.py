"""Render static discovery information from the same catalogs as the picker."""
from html import escape
import json
from pathlib import Path

CATALOG = Path(__file__).parent/'catalog'
AREA = json.loads((CATALOG/'service-area.json').read_text())
SEATS = AREA['seats']
RESOURCES = json.loads((CATALOG/'resources.json').read_text())
ROOT = RESOURCES['flasher']
REVISION = json.loads((CATALOG/'lock.json').read_text())['revision']
FAMILIES = {'mishmesh': 'MishMesh', 'wadamesh': 'Wadamesh',
            'squatch': 'Squatch Mesh', 'solo': 'MeshCore Solo'}


def devices(boards, catalogs):
    models = {}

    def add(key, board, package, role):
        chip = board['chip']
        suffixes = ('.bin', '-merged.bin') if chip.startswith('ESP32') else (
            ('.uf2',) if chip == 'uf2' else ('.zip', '.uf2'))
        if not all(key + suffix in package['files'] for suffix in suffixes):
            return
        main = boards[board['parent']] if board.get('parent') else board
        name = main['maker'] + ' ' + main['name']
        if main is not board:
            name += ' · ' + board['name']
        models.setdefault(name, set()).add(role)

    for key, board in boards.items():
        if board.get('meshcore'):
            add(key, board, catalogs['manifest'], 'MeshCore companion')
        if board.get('cascade'):
            add(key, board, catalogs['cascade'], 'KeyMind Cascade companion')
    for key, entry in catalogs['standalone'].items():
        add(key, boards.get(key, entry['hardware']), entry['release'], FAMILIES[entry['family']])
    for key, board in catalogs['repeater']['boards'].items():
        add(key, board, catalogs['repeater'], 'KeyMind Cascade repeater')
    return {name: ', '.join(sorted(models[name])) for name in sorted(models, key=str.casefold)}


def render(page, models):
    if not models:
        raise ValueError('No installable devices')
    network = json.loads((CATALOG/'network.json').read_text())
    profile = network['profiles']['companion']
    radio = network['radio']
    starter = json.loads((CATALOG/'starters.json').read_text())
    intro = ', '.join(starter[:-1])+' and '+starter[-1]
    preset = (f"{radio['frequencyHz']/1e6:g} MHz, {radio['bandwidthHz']/1000:g} kHz, "
              f"SF{radio['spreadingFactor']}, CR 4/{radio['codingRateDenominator']}")
    for field, value in [('starter',intro),('preset',preset),('scope',profile['scope']),('bytes',profile['pathBytes'])]:
        page = page.replace('{{'+field+'}}',escape(str(value)))
    page = page.replace('https://rdumesh.brandyapple.com/',escape(RESOURCES['portal']))
    areas = []
    for county, seat in SEATS.items():
        area = {'@type': 'AdministrativeArea', 'name': county + ' County, North Carolina'}
        areas.extend([area, {'@type': 'City', 'name': seat + ', North Carolina',
                             'containedInPlace': area}])
    areas.extend({'@type': 'City', 'name': city + ', North Carolina'} for city in AREA['cities'])
    data = {
        '@context': 'https://schema.org', '@type': 'WebApplication',
        'name': 'RDUMesh Radio Flasher', 'url': ROOT, 'inLanguage': 'en-US',
        'image': ROOT + 'img/flasher-x1.jpg', 'applicationCategory': 'UtilitiesApplication',
        'description': page.split('<meta name="description" content="')[1].split('"')[0],
        'publisher': {'@type': 'Organization', 'name': RESOURCES['name'], 'url': RESOURCES['portal'],
                      'areaServed': areas},
        'about': [{'@type': 'SoftwareApplication', 'name': 'MeshCore', 'url': 'https://meshcore.io/'},
                  {'@type': 'SoftwareApplication', 'name': 'KeyMind Cascade',
                   'url': 'https://github.com/mikecarper/MeshCore'}],
        'mentions': [{'@type': 'Product', 'name': name, 'description': roles}
                     for name, roles in models.items()],
    }
    schema = json.dumps(data, ensure_ascii=False).replace('<', r'\u003c')
    rows = ''.join(f'<li><b>{escape(name)}</b> · {escape(roles)}</li>' for name, roles in models.items())
    places = ''.join(f'<li>{county} County · {seat}</li>' for county, seat in SEATS.items())
    for key, content in [('schema', f'<meta name="rdumesh-catalog" content="{REVISION}"><script type="application/ld+json">{schema}</script>'),
                         ('devices', rows), ('seats', places)]:
        start, end = f'<!-- {key} -->', f'<!-- /{key} -->'
        prefix, rest = page.split(start)
        _, suffix = rest.split(end)
        page = prefix + start + content + end + suffix
    return page


if __name__ == '__main__':
    site = Path(__file__).parent / 'site'
    catalogs = {key: json.loads((site / (key + '.json')).read_text())
                for key in ('manifest', 'cascade', 'standalone', 'repeater')}
    index = site / 'index.html'
    (site/'network.js').write_text('export default '+(CATALOG/'network.json').read_text())
    models = devices(json.loads((site / 'boards.json').read_text()), catalogs)
    index.write_text(render(index.read_text(), models))
