import {loadCatalog} from './site/catalog.js'
import {readFileSync, mkdirSync, writeFileSync} from 'node:fs'
import {createHash} from 'node:crypto'

const read = path => JSON.parse(readFileSync(path,'utf8'))
const load = path => ({json:() => read('site'+path)})
const digest = data => createHash('sha256').update(data).digest('hex')
const manifest = {...read('catalog/lock.json'), siteRevision:process.env.GITHUB_SHA || 'local', files:{}}
const base = read('catalog/resources.json').flasher
const root = 'site/data/v1/'
mkdirSync(root,{recursive:true})
function write(key,data) {
  const body = JSON.stringify(data)+'\n'
  writeFileSync(root+key+'.json',body)
  manifest.files[key] = {url:base+'data/v1/'+key+'.json',sha256:digest(body)}
}
const hardware = [], releases = []
for (const repeater of [false,true]) {
  const {choices,boards,releaseFor,families} = await loadCatalog(repeater,load)
  if (!choices.length) throw Error('No installable devices')
  const seen = new Set()
  for (const {releases:options,...device} of choices) {
    const {id,role} = device
    if (seen.has(id)) throw Error('Duplicate target '+id)
    seen.add(id)
    hardware.push(device)
    for (const option of options) {
      const current = releaseFor(id,families.find(f=>f.id===option.family))
      const image = option.previous ? current.previous : current
      const files = Object.fromEntries(Object.entries(image.files)
        .filter(([name]) => name.startsWith(id+'.') || name===id+'-merged.bin'))
      for (const [file,hash] of Object.entries(files)) {
        const body = readFileSync('site/firmware/'+option.folder+'/'+file)
        if (digest(body)!==hash) throw Error('Incorrect package '+file)
      }
      releases.push({id,role,...option,files})
    }
  }
  for (const [id,board] of Object.entries(boards)) {
    if (!seen.has(id)) throw Error('No release for '+id)
    for (const family of families) {
      if (!repeater && !board[family.id]) continue
      if (!releases.some(r=>r.role===(repeater?'repeater':'companion') && r.id===id && r.family===family.id))
        throw Error('Missing '+family.id+' for '+id)
    }
  }
}
write('hardware',hardware)
write('releases',releases)
write('evidence',read('evidence.json'))
write('manifest',manifest)
console.log(hardware.length,'role/board pairs and',releases.length,'release choices')
