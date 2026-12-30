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
  {name:'KeyMind Cascade',path:'/repeater.json',prefix:'repeater-',description:'KeyMind Cascade'}
] : [
  {name:'MeshCore', path:'/manifest.json', prefix:'companion-', description:'RDUMesh defaults · Standard Bluetooth companion'},
  {name:'KeyMind Cascade', path:'/cascade.json', prefix:'cascade-', description:'RDUMesh defaults · Additional power controls and custom alerts'}
]
const mode = byId('mode')
const pair = byId('pair')
const esp = (id = selected) => boards[id].chip.startsWith('ESP32')
const manual = (id = selected) => boards[id].chip === 'uf2'
function supported(id, family) {
  const extensions = esp(id) ? ['.bin', '-merged.bin'] : manual(id) ? ['.uf2'] : ['.zip', '.uf2']
  return extensions.every(ext => family.release?.files?.[id + ext])
}
function clearSetup() {
  done.hidden = resume.hidden = true
  byId('password').value = byId('again').value = ''
  keep.checked = false
}
function settings() {
  return {name:byId('node').value.trim(), password:byId('password').value,
    preserve:keep.checked, gpsControl:boards[selected].gpsControl,
    version:release.version.slice('repeater-'.length)}
}
function ready() {
  if (!repeater || keep.checked) return true
  const {name,password} = settings()
  const valid = provisioning.validSettings(name,password)
  const same = password === byId('again').value
  byId('hint').textContent = !valid ? 'Use a name starting with a letter or number (up to 24 characters) and 8–15 printable ASCII password characters without spaces. Avoid the default password.' : !same ? 'Passwords must match.' : ''
  return valid && same
}
byId('provision').oninput = () => {done.hidden = true; controls()}
function confirmModel() {
  done.hidden = resume.hidden = true
  if (mode.value === 'new') keep.checked = false
  pair.hidden = true
  match.checked = false
  byId('warning').hidden = mode.value !== 'new'
  byId('confirm').querySelector('span').textContent = mode.value === 'new'
    ? 'I checked the model and agree to erase all data on my ' + boards[selected].name + '.'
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
  install.disabled = manual() || busy || !match.checked || !navigator.serial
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
    resume.disabled = busy || !valid
    if (keep.checked) byId('erase').disabled = true
    document.querySelector('.roles').inert = busy
  }
  install.textContent = mode.value === 'new' ? 'Erase and flash' : 'Flash'
  firmware.disabled = busy || !release
  retry.disabled = busy
  mode.disabled = busy
  match.disabled = busy || (esp() && !mode.value)
  byId('change').disabled = busy
  download.hidden = busy || esp()
}

function filter(search, list, results) {
  const normalize = text => text.toLowerCase().replace(/[^a-z0-9]/g, '')
  function update() {
    const terms = search.value.split(/\s+/).map(normalize)
    let count = 0
    for (const row of list.children) {
      const text = normalize(row.textContent + row.title + row.value)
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
  change.hidden = byId('pair').hidden = byId('installation').hidden = true
  byId('picker').hidden = false
  byId('model').value = ''
  byId('model').oninput()
  byId('model').focus()
}

function deviceImage(id) {
  return '/img/' + (boards[id].image || 'repeater.svg')
}

function select(id, name) {
  if (busy) return
  byId('picker').hidden = true
  byId('installation').hidden = change.hidden = false
  change.querySelector('img').src = deviceImage(id)
  change.querySelector('span').textContent = name
  firmware.replaceChildren()
  for (const family of families) {
    if (!supported(id, family)) continue
    const version = family.release.version.slice(family.prefix.length).split('-')[0]
    firmware.add(new Option(family.name + ' ' + version, family.name))
  }
  retry.hidden = families.every(item => item.release)
  if (!firmware.options.length) firmware.add(new Option('Firmware unavailable', ''))
  firmware.selectedIndex = 0
  firmware.onchange = () => chooseFirmware(id, name)
  chooseFirmware(id, name)
  if (repeater) byId('installation').scrollIntoView({block:'nearest'})
  else if (firmware.options.length) firmware.focus()
}

function chooseFirmware(id, name) {
  if (busy) return
  const family = families.find(item => item.name === firmware.value)
  release = family?.release
  byId('version').textContent = family?.description || 'No verified firmware available for this radio.'
  byId('validation').textContent = !release ? '' : family !== families[0] ?
    'Experimental · Back up first. Hardware and migration testing pending.' :
    id === 'rak_4631' ?
    'RAK4631 · Regional defaults confirmed on hardware.' :
    id === 'pocket_ranger' ? 'Standard Ranger · Button gestures confirmed on hardware. PRO untested.' :
    'Experimental · Awaiting hardware testing on this model.'
  pair.hidden = true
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
  byId('v4-revision').hidden = id !== 'heltec_v4' || family !== families[1]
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

async function init() {
  if (repeater) provisioning = await import('./repeater.js?v=1')
  else boards = await (await fetchFile('/boards.json')).json()
  await Promise.allSettled(families.map(async family => {
    const data = await (await fetchFile(family.path)).json()
    if (data.version.startsWith(family.prefix) && /^[a-zA-Z0-9.-]+$/.test(data.version)
        && (!data.folder || /^rdu[0-9]+-[a-zA-Z0-9.-]+$/.test(data.folder)))
      family.release = data
  }))
  if (repeater) boards = families[0].release.boards
  const order = new Intl.Collator('en', {numeric:true, sensitivity:'base'})
  const devices = Object.entries(boards).filter(([id]) => families.some(family => supported(id, family))).map(([id, {name, maker}]) => ({
    id, name, maker: maker === 'RAK WisBlock' ? 'RAK' : maker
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
    label.addEventListener('click', () => select(id, name))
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
  pair.hidden = true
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
    byId('key').textContent = result.key
    byId('password').value = byId('again').value = ''
    status.textContent = 'Setup complete.'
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
  pair.hidden = true
  if (repeater && !eraseOnly && !ready()) return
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
    if (!eraseOnly) pair.hidden = false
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
