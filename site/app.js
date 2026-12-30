import {Dfu, DfuMode, readDfuPackage} from './lib/dfu.js'

const byId = id => document.getElementById(id)
const choices = byId('choices'), status = byId('status'), match = byId('match')
const install = byId('install'), download = byId('download')
const progress = document.querySelector('progress')
let boards, release, selected, busy = false
const firmware = byId('firmware')
const retry = byId('retry')
retry.onclick = () => location.reload()
const repeater = new URLSearchParams(location.search).get('role') === 'repeater'
const keep = byId('keep'), resume = byId('resume'), done = byId('done')
let provisioning
byId(repeater ? 'repeater-role' : 'companion-role').setAttribute('aria-current','page')
if (repeater) {
  byId('intro').textContent = 'Extend the mesh with a KeyMind Cascade repeater.'
  byId('firmware-label').hidden = firmware.hidden = true
  byId('defaults').innerHTML = '<summary>RDUMesh settings</summary><p>910.525 MHz · 62.5 kHz · SF7 · CR 4/5. Wildcard default with RDU regions and five flood rules. Three-byte paths. Local interval 240 minutes, flood interval 47 hours. GPS for clock only where supported.</p>'
}
const families = repeater ? [
  {id:'cascade',name:'KeyMind Cascade',path:'/repeater.json',prefix:'repeater-',description:'KeyMind Cascade'}
] : [
  {id:'meshcore',name:'MeshCore', path:'/manifest.json', prefix:'companion-', description:'Start here for simple messaging on your phone.'},
  {id:'cascade',name:'KeyMind Cascade', path:'/cascade.json', prefix:'cascade-', description:'Choose this companion for more control over power and alerts. Useful for experienced users and repeater operators.'},
  {id:'mishmesh',name:'MishMesh',path:'/mishmesh.json',prefix:'mishmesh-',description:'Read messages and send quick replies using the controls on your radio.'},
  {id:'wadamesh',name:'Wadamesh',path:'/wadamesh.json',prefix:'wadamesh-',description:'Chat and browse contacts with the keyboard or touchscreen on your radio.'},
  {id:'squatch',name:'Squatch Mesh',path:'/squatch.json',prefix:'squatch-',description:'Type messages and reply on the radio without a phone.'},
  {id:'solo',name:'MeshCore Solo',path:'/solo.json',prefix:'solo-',description:'Read messages on the screen and reply using your KeyShield keypad.'}
]
const mode = byId('mode')
const pair = byId('pair')
const esp = (id = selected) => boards[id].chip.startsWith('ESP32')
const manual = (id = selected) => boards[id].chip === 'uf2'
function finishProfile(id, family) {
  const profile = boards[id].finish?.[family.id]
  if (manual(id)) return profile === 'manual' ? profile : null
  if (profile === 'phone') return profile
  if (['radio', 'radio-phone'].includes(profile) && boards[id].radioHelp?.[family.id]) return profile
  return null
}

function showNextStep(id, family) {
  const profile = finishProfile(id, family)
  if (profile === 'phone') pair.hidden = false
  if (profile === 'radio' || profile === 'radio-phone') {
    byId('radio-help').textContent = boards[id].radioHelp[family.id]
    byId('optional-phone').hidden = profile !== 'radio-phone'
    byId('on-radio').hidden = false
  }
}

function releaseFor(id, family) {
  return family.byBoard ? family.byBoard.get(id) : family.release
}

function supported(id, family, image = releaseFor(id, family)) {
  const extensions = esp(id) ? ['.bin', '-merged.bin'] : manual(id) ? ['.uf2'] : ['.zip', '.uf2']
  return (repeater || (boards[id][family.id] && finishProfile(id, family))) &&
    extensions.every(ext => /^[a-f0-9]{64}$/.test(image?.files?.[id + ext]))
}
function clearSetup() {
  done.hidden = resume.hidden = true
  byId('password').value = byId('again').value = ''
  keep.checked = false
}
function settings() {
  return {name:byId('node').value.trim(), password:byId('password').value,
    preserve:keep.checked, gpsControl:release.boards?.[selected]?.gpsControl ?? boards[selected].gpsControl,
    version:release.version.slice('repeater-'.length)}
}
function ready() {
  if (!repeater || keep.checked) return true
  const values = settings()
  const error = provisioning.settingsError(values) ||
    (!byId('again').value ? ['again','Confirm your admin password.'] :
    values.password !== byId('again').value ? ['again','Passwords do not match.'] : null)
  for (const field of ['node','password','again']) {
    const invalid = error?.[0] === field
    byId(field).setAttribute('aria-invalid',String(invalid && !!byId(field).value))
    byId(field+'-error').textContent = invalid ? error[1] : ''
  }
  byId('hint').textContent = values.password.length + ' / 15 characters · Minimum 8 · No spaces'
  return !error
}
byId('provision').oninput = () => {done.hidden = true; controls()}
function confirmModel() {
  done.hidden = resume.hidden = true
  if (mode.value === 'new') keep.checked = false
  pair.hidden = byId('on-radio').hidden = true
  match.checked = false
  byId('warning').hidden = mode.value !== 'new'
  byId('confirm').querySelector('span').textContent = mode.value === 'new'
    ? 'I checked the model and agree to erase all data on my ' + byId('change').querySelector('span').textContent + '.'
    : 'I checked the model. My radio is a ' + byId('change').querySelector('span').textContent + '.'
  controls()
}
mode.onchange = confirmModel

async function fetchFile(path) {
  const response = await fetch(path, {cache:'no-store'})
  if (!response.ok) throw Error('Release unavailable')
  return response
}

function controls() {
  install.disabled = !release || manual() || busy || !match.checked || !navigator.serial
  for (const action of ['erase','dfu']) {
    byId(action).hidden = esp()
    byId(action).disabled = install.disabled || esp()
  }
  if (repeater) {
    byId('keep-label').hidden = mode.value === 'new'
    byId('credentials').hidden = keep.checked
    byId('provision').disabled = busy
    const valid = ready()
    install.disabled ||= !valid
    byId('erase').disabled ||= !valid
    resume.disabled = busy || !valid
    if (keep.checked) byId('erase').disabled = true
    document.querySelector('.roles').inert = busy
  }
  install.textContent = mode.value === 'new' ? 'Erase and flash' : 'Flash'
  byId('revision').disabled = busy
  variant.disabled = busy
  firmware.disabled = busy
  retry.disabled = busy
  mode.disabled = busy
  match.disabled = busy || (esp() && !mode.value)
  byId('change').disabled = busy
  download.hidden = !release || busy || esp()
}

// Keys identify physical radios. The first option is the normal installation.
// Keep alternate artifact IDs for existing OTA installations and optional modules.
const hardware = byId('hardware'), variant = byId('variant')
const models = repeater ? {
  rak_4631: {
    rak_4631_unified:'Standard · automatic storage detection',
    rak_4631_ethernet:'RAK13800 Ethernet',
    rak_4631:'Legacy · internal storage only',
    rak_4631_gps_power:'Legacy · GPS Power',
    rak_4631_rak15001_slot_c:'Legacy · RAK15001 in slot C',
    rak_4631_w25q16:'Legacy · wired W25Q16 flash'
  },
  rak_3401: {
    rak_3401_unified:'Standard · automatic storage detection',
    rak_3401:'Legacy · internal storage only',
    rak_3401_rak13302_w25q16:'Legacy · RAK13302 with wired W25Q16 flash'
  },
  heltec_v4: {
    heltec_v4:'Standard',
    heltec_v4_r8:'R8',
    heltec_v4_tft:'TFT display',
    heltec_v4_r8_tft:'R8 with TFT display',
    heltec_v4_expansionkit:'Expansion kit'
  },
  heltec_rc32:{heltec_rc32:'With display',heltec_rc32_without_display:'Without display'},
  heltec_rc52:{heltec_rc52:'With display',heltec_rc52_without_display:'Without display'},
  xiao_s3_wio:{xiao_s3_wio:'With GPS',xiao_s3_wio_nogps:'Without GPS'},
  sensecapindicator_lora:{sensecapindicator_lora:'Standard',sensecapindicator_lora_n16r2:'N16R2'}
} : {}
const grouped = new Set(Object.values(models).flatMap(options => Object.keys(options)))

function configureModel(id, name) {
  const options = models[id]
  hardware.hidden = !options
  variant.replaceChildren()
  if (!options) return select(id, name)
  const rak = repeater && id.startsWith('rak_')
  hardware.open = !rak
  byId('hardware-title').textContent = rak ? 'Special hardware or existing installation' : 'Hardware version'
  byId('variant-help').textContent = rak
    ? 'For a new repeater, use Standard (Unified). ' + (id === 'rak_4631' ? 'Choose Ethernet only with a RAK13800. ' : '') + 'For an existing installation, match its current OTA target.'
    : 'Check the hardware version on your radio before flashing.'
  for (const [target, label] of Object.entries(options)) variant.add(new Option(label, target))
  variant.onchange = () => {
    const label = options[variant.value]
    const title = rak && variant.selectedIndex === 0 ? name : name + ' · ' + label
    select(variant.value, title, id)
  }
  variant.onchange()
}

function filter(search, list, results) {
  const normalize = text => text.toLowerCase().replace(/[^a-z0-9]/g, '')
  function update() {
    const terms = search.value.split(/\s+/).map(normalize)
    let count = 0
    for (const row of list.children) {
      const text = normalize(row.textContent + row.title + row.value + (row.dataset.aliases || ""))
      row.hidden = !terms.every(term => text.includes(term))
      if (!row.hidden) count++
    }
    results.textContent = !count ? 'No matches. Try another search.' :
      search.value ? count + (count === 1 ? ' match' : ' matches') : ''
    list.scrollTop = 0
  }
  search.oninput = update
  update()
}
const change = byId('change')
change.onclick = () => {
  if (busy) return
  match.checked = false
  clearSetup()
  byId('node').value = ''
  change.hidden = byId('on-radio').hidden = pair.hidden = byId('installation').hidden = true
  byId('picker').hidden = false
  byId('model').value = ''
  byId('model').oninput()
  byId('model').focus()
}

function deviceImage(id) {
  return '/img/' + (boards[id].image || 'repeater.svg')
}

function select(id, name, model = id) {
  if (busy) return
  byId('picker').hidden = true
  byId('installation').hidden = change.hidden = false
  change.querySelector('img').src = deviceImage(model)
  change.querySelector('span').textContent = name
  const available = families.filter(item => supported(id, item))
  const preferred = available.find(item => item.id === boards[id].preferred)
  const recommended = preferred || available.find(item => item.id === 'meshcore')
  const key = 'companion-choice:' + id + ':' + boards[id].chip
  let saved
  try { if (!repeater) saved = sessionStorage.getItem(key) } catch {}
  const initial = repeater ? available[0] : saved ?
    available.find(item => item.id === saved) : recommended
  const options = byId('options')
  options.replaceChildren()
  for (const family of available) {
    const label = document.createElement('label')
    const radio = document.createElement('input')
    radio.type = 'radio'
    radio.name = 'family'
    radio.value = family.id
    radio.checked = family === initial
    radio.onchange = () => {
      if (busy || !radio.checked) return
      try { sessionStorage.setItem(key, family.id) } catch {}
      chooseFirmware(id, name, family)
    }
    const copy = document.createElement('span')
    const title = document.createElement('strong')
    title.textContent = family.name + ' ' + releaseFor(id, family).version.slice(family.prefix.length).replace(/^mishmesh-|^m9-/, '').split('-')[0]
    const optional = finishProfile(id, family) === 'radio-phone'
    copy.append(title, document.createElement('br'), family.description +
      (optional ? ' You can also use your phone.' : ''))
    if (family === recommended) {
      const reason = document.createElement('small')
      reason.textContent = 'Recommended · ' + (preferred ? boards[id].reason :
        'The preferred build is unavailable. Use MeshCore on this model.')
      copy.append(reason)
    }
    label.append(radio, copy)
    options.append(label)
  }
  retry.hidden = !!initial && families.every(item => !boards[id][item.id] || releaseFor(id, item))
  chooseFirmware(id, name, initial)
  if (!initial && available.length) byId('version').textContent = saved ?
    'Your previous choice is unavailable. Choose a build to continue.' :
    'The recommended builds are unavailable. Choose a build to continue.'
  if (repeater) byId('installation').scrollIntoView({block:'nearest'})
  else (options.querySelector(':checked') || options.querySelector('input') || retry).focus()
}

function buildName(image) {
  return image.version.replace(/^(companion|cascade|repeater|mishmesh|wadamesh|squatch|solo)-/, '')
    .split('-halo-keymind-')[0]
}

function chooseFirmware(id, name, family, previous = false) {
  if (busy) return
  const current = family && releaseFor(id, family)
  const older = current?.previous
  const revision = byId('revision')
  const available = older && older.version !== current.version &&
    supported(id, family, older) &&
    (!repeater || older.boards?.[id]?.target === boards[id].target)
  byId('revision-label').hidden = !available
  revision.replaceChildren()
  if (available) {
    revision.add(new Option('Current · ' + buildName(current), 'current'))
    revision.add(new Option('Previous · ' + buildName(older), 'previous'))
    revision.value = previous ? 'previous' : 'current'
    revision.onchange = () => chooseFirmware(id, name, family, revision.value === 'previous')
  }
  release = previous && available ? older : current
  byId('downgrade').hidden = release === current
  byId('version').textContent = family?.name || 'No verified firmware available for this radio.'
  const standalone = release?.qualified === false
  const assets = byId('package-links')
  assets.hidden = !standalone
  assets.open = false
  const links = byId('package-list')
  links.replaceChildren()
  if (standalone) {
    const packages = esp(id) ? [['Update BIN', id+'.bin'], ['Full install BIN (erases data)',id+'-merged.bin']] :
      [['DFU ZIP',id+'.zip'], ['UF2',id+'.uf2']]
    for (const [label,file] of [...packages, ['Checksums','report.json'], ['Source','source.tar.gz'],
                                 ['Regional changes','regional.patch'], ['Notices','NOTICES.txt']]) {
      const link = document.createElement('a')
      link.textContent = label
      link.href = '/firmware/'+release.folder+'/'+file
      link.download = file
      const row = document.createElement('li')
      row.append(link)
      links.append(row)
    }
  }
  byId('validation').textContent = !release ? '' : standalone && id === 'tlora_pager' ?
    'Squatch Mesh automatically detects the SX1262 or LR1121 at startup. Use a 915 MHz Pager. Back up your identity and channels before switching firmware.' : standalone ?
    'Back up your identity and channels before switching firmware. Check the hardware version before flashing.' : family.id !== 'meshcore' ?
    'Experimental · Back up first. Hardware and migration testing pending.' :
    id === 'rak_4631' ?
    'RAK4631 · Regional defaults confirmed on hardware.' :
    id === 'pocket_ranger' ? 'Standard Ranger · Button gestures confirmed on hardware. PRO untested.' :
    'Experimental · Awaiting hardware testing on this model.'
  pair.hidden = byId('on-radio').hidden = true
  selected = id
  if (repeater) {
    clearSetup()
    byId('provision').hidden = false
    byId('version').textContent = 'KeyMind Cascade ' + release.version.split('-')[1] + ' · Repeater'
    byId('validation').textContent = 'Experimental · Hardware testing pending.'
  }
  match.checked = false
  mode.value = ''
  byId('setup').hidden = !release
  byId('esp').hidden = !esp()
  byId('v4-only').hidden = id !== 'heltec_v4'
  byId('v4-revision').hidden = id !== 'heltec_v4' || family?.id !== 'cascade'
  byId('pico').hidden = !manual()
  byId('uf2').open = manual()
  byId('confirm').hidden = byId('actions').hidden = manual()
  byId('nordic').hidden = esp() || manual()
  byId('uf2').hidden = repeater || esp()
  byId('ranger').hidden = id !== 'pocket_ranger'
  byId('tracker').hidden = id !== 'sensecap_t1000e'
  byId('reset').hidden = id === 'sensecap_t1000e'
  byId('warning').hidden = true
  byId('confirm').querySelector('span').textContent = 'I checked the model. My radio is a ' + name + '.'
  download.href = release ? '/firmware/' + (release.folder || release.version) + '/' + id + '.uf2' : '#'
  download.download = id + '-' + release?.version + '-rdumesh.uf2'
  status.textContent = manual() ? 'Install using the UF2 file below.' : navigator.serial ? 'Use Chrome or Edge on a computer.' : esp() ? 'Use desktop Chrome or Edge to flash this ESP32 board.' : 'USB flashing needs desktop Chrome or Edge. '
  progress.hidden = true
  controls()
}

async function loadStandalone() {
  const staged = await (await fetchFile('/standalone.json')).json()
  for (const [id, entry] of Object.entries(staged)) {
    const {hardware, family, target, reason, help, release: image} = entry
    const item = families.find(f => f.id === family)
    if (!item || ['meshcore','cascade'].includes(family) || !/^[a-z0-9_]+$/.test(id) ||
        image.board !== id || !target || image.target !== target || image.qualified !== false ||
        !image.version.startsWith(item.prefix) || !/^standalone-[a-z0-9_]+-[0-9a-f]{20}$/.test(image.folder)) continue
    const board = boards[id] || hardware
    if (!board.chip || (board.parent && !boards[board.parent])) continue
    const suffixes = board.chip === 'nrf52' ? ['.zip','.uf2'] : ['.bin','-merged.bin']
    if (!suffixes.every(ext => /^[a-f0-9]{64}$/.test(image.files?.[id+ext]))) continue
    boards[id] = board
    board[family] = target
    board.preferred = family
    board.reason = reason
    board.finish = {...board.finish, [family]:'radio'}
    board.radioHelp = {...board.radioHelp, [family]:help}
    item.byBoard ??= new Map()
    item.byBoard.set(id, image)
  }
}

async function init() {
  if (repeater) provisioning = await import('./repeater.js?v=8')
  else {
    boards = await (await fetchFile('/boards.json')).json()
    await loadStandalone().catch(error => console.warn('Standalone packages unavailable',error))
    for (const [id, board] of Object.entries(boards)) {
      if (!board.parent || !boards[board.parent] || !board.accessory) continue
      models[board.parent] ??= {[board.parent]: 'Standard'}
      models[board.parent][id] = board.accessory
      grouped.add(id)
    }
  }
  await Promise.allSettled(families.map(async family => {
    if (!repeater && !Object.values(boards).some(board => board[family.id])) return
    if (!repeater && !['meshcore','cascade'].includes(family.id)) {
      family.byBoard ??= new Map()
      await Promise.allSettled(Object.entries(boards).map(async ([id, board]) => {
        if (!board[family.id] || !board.approved?.[family.id] || !/^[a-z0-9_]+$/.test(id)) return
        const data = await (await fetchFile('/' + family.id + '-' + id + '.json')).json()
        if (data.qualified === true && data.board === id && data.family === family.id &&
            data.target === board[family.id] && data.version.startsWith(family.prefix) &&
            /^rdu[0-9]+-[a-zA-Z0-9._-]+$/.test(data.folder) &&
            data.folder === board.approved[family.id].tag && data.folder.endsWith('-' + data.version))
          family.byBoard.set(id, data)
      }))
      return
    }
    const data = await (await fetchFile(family.path)).json()
    if (data.version.startsWith(family.prefix) && /^[a-zA-Z0-9.-]+$/.test(data.version)
        && (!data.folder || /^rdu[0-9]+-[a-zA-Z0-9.-]+$/.test(data.folder)))
      family.release = data
  }))
  if (repeater) boards = families[0].release.boards
  // The companion and repeater catalogs use the same physical model IDs.
  const radios = {
    sensecap_t1000e:'LR1110', thinknode_m3:'LR1110', thinknode_m4:'LR1110',
    thinknode_m7:'LR1110', thinknode_m9:'LR1110', minewsemi_me25ls01:'LR1110',
    wio_wm1110:'LR1110', muzi_base_duo:'LR1121'
  }
  for (const [id, radio] of Object.entries(radios)) {
    if (boards[id] && !boards[id].name.includes(radio)) boards[id].name += ' ('+radio+')'
  }
  const order = new Intl.Collator('en', {numeric:true, sensitivity:'base'})
  const devices = Object.entries(boards).filter(([id]) => {
    if (grouped.has(id) && !models[id]) return false
    const targets = models[id] ? Object.keys(models[id]) : [id]
    return !repeater || targets.every(target => boards[target] && families.some(family => supported(target, family)))
  }).map(([id, {name, maker}]) => ({
    id, name: id === 'rak_3401' ? 'RAK3401' : name, maker: maker === 'RAK WisBlock' ? 'RAK' : maker
  }))
  if (!devices.length) throw Error('No installable packages')
  devices.sort((a,b) => order.compare(a.maker,b.maker) || order.compare(a.name,b.name))
  for (const {id, name, maker} of devices) {
    const label = document.createElement('button')
    label.className = 'board'
    label.innerHTML = '<img alt=""><span></span><b></b>'
    label.value = id
    label.title = boards[id].upstream || name
    label.querySelector('img').src = deviceImage(id)
    label.querySelector('span').textContent = maker
    label.querySelector('b').textContent = name
    if (models[id]) label.dataset.aliases = Object.entries(models[id]).flat().join(' ')
    label.addEventListener('click', () => configureModel(id, name))
    choices.append(label)
  }
  filter(byId('model'), choices, byId('count'))
}
match.onchange = controls
window.addEventListener('beforeunload', e => {
  if (busy) { e.preventDefault(); e.returnValue = true }
})
byId('dfu').onclick = async () => {
  if (busy || esp() || manual() || !match.checked) return
  pair.hidden = byId('on-radio').hidden = true
  busy = true
  controls()
  progress.hidden = true
  try {
    await Dfu.forceDfuMode(await navigator.serial.requestPort())
    status.textContent = 'Look for the radio’s USB drive. When it appears, choose Flash or Erase.'
  } catch (error) {
    status.textContent = error.name === 'NotFoundError' ? 'No port selected.' : 'Couldn’t start DFU. Close other serial apps or enter DFU manually.'
  } finally {
    busy = false
    controls()
  }
}

async function verifiedBlob(url, expected) {
  const blob = await (await fetchFile(url)).blob()
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', await blob.arrayBuffer()))
  const digest = Array.from(hash, b => b.toString(16).padStart(2,'0')).join('')
  if (digest !== expected) throw Error('Checksum mismatch')
  if (!esp()) {
    const images = await readDfuPackage(blob)
    if (images.length !== 1 || images[0].mode !== DfuMode.APPLICATION) throw Error('Invalid package')
  }
  return blob
}

async function finish(port, reconnect = false) {
  progress.hidden = true
  resume.hidden = done.hidden = true
  try {
    const result = await provisioning.provision(port, {...settings(),reconnect}, text => {status.textContent = text})
    byId('result').textContent = result.name + (keep.checked ? ' · Existing settings preserved. Radio preset and forwarding verified.' : ' · RDUMesh settings and admin password verified.')
    byId('time-result').hidden = !result.timeStatus
    byId('time-result').textContent = result.timeStatus || ''
    byId('policy-result').hidden = !provisioning.matchesPolicy(result)
    byId('gps-result').hidden = !result.gps
    byId('gps-result').textContent = result.gps || ''
    byId('announcement').hidden = !result.announcement
    byId('announcement').textContent = result.announcement || ''
    byId('key').textContent = result.key
    byId('password').value = byId('again').value = ''
    status.textContent = result.canAnnounce === false ? 'Repeater configured. Check position advertising.' :
      result.clockNote ? 'Setup complete. '+result.clockNote : 'Setup complete.'
    done.hidden = false
    done.scrollIntoView({block:'nearest'})
  } catch (error) {
    status.textContent = 'Firmware transferred. Setup incomplete. ' +
      (error.name === 'Error' ? error.message : 'Wait for the restart and select the repeater’s USB port.')
    resume.hidden = false
  }
}
resume.onclick = async () => {
  if (busy || !ready()) return
  busy = true
  controls()
  try { await finish(await navigator.serial.requestPort(), true) }
  catch { status.textContent = 'Select the restarted repeater to finish setup.' }
  finally { busy = false; controls() }
}
install.onclick = () => transfer(false)
byId('erase').onclick = () => transfer(true)
async function transfer(eraseOnly) {
  if (busy || manual() || !match.checked || !release) return
  const family = families.find(item => [releaseFor(selected, item), releaseFor(selected, item)?.previous].includes(release) &&
    supported(selected, item, release))
  if (!family) return
  pair.hidden = byId('on-radio').hidden = true
  if (repeater && (!ready() || (eraseOnly && keep.checked))) return
  done.hidden = resume.hidden = true
  if (eraseOnly && esp()) return
  if (eraseOnly || mode.value === 'new') {
    const name = byId('change').querySelector('span').textContent
    if (!confirm('Erase ' + name + '? This permanently removes your identity, contacts and settings. Make sure you have a backup.')) return
  }
  busy = true
  controls()
  let writing = false
  try {
    status.textContent = 'Select your radio’s USB serial port.'
    const port = await navigator.serial.requestPort()
    status.textContent = 'Checking firmware…'
    const erase = mode.value === 'new'
    const file = selected + (esp() ? (erase ? '-merged.bin' : '.bin') : '.zip')
    let blob = await verifiedBlob('/firmware/' + (release.folder || release.version) + '/' + file, release.files[file])
    if (eraseOnly) {
      const version = boards[selected].erase
      const utility = version.endsWith('.zip') ? version : 'FLASH_ERASE_nrf52_softdevice_' + version + '.zip'
      const hashes = await (await fetchFile('/erasers.json')).json()
      blob = await verifiedBlob('/' + utility, hashes[version])
    }
    progress.value = 0
    progress.hidden = false
    writing = true
    status.textContent = eraseOnly ? 'Sending erase utility. Keep your radio connected.' : 'Installing firmware. Keep your radio connected.'
    if (esp()) await flashEsp(port, blob, erase)
    else await new Dfu(port).dfuUpdate(blob, n => { progress.value = n })
    if (repeater && !eraseOnly) {
      status.textContent = 'Firmware transferred. Waiting for the repeater to restart…'
      await new Promise(resolve => setTimeout(resolve,4000))
      await finish(port)
      return
    }
    if (!eraseOnly) showNextStep(selected, family)
    status.textContent = eraseOnly ? 'Erase utility sent. Wait for the restart. If the drive is missing, enter DFU again. Then choose Flash.' : 'Transfer complete. Wait for your radio to restart.'
  } catch (error) {
    progress.hidden = true
    status.textContent = error.name === 'PartitionMismatch'
      ? 'Radio storage layout differs. Nothing was written. Back up before choosing a fresh install.'
      : writing
      ? esp() ? 'ESP32 transfer failed. Check the board, close other serial apps and retry in BOOT mode.' : 'Transfer failed. Check the cable, close other serial apps and enter bootloader mode again. '
      : error.name === 'NotFoundError' ? 'No port selected. Your radio is unchanged.'
      : error.name === 'SecurityError' ? 'USB access blocked. Allow serial access or use the UF2 file.'
      : 'Couldn’t verify the firmware. Nothing was written. Reload the page before trying again.'
  } finally {
    if (!eraseOnly) match.checked = false
    busy = false
    controls()
  }
}
init().catch(error => { console.error(error); byId('count').textContent = 'Couldn’t load verified firmware. Please reload.' })

async function flashEsp(port, blob, eraseAll) {
  const {Transport, ESPLoader} = await import('./lib/esp32.js')
  const transport = new Transport(port, true)
  const loader = new ESPLoader({transport, baudrate:115200, romBaudrate:115200})
  try {
    await loader.main()
    if (loader.chip.CHIP_NAME !== boards[selected].chip) throw Error('Wrong chip')
    await loader.flashId()
    if (!eraseAll) {
      // The Full image may use a larger app slot than the standard image.
      const file = selected + '-merged.bin'
      const merged = await verifiedBlob('/firmware/' + (release.folder || release.version) + '/' + file, release.files[file])
      const expected = new Uint8Array(await merged.slice(0x8000, 0x8c00).arrayBuffer())
      const current = await loader.readFlash(0x8000, 4096)
      if (expected.length !== 3072 || !expected.every((byte, i) => byte === current[i]))
        throw new DOMException('Different partition layout', 'PartitionMismatch')
    }
    await loader.writeFlash({
      fileArray:[{address:eraseAll ? 0 : 0x10000, data:new Uint8Array(await blob.arrayBuffer())}],
      eraseAll, compress:true, flashSize:'keep', flashMode:'keep', flashFreq:'keep',
      reportProgress:(_, written, total) => { progress.value = 100 * written / total }
    })
    await loader.after('hard_reset')
  } finally {
    await transport.disconnect()
  }
}
