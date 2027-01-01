"""Check intended settings against build inputs and actual packaged channels.

A marker check establishes that values occur in a package, not runtime behavior.
"""
from pathlib import Path
import json
import hashlib
from scripts.package import check_board

def check(network, starters):
    radio = network['radio']
    companion = network['profiles']['companion']
    fields = (radio['frequencyHz']/1e6,radio['bandwidthHz']/1000,
              radio['spreadingFactor'],radio['codingRateDenominator'])
    if fields != (910.525,62.5,7,5) or companion != dict(scope='us-nc',pathBytes=2,savedChannelsTakePrecedence=True):
        raise ValueError('Intended profile differs from qualified firmware inputs')
    if starters != ['Public','#test','#rdumesh']:
        raise ValueError('Unreviewed starter list')
    if [r['id'] for r in network['regions']] != ['rdu','us-nc','us-southeast','us-east','us']:
        raise ValueError('Review serial region hierarchy')
    # Reviewed serial command set, readback and regional defaults.
    profile = json.dumps(network['profiles']['repeater'], sort_keys=True).encode()
    if hashlib.sha256(profile).hexdigest() != 'd8cbc634a48848d1d77b460222489af626e3ff771be72b2aa169b61082296141':
        raise ValueError('Review provisioning behavior')
    guard = 'LORA_FREQ == 910.525 && LORA_BW == 62.5 && LORA_SF == 7 && LORA_CR == 5'
    markers = {
        'regional':[guard,'DEFAULT_PATH_HASH_MODE == 1','"us-nc"'],
        'cascade':[guard,'_prefs.path_hash_mode = 1;', '"us-nc"'],
        'candidates':['_prefs.freq = 910.525f;', '_prefs.bw = 62.5f;', '_prefs.sf = 7;',
                      '_prefs.cr = 5;', '_prefs.path_hash_mode = 1;', '"us-nc"']}
    for script,required in markers.items():
        source = Path('scripts/'+script+'.py').read_text()
        for token in required + starters[1:]:
            if token not in source:
                raise ValueError(f'Review {script} before claiming {token}')


def generate():
    read = lambda name: json.loads(Path(name+'.json').read_text())
    check(read('catalog/network'),read('catalog/starters'))
    boards = read('site/boards')
    results = []
    def audit(family,board_id,board,image):
        for build in [image,image.get('previous')]:
            if not build or not any(k.startswith(board_id+'.') for k in build['files']):
                continue
            if family not in ('repeater','room-server'):
                check_board(Path('site/firmware')/build['folder'],board_id,board)
            results.append(dict(id=board_id,family=family,build=build['folder'],
                evidence='upstream capability and image checks, regional settings require provisioning'
                if family in ('repeater','room-server') else 'application package, us-nc and starter hashtag markers',
                runtime='unknown'))
    for family,key in [('meshcore','manifest'),('cascade','cascade'),('repeater','repeater'),('room-server','room-server')]:
        image=read('site/'+key)
        for id,board in image.get('boards',boards).items():
            if family in ('repeater','room-server') or board.get(family):
                audit(family,id,board,image)
    for id,entry in read('site/standalone').items():
        audit(entry['family'],id,boards.get(id,entry['hardware']),entry['release'])
    Path('evidence.json').write_text(json.dumps(results,sort_keys=True))


if __name__=='__main__':
    generate()
