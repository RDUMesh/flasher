"""Render static discovery information from the same catalogs as the picker."""
from html import escape
import json
import os
from pathlib import Path

CATALOG = Path(__file__).parent/'catalog'
AREA = json.loads((CATALOG/'service-area.json').read_text())
SEATS = AREA['seats']
RESOURCES = json.loads((CATALOG/'resources.json').read_text())
ROOT = RESOURCES['flasher']
REVISION = json.loads((CATALOG/'lock.json').read_text())['revision']
def devices(hardware, releases):
    """Use the exact variants and current releases the picker exposes."""
    targets = {(row['role'],row['id']):row for row in hardware}
    models = {}
    for release in releases:
        if release['previous'] or not release['files']:
            continue
        device = targets[release['role'],release['id']]
        name = device['maker'] + ' ' + device['name']
        if device['variant']:
            name += ' · ' + device['variant']
        label = release['familyName']
        if release['family'] in ('meshcore','cascade'):
            label += ' ' + release['role']
        models.setdefault(name,set()).add(label)
    return {name:', '.join(sorted(models[name])) for name in sorted(models,key=str.casefold)}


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
    site_rev = escape(os.getenv('GITHUB_SHA','local'))
    tools = 'enabled' if os.getenv('PUBLIC_WEBMCP') == 'true' else 'disabled'
    for key, content in [('schema', f'<meta name="rdumesh-site" content="{site_rev}"><meta name="rdumesh-webmcp" content="{tools}"><meta name="rdumesh-catalog" content="{REVISION}"><script type="application/ld+json">{schema}</script>'),
                         ('devices', rows), ('seats', places)]:
        start, end = f'<!-- {key} -->', f'<!-- /{key} -->'
        prefix, rest = page.split(start)
        _, suffix = rest.split(end)
        page = prefix + start + content + end + suffix
    return page


if __name__ == '__main__':
    site = Path(__file__).parent / 'site'
    api = site/'data/v1'
    models = devices(json.loads((api/'hardware.json').read_text()),
                     json.loads((api/'releases.json').read_text()))
    index = site/'index.html'
    (site/'network.js').write_text('export default '+(CATALOG/'network.json').read_text())
    index.write_text(render(index.read_text(), models))
