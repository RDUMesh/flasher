import {profiles, modeOf, filters, transition} from './nordic-usb.js'
import {mount} from './webmcp.js?v=compat1'
import {loadCatalog} from './catalog.js?v=rooms1'
let families, models, supported, finishProfile, releaseFor, hasPrevious
import {Dfu, DfuMode, readDfuPackage} from './lib/dfu.js'

const byId = id => document.getElementById(id)
const choices = byId('choices'), status = byId('status'), match = byId('match')
const install = byId('install'), download = byId('download')
const progress = document.querySelector('progress')
let boards, release, selected, busy = false
const firmware = byId('firmware')
const retry = byId('retry')
retry.onclick = () => location.reload()
const role = new URLSearchParams(location.search).get('role')
const room = role === 'room-server'
const managed = room || role === 'repeater'
const keep = byId('keep'), resume = byId('resume'), done = byId('done')
const delivery=byId('delivery')
let report, setupKey
function setupStatus() {
  if (byId('installation').hidden || !release) return {phase:'picker',checks:[],pending:['Select a build']}
  const target={id:selected,folder:release.folder || release.version}
  if (busy) return {...target,phase:'busy',checks:[],pending:['Wait for the operator action to finish']}
  if (report) return {...target,...report}
  const pending = manual() ? ['Manual UF2 installation outside this page'] : ['Review hardware and back up before flashing']
  if (managed && !keep.checked) pending.push('Review the public name and enter passwords manually')
  return {...target,phase:'review',checks:[],pending}
}
let provisioning
byId(managed ? role+'-role' : 'companion-role').setAttribute('aria-current','page')
if (managed) {
  if (room) {
    byId('provision').querySelector('legend').textContent = 'Room server settings'
    byId('keep-label').lastChild.textContent = 'Update an existing Cascade room server and keep its settings'
    byId('credentials').querySelector('p').textContent = 'On supported room servers, saved coordinates are shared in local and flood adverts and may appear on public maps.'
    byId('name-label').textContent = 'Room server name (required)'
    byId('node').placeholder = 'Room name'
    byId('node').required = true
    byId('name-help').textContent = 'Choose a public name up to 24 characters.'
    byId('room-access').hidden = false
    byId('setup-note').textContent = 'Setup replaces the name, admin and guest passwords, radio settings and advert intervals. Keep the radio connected until verified.'
  }
  byId('intro').textContent = room ? 'Host a chat room with KeyMind Cascade.' : 'Extend the mesh with a KeyMind Cascade repeater.'
  byId('firmware-label').hidden = firmware.hidden = true
  byId('defaults').innerHTML = '<summary>RDUMesh settings</summary><p></p>'
}
const mode = byId('mode')
const pair = byId('pair')
const esp = (id = selected) => boards[id].chip.startsWith('ESP32')
const manual = (id = selected) => boards[id].chip === 'uf2'
function showNextStep(id, family, restarted) {
  const lines=['Firmware download verified',family.name+' · '+buildName(release)+' transferred']
  if (['meshcore','cascade'].includes(family.id)) lines.push('RDUMesh regional defaults included')
  if (restarted) lines.push('Radio restarted and reconnected')
  byId('delivered-board').textContent=change.querySelector('span').textContent
  byId('delivery-title').textContent=restarted ? 'Your radio is ready!' : 'Firmware transferred'
  byId('delivered-checks').replaceChildren(...lines.map(text=>{
    const item=document.createElement('li')
    item.textContent=text
    return item
  }))
  byId('startup').hidden=restarted
  byId('startup').textContent=esp() ? 'Restart requested. Check the radio for startup.' : 'Startup could not be confirmed over USB.'
  byId('disconnect').textContent=restarted ? 'You can now unplug your device.' :
    'Wait for your radio to restart before unplugging it.'
  delivery.hidden=false
  delivery.focus({preventScroll:true})
  delivery.scrollIntoView({block:'start'})

  const profile = finishProfile(id, family)
  if (profile === 'phone') pair.hidden = false
  if (profile === 'radio' || profile === 'radio-phone') {
    byId('radio-help').textContent = boards[id].radioHelp[family.id]
    byId('optional-phone').hidden = profile !== 'radio-phone'
    byId('on-radio').hidden = false
  }
}

function resetSession() {
  setupKey=undefined
  const backup=byId('rule-backup')
  if (backup.href) URL.revokeObjectURL(backup.href)
  backup.removeAttribute('href')
  backup.hidden=true
}
function bindRadio(key) {
  if (setupKey && key!==setupKey) throw Error('Different radio. Reconnect the original radio to continue.')
  setupKey=key
}
function saveBackup(snapshot) {
  const backup=byId('rule-backup')
  if (!backup.hidden) return
  backup.href=URL.createObjectURL(new Blob([JSON.stringify(snapshot,null,2)],{type:'application/json'}))
  backup.hidden=false
}
function clearSetup() {
  delivery.hidden=true
  resetSession()
  done.hidden = resume.hidden = true
  byId('password').value = byId('again').value = ''
  byId('guest').value = 'hello'
  keep.checked = false
  byId("replace-filters").checked=false
}
function settings() {
  return {room, guest:byId('guest').value, name:byId('node').value.trim(), password:byId('password').value,
    replaceFilters:byId("replace-filters").checked, preserve:keep.checked, gpsControl:release.boards?.[selected]?.gpsControl ?? boards[selected].gpsControl,
    version:release.boards?.[selected]?.consoleVersion ?? release.version.slice(role.length+1)}
}
function updateWithRules() {
  return keep.checked && byId('replace-filters').checked
}
function ready() {
  if (!managed || keep.checked) return true
  const values = settings()
  const error = provisioning.settingsError(values) ||
    (!byId('again').value ? ['again','Confirm your admin password.'] :
    values.password !== byId('again').value ? ['again','Passwords do not match.'] : null)
  for (const field of ['node','password','again','guest']) {
    const invalid = error?.[0] === field
    byId(field).setAttribute('aria-invalid',String(invalid && !!byId(field).value))
    byId(field+'-error').textContent = invalid ? error[1] : ''
  }
  byId('hint').textContent = values.password.length + ' / 15 characters · Minimum 8 · No spaces'
  return !error
}
byId('provision').oninput = () => {done.hidden = true; controls()}
const fresh=byId('fresh')
fresh.onchange=confirmModel
function confirmModel() {
  done.hidden = resume.hidden = true
  if (mode.value === 'new' || fresh.checked) keep.checked = false
  delivery.hidden = pair.hidden = byId('on-radio').hidden = true
  match.checked = false
  byId('warning').hidden = mode.value !== 'new'
  updateConfirmation()
  controls()
}
function updateConfirmation() {
  byId('confirm').querySelector('span').textContent = mode.value === 'new' || fresh.checked
    ? 'I checked the model and agree to erase all data on my ' + byId('change').querySelector('span').textContent + '.'
    : 'I checked the model. My radio is a ' + byId('change').querySelector('span').textContent + '.'
}
mode.onchange = confirmModel

async function fetchFile(path) {
  const response = await fetch(path, {cache:'no-store'})
  if (!response.ok) throw Error('Release unavailable')
  return response
}

function usbProfile() {
  if (managed && selected==='heltec_t096') return profiles.heltec
  if (managed) return /^rak_4631(?:_|$)/.test(selected) ? profiles.standard : null
  const board=boards[selected]
  return board.chip==='nrf52' ? profiles[(boards[board.parent] || board).usbProfile] : null
}
const autoDfu = () => !!usbProfile()
byId('again-install').onclick=()=>{
  delivery.hidden=pair.hidden=byId('on-radio').hidden=true
  report=null
  mode.value=''
  confirmModel()
  status.textContent='Choose an installation type.'
  mode.focus()
}
function controls() {
  install.disabled = !release || manual() || busy || !match.checked || !navigator.serial
  for (const action of ['erase','dfu']) {
    byId(action).hidden = esp()
    byId(action).disabled = install.disabled || esp()
  }
  byId('install-mode').hidden = manual() || (managed && !esp())
  byId('dfu').hidden = esp() || autoDfu()
  byId('manual-dfu').hidden = autoDfu()
  byId('auto-dfu').hidden = !autoDfu()
  document.querySelector('.roles').inert = busy
  if (managed) {
    if (autoDfu()) byId('reset').hidden = true
    byId('fresh-label').hidden = esp() || keep.checked
    fresh.disabled = busy
    const guide = byId('ble-guide')
    guide.hidden = !installRakLoader() && !automaticRecovery()
    guide.textContent = installRakLoader()
      ? 'Flashing automatically installs OTAFIX 2.4.25, then rewrites Cascade. Older bootloaders can overwrite the application during this step. Requires a RAK4631 with S140 6.1.1. Keep USB connected through all restarts.'
      : 'Cascade checks for a compatible OTAFIX update about 70 seconds after startup. Keep power connected through any restart.'
    byId('keep-label').hidden = mode.value === 'new' || fresh.checked
    byId('credentials').hidden = keep.checked
    const supportedFilters=!room && release?.version==='repeater-'+provisioning?.build
    const erasing=fresh.checked || mode.value==='new'
    byId('filters').hidden=!supportedFilters || erasing || busy || !done.hidden
    if(!supportedFilters || erasing)byId('replace-filters').checked=false
    byId('provision').disabled = busy
    const valid = ready()
    install.disabled ||= !valid
    byId('erase').disabled ||= !valid
    resume.disabled = busy || !valid
    if (keep.checked) byId('erase').disabled = true
  }
  byId('erase-note').hidden = !managed || esp() || manual() || keep.checked
  byId('erase').hidden = !managed || esp() || fresh.checked
  install.textContent = managed
    ? keep.checked ? (updateWithRules() ? 'Update firmware and apply RDUMesh rules' : 'Update and preserve settings') : fresh.checked || mode.value === 'new' ? 'Erase, flash and configure' : 'Flash and configure'
    : mode.value === 'new' ? 'Erase and flash my radio' : 'Flash my radio'
  byId('revision').disabled = busy
  variant.disabled = busy
  firmware.disabled = busy
  retry.disabled = busy
  mode.disabled = busy
  match.disabled = busy || ((esp() || !managed) && !mode.value)
  byId('change').disabled = busy
  download.hidden = !release || busy || esp()
}

// Keys identify physical radios. The first option is the normal installation.
// Keep alternate artifact IDs for existing OTA installations and optional modules.
const hardware = byId('hardware'), variant = byId('variant')
function configureModel(id, name, target) {
  const options = models[id]
  hardware.hidden = !options
  variant.replaceChildren()
  if (!options) return select(id, name)
  const rak = managed && id.startsWith('rak_')
  hardware.open = !rak
  byId('hardware-title').textContent = rak ? 'Special hardware or existing installation' : 'Hardware version'
  byId('variant-help').textContent = rak
    ? room ? 'Choose Ethernet only with a RAK13800.' : 'For a new repeater, use Standard (Unified). ' + (id === 'rak_4631' ? 'Choose Ethernet only with a RAK13800. ' : '') + 'For an existing installation, match its current OTA target.'
    : 'Check the hardware version on your radio before flashing.'
  for (const [target, label] of Object.entries(options)) variant.add(new Option(label, target))
  variant.onchange = () => {
    const label = options[variant.value]
    const title = rak && variant.selectedIndex === 0 ? name : name + ' · ' + label
    select(variant.value, title, id)
  }
  if (target) variant.value = target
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
let toolSelected = false
document.addEventListener('input', () => { toolSelected = false }, true)
change.onclick = () => {
  toolSelected = false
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
  try { if (!managed) saved = sessionStorage.getItem(key) } catch {}
  const initial = managed ? available[0] : saved ?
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
    title.textContent = family.name
    const optional = finishProfile(id, family) === 'radio-phone'
    copy.append(title, document.createElement('br'), family.description +
      (optional ? ' You can also use your phone.' : ''))
    if (family === recommended) {
      const reason = document.createElement('small')
      reason.textContent = preferred ? 'Recommended' :
        'The preferred build is unavailable. Use MeshCore on this model.'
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
  if (managed) byId('installation').scrollIntoView({block:'nearest'})
  else (options.querySelector(':checked') || options.querySelector('input') || retry).focus()
}

function buildName(image) {
  return image.version.replace(/^(companion|cascade|room-server|repeater|mishmesh|wadamesh|squatch|solo)-/, '')
    .split('-halo-keymind-')[0]
}

function automaticRecovery() {
  return managed && !installRakLoader() && !keep.checked && release?.boards?.[selected]?.installer === '2.4.22'
}

const rakBoot = 'wiscore_rak4631_auto_bootloader-v0.11.0-OTAFIX2.4.25-bl.zip'
const rakDigest = '9ff8a86b380a305c27600224f39f9beb38baee9a0b631bf1fe080021e9455455'
let verifyLoader = false
function installRakLoader() {
  if (role === 'repeater') return /^rak_4631(?:_|$)/.test(selected)
  return room && fresh.checked && selected === 'rak_4631' &&
    release?.boards?.[selected]?.freshBootloader === rakBoot
}

function chooseFirmware(id, name, family, previous = false) {
  toolSelected = false
  if (busy) return
  const current = family && releaseFor(id, family)
  const revision = byId('revision')
  const older = current?.previous
  const available = hasPrevious(id,family,current)
  byId('revision-label').hidden = !available
  revision.replaceChildren()
  if (available) {
    revision.add(new Option('Latest stable · ' + buildName(current), 'current'))
    revision.add(new Option('Previous · ' + buildName(older), 'previous'))
    revision.value = previous ? 'previous' : 'current'
    revision.onchange = () => chooseFirmware(id, name, family, revision.value === 'previous')
  }
  release = previous && available ? older : current
  byId('downgrade').hidden = release === current
  byId('version').textContent = !release ? 'No verified firmware available for this radio.' :
    available ? '' : 'Latest stable · ' + buildName(release)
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
  delivery.hidden = pair.hidden = byId('on-radio').hidden = true
  report = null
  selected = id
  verifyLoader = false
  if (managed) {
    clearSetup()
    byId('provision').hidden = false
    byId('version').textContent = 'KeyMind Cascade · ' + (room ? 'Room Server' : 'Repeater') + (available ? '' : ' · ' + buildName(release))
    byId('validation').textContent = 'Experimental · Hardware testing pending.'
  }
  match.checked = false
  fresh.checked = false
  mode.value = ''
  byId('setup').hidden = !release
  byId('esp').hidden = !esp()
  byId('v4-only').hidden = id !== 'heltec_v4'
  byId('v4-revision').hidden = id !== 'heltec_v4' || family?.id !== 'cascade'
  byId('pico').hidden = !manual()
  byId('uf2').open = manual()
  byId('confirm').hidden = byId('actions').hidden = manual()
  byId('nordic').hidden = esp() || manual()
  byId('uf2').hidden = managed || esp()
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

// Never consume a hardware confirmation, persist a preference or replace form input.
function prepare(device, build, publicName) {
  if (busy || !delivery.hidden || match.checked || mode.value || fresh.checked || keep.checked || byId('node').value ||
      byId('password').value || byId('again').value || (room && byId('guest').value !== 'hello') || !done.hidden || !resume.hidden)
    return {error:'Finish or clear the current setup manually before changing targets.'}
  if (!device) {
    if (toolSelected) change.click()
    return
  }
  const {id,model,name,role} = device
  const family = families.find(item=>item.id===build.family)
  configureModel(model,name,id)
  const option = Array.from(byId('options').querySelectorAll('input')).find(o=>o.value===family.id)
  option.checked = true
  chooseFirmware(id,change.querySelector('span').textContent,family,build.previous)
  if (selected !== id || (release?.folder || release?.version) !== build.folder) {
    change.click()
    return {error:'Selection changed. Select manually.'}
  }
  if (models[model]) hardware.open = true
  const warnings = ['Back up first. Check the exact hardware variant and perform installation yourself.']
  for (const key of ['validation','downgrade','v4-only','v4-revision','tracker']) {
    const element=byId(key)
    if (element.getClientRects().length && element.textContent) warnings.push(element.textContent.trim())
  }
  if (managed && publicName) {
    byId('node').value = publicName
    controls()
    byId('node').scrollIntoView({block:'nearest'})
  }
  toolSelected = true
  return {id,role,build,warnings,confirmed:false}
}

async function init() {
  if (managed) {
    provisioning = await import('./repeater.js?v=rules3')
    byId('defaults').querySelector('p').textContent = room ? provisioning.roomDescription : provisioning.description
  }
  const catalog = await loadCatalog(managed ? role : 'companion',fetchFile)
  const {devices} = catalog
  ;({boards, families, models, supported, finishProfile, releaseFor, hasPrevious} = catalog)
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
  return catalog
}
match.onchange = controls
window.addEventListener('beforeunload', e => {
  if (busy) { e.preventDefault(); e.returnValue = true }
})
byId('dfu').onclick = async () => {
  if (busy || esp() || manual() || !match.checked) return
  delivery.hidden = pair.hidden = byId('on-radio').hidden = true
  busy = true
  controls()
  progress.hidden = true
  try {
    await Dfu.forceDfuMode(await navigator.serial.requestPort())
    status.textContent = 'Look for the radio’s USB drive. When it appears, choose '+install.textContent+'.'
  } catch (error) {
    status.textContent = error.name === 'NotFoundError' ? 'No port selected.' : 'Couldn’t start DFU. Close other serial apps or enter DFU manually.'
  } finally {
    busy = false
    controls()
  }
}

async function verifiedBlob(url, expected, expectedMode = DfuMode.APPLICATION) {
  const blob = await (await fetchFile(url)).blob()
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', await blob.arrayBuffer()))
  const digest = Array.from(hash, b => b.toString(16).padStart(2,'0')).join('')
  if (digest !== expected) throw Error('Checksum mismatch')
  if (!esp()) {
    const images = await readDfuPackage(blob)
    if (images.length !== 1 || images[0].mode !== expectedMode) throw Error('Invalid package')
  }
  return blob
}

const steps=byId('steps')
function showSteps(labels) {
  steps.querySelector('ol').replaceChildren(...labels.map(label=>{
    const item=document.createElement('li')
    item.textContent=label
    return item
  }))
  steps.hidden=false
  stage(0)
  steps.scrollIntoView({block:'nearest'})
}
function stage(index) {
  steps.querySelectorAll('li').forEach((item,i)=>{
    item.classList.toggle('complete',i<index)
    if(i===index) item.setAttribute('aria-current','step')
    else item.removeAttribute('aria-current')
  })
}

// Keep the pending operation in memory while the operator grants access.
// Selecting a port resumes only the next step, never the previous write.
async function handoff(port, mode, perform, message, timeout) {
  const next = await transition(usbProfile(),port,mode,perform,()=>{
    status.textContent = mode==='boot' ? 'Waiting for the bootloader…' : 'Waiting for the radio to restart…'
    progress.hidden=true
  },timeout)
  if (next) return next
  const panel=byId('handoff'), choose=byId('authorize'), stop=byId('stop-setup')
  const note=byId('handoff-note')
  const bootHelp = mode==='boot' ? ' If the radio is still running normally, select it to retry entering setup mode. If the list is empty or this repeats, press Reset twice quickly on boards that support it, then reconnect to the radio in setup mode.' : ''
  panel.hidden=false
  status.textContent=''
  note.textContent=message+' We couldn’t reconnect automatically. Click “Reconnect”, select the same radio in the list, then click “Connect”.'+bootHelp
  choose.focus()
  try {
    return await new Promise(resolve=>{
      stop.onclick=()=>resolve(null)
      choose.onclick=async()=>{
        choose.disabled=stop.disabled=true
        try {
          const selectedPort=await navigator.serial.requestPort({filters:filters(usbProfile(),mode==='boot' ? undefined : mode)})
          const current=modeOf(usbProfile(),selectedPort)
          if (current===mode) return resolve(selectedPort)
          if (mode==='boot' && current==='application') {
            note.textContent='Retrying bootloader entry…'
            const boot=await transition(usbProfile(),selectedPort,'boot',
              ()=>Dfu.forceDfuMode(selectedPort),()=>{},6000)
            if (boot) return resolve(boot)
            note.textContent='Bootloader not detected. Click “Reconnect” to select it.'+bootHelp
            return
          }
        } catch { /* Cancellation leaves the current step available. */ }
        finally { choose.disabled=stop.disabled=false }
        note.textContent='No radio selected. Wait a few seconds, then click “Reconnect” again. Select the same radio and click “Connect”. If you’re unsure which one it is, don’t guess.'+bootHelp
      }
    })
  } finally {
    choose.onclick=stop.onclick=null
    panel.hidden=true
  }
}

// A matching board model alone cannot identify the radio chosen by the operator.
async function eraseAndReturn(port,utility) {
  let left=false, returned=false
  function disconnected(event) {
    if(event.target===port) { left=true; returned=false }
  }
  function connected(event) {
    if(event.target===port && left) returned=true
  }
  navigator.serial.addEventListener('disconnect',disconnected)
  navigator.serial.addEventListener('connect',connected)
  try {
    await new Dfu(port).dfuUpdate(utility,n=>{progress.value=n})
    status.textContent='Waiting for the bootloader to return…'
    progress.removeAttribute('value')
    const deadline=performance.now()+30000
    while(performance.now()<deadline) {
      await new Promise(resolve=>setTimeout(resolve,500))
      if(returned && (await navigator.serial.getPorts()).includes(port)) return true
    }
    return false
  } finally {
    navigator.serial.removeEventListener('disconnect',disconnected)
    navigator.serial.removeEventListener('connect',connected)
  }
}

async function finish(port, erased = false) {
  progress.hidden = true
  resume.hidden = done.hidden = true
  try {
    const verify=steps.querySelectorAll('li').length-1
    stage(keep.checked && !updateWithRules() ? verify-1 : verify-2)
    const result = await provisioning.provision(port, {...settings(),bindRadio,saveBackup,verifyLoader,erased}, (text,phase) => {
      if(phase==='apply') stage(verify-1)
      if(phase==='verify') stage(verify)
      status.textContent=text
    })
    byId('result').textContent = result.name || 'Unnamed radio'
    byId('build-result').textContent = result.version
    byId('technical').open = false
    byId('time-result').hidden = !result.timeStatus
    byId('time-result').textContent = result.timeStatus || ''
    const policy = byId('policy-result')
    policy.hidden = false
    if(!room)policy.textContent=(provisioning.matchesPolicy(result)?'Eight rules and wildcard verified. ':'Community rules unverified. ')+provisioning.diagnostics(result)
    if (room) policy.textContent = result.repeat === 'off'
      ? 'Repeater mode is off. Enable it only if needed. It can drain your battery and use too much airtime.'
      : 'Repeater mode is on. Relaying traffic can drain your battery and use extra airtime.'
    byId('gps-result').hidden = !result.gps
    byId('gps-result').textContent = result.gps || ''
    byId('announcement').hidden = !result.announcement
    byId('announcement').textContent = result.announcement || ''
    byId('key').textContent = result.key
    byId('password').value = byId('again').value = ''
    byId('guest').value = 'hello'
    status.textContent = result.canAnnounce === false ? 'Radio configured. Check position advertising.' :
      result.clockNote ? 'Setup complete. '+result.clockNote : 'Setup complete.'
    const checks=['Firmware role and version','Radio preset']
    if (verifyLoader) checks.push('OTAFIX 2.4.25')
    const pending=[]
    if(!room){
      pending.push('Over-the-air delivery unverified. Check independent restrictions in technical details.')
      if(provisioning.matchesPolicy(result))checks.push('Eight rules and wildcard read back')
      else pending.push('Saved filters retained. Recommended forwarding unverified. Use the full Cascade 1.19.0.2 repeater and inspect settings.')
    }
    if (automaticRecovery()) pending.push('Keep power connected for at least 70 seconds after startup and through any restart. Check get bootloader.ver for OTAFIX 2.4.22 or newer before deployment.')
    if (!keep.checked) {
      checks.push('Public name and identity','Regional configuration',room?'Admin and guest credentials':'Admin credential')
      if (!result.timeStatus?.startsWith('Clock verified')) pending.push('Check radio clock')
      if (result.canAnnounce===false) pending.push('Check position advertising')
      if (result.announcement?.startsWith('Could not')) pending.push('Check nearby announcement')
    }
    checks.push(room ? 'Repeater mode '+result.repeat : 'Forwarding enabled')
    report={phase:pending.length?'attention':'verified',checks,pending}
    byId('ready-title').textContent = 'Your '+(room?'room server':'repeater')+
      (pending.length?' is ready with a note':' is ready!')
    const lines=['Firmware verified','RDUMesh radio preset verified']
    if (verifyLoader) lines.push('OTAFIX 2.4.25 verified')
    if(keep.checked) lines.push(updateWithRules() ? 'RDUMesh rules verified. Name and password kept.' : 'Existing settings preserved')
    else {
      lines.push('Regional settings verified',room?'Admin and guest passwords verified':'Admin password verified')
      if(result.timeStatus?.startsWith('Clock verified')) lines.push('Clock synchronized')
    }
    lines.push(room ? 'Repeater mode is '+result.repeat : 'Forwarding enabled')
    byId('verified').replaceChildren(...lines.map(text=>{
      const item=document.createElement('li')
      item.textContent=text
      return item
    }))
    byId('attention').hidden=!pending.length
    byId('attention').textContent=pending.join(' · ')
    steps.hidden=true
    done.hidden = false
    done.focus({preventScroll:true})
    done.scrollIntoView({block:'nearest'})
  } catch (error) {
    status.textContent = 'Firmware transferred. Setup incomplete. ' +
      (error.name === 'Error' ? error.message : 'Wait for the restart and select the radio’s USB port.')
    report={phase:'incomplete',checks:['Firmware transferred'],pending:['Review setup and reconnect manually']}
    steps.hidden=true
    resume.hidden = false
  }
}
resume.onclick = async () => {
  if (busy || !ready()) return
  busy = true
  controls()
  try {
    const port=await navigator.serial.requestPort(autoDfu() ? {filters:filters(usbProfile(),'application')} : {})
    showSteps(['Reconnect',...(keep.checked && !updateWithRules()?[]:['Apply settings']),'Verify settings'])
    await finish(port)
  }
  catch { status.textContent = 'Select the restarted radio to finish setup.' }
  finally { busy = false; controls() }
}
install.onclick = () => transfer(false)
byId('erase').onclick = () => transfer(true)
async function transfer(eraseOnly) {
  if (busy || manual() || !match.checked || !release) return
  const family = families.find(item => [releaseFor(selected, item), releaseFor(selected, item)?.previous].includes(release) &&
    supported(selected, item, release))
  if (!family) return
  delivery.hidden = pair.hidden = byId('on-radio').hidden = true
  if (managed && (!ready() || (eraseOnly && keep.checked))) return
  done.hidden = resume.hidden = true
  if (eraseOnly && esp()) return
  if (!managed && (!mode.value || eraseOnly)) return
  const chain=(managed ? fresh.checked : mode.value==='new') && !eraseOnly && !esp()
  const installLoader = !eraseOnly && installRakLoader()
  resetSession()
  verifyLoader = false
  let restarted=false
  busy = true
  controls()
  let writing = false, startingBootloader = false
  try {
    status.textContent = 'Select your radio’s USB serial port.'
    const usb=usbProfile()
    let port = await navigator.serial.requestPort(usb ? {filters:filters(usb)} : {})
    if (usb && !modeOf(usb,port)) {
      status.textContent='Select a USB port for the selected model. Nothing was written.'
      return
    }
    if(!eraseOnly || usb) showSteps([
      'Verify download', ...(usb?['Enter bootloader']:[]), ...(chain || eraseOnly?['Erase radio']:[]),
      ...(installLoader ? ['Install OTAFIX'] : []),
      ...(eraseOnly?[]:['Install firmware']),
      ...(!eraseOnly && managed ? ['Reconnect after restart', ...(keep.checked && !updateWithRules()?[]:['Apply settings']), 'Verify settings'] : []),
      ...(!managed && usb ? ['Check for restart'] : [])
    ])
    status.textContent = 'Checking firmware…'
    const erase = mode.value === 'new'
    const nordicFile = automaticRecovery() && !eraseOnly ? '-installer.zip' : '.zip'
    const file = selected + (esp() ? (erase ? '-merged.bin' : '.bin') : nordicFile)
    let blob = await verifiedBlob('/firmware/' + (release.folder || release.version) + '/' + file, release.files[file])
    let loaderBlob
    if (installLoader) {
      // The current Unified manifest owns the pinned Auto loader shared by
      // the RAK4631 S140 6.1.1 variants, even for a previous Cascade build.
      const source = releaseFor(selected, family)
      const standard = room ? 'rak_4631' : 'rak_4631_unified'
      if (!usb || source.boards?.[standard]?.freshBootloader !== rakBoot ||
          source.files[rakBoot] !== rakDigest || !source.folder ||
          release.boards?.[selected]?.erase !== 'v6' || boards[selected].erase !== 'v6')
        throw Error('Unexpected RAK4631 package')
      loaderBlob = await verifiedBlob('/firmware/' + source.folder + '/' + rakBoot, rakDigest, DfuMode.BOOTLOADER)
    }
    let utilityBlob
    if (eraseOnly || chain) {
      const version = boards[selected].erase
      const utility = version.endsWith('.zip') ? version : 'FLASH_ERASE_nrf52_softdevice_' + version + '.zip'
      const hashes = await (await fetchFile('/erasers.json')).json()
      utilityBlob = await verifiedBlob('/' + utility, hashes[version])
      if (eraseOnly) blob=utilityBlob
    }
    progress.value = 0
    progress.hidden = false
    let step=1
    if(usb) {
      stage(step++)
      if(modeOf(usb,port)==='application') {
        status.textContent='Starting the bootloader over USB…'
        startingBootloader=true
        port=await handoff(port,'boot',()=>Dfu.forceDfuMode(port),
          'Your radio is switching into setup mode. We haven’t changed anything yet.',6000)
        startingBootloader=false
        if(!port) {
          status.textContent='Stopped before writing. Your settings are still here.'
          return
        }
      }
      progress.hidden=false
    }
    writing = true
    if(chain) {
      stage(step++)
      status.textContent='Sending erase utility…'
      fresh.checked=false
      if(!managed) {
        mode.value='update'
        byId('warning').hidden=true
      }
      const back=usb ? await handoff(port,'boot',
        ()=>new Dfu(port).dfuUpdate(utilityBlob,n=>{progress.value=n}),
        'We sent the erase instructions. Setup will continue without erasing again.')
        : await eraseAndReturn(port,utilityBlob)
      if(!back) {
        report={phase:'erase-sent',checks:['Erase utility sent'],pending:['Reconnect bootloader to flash']}
        status.textContent=usb ? 'Stopped after sending the erase utility. Firmware is pending. Check the model and flash without erasing.'
          : 'Erase utility sent. Enter DFU again, check the model and flash without erasing.'
        progress.hidden=true
        return
      }
      if(usb) port=back
      progress.hidden=false
      progress.value=0
    }
    if (loaderBlob) {
      stage(step++)
      status.textContent = 'Installing OTAFIX 2.4.25. Keep USB connected.'
      port = await handoff(port, 'boot',
        () => new Dfu(port).dfuUpdate(loaderBlob, n => { progress.value = n }),
        'We sent the first update to your RAK4631. Next we’ll install Cascade.')
      if (!port) {
        report = {phase:'incomplete',checks:['OTAFIX sent'],pending:['Install Cascade without erasing']}
        status.textContent = 'OTAFIX sent. Cascade is pending. Reconnect in DFU mode and flash without erasing.'
        return
      }
      verifyLoader = true
      progress.hidden = false
      progress.value = 0
    }
    stage(step)
    status.textContent = eraseOnly ? 'Sending erase utility. Keep your radio connected.' : 'Installing firmware. Keep your radio connected.'
    if (esp()) await flashEsp(port, blob, erase)
    else if(usb && !eraseOnly && managed) {
      port=await handoff(port,'application',async()=>{
        await new Dfu(port).dfuUpdate(blob,n=>{progress.value=n})
        stage(step+1)
      },'We sent the software to your radio. Next we’ll finish setting it up.')
      if(!port) {
        report={phase:'incomplete',checks:['Firmware transferred'],pending:['Reconnect radio']}
        status.textContent='Firmware transferred. Reconnect the radio to finish setup.'
        resume.hidden=false
        return
      }
    } else if(usb && !managed) {
      // A companion does not need console access. Do not request permission
      // solely to report startup or infer it from a successful transfer.
      restarted=!!await transition(usb,port,'application',
        ()=>new Dfu(port).dfuUpdate(blob,n=>{progress.value=n}),()=>{
          stage(step+1)
          progress.hidden=true
          status.textContent='Checking for your radio after restart…'
        },8000)
    } else await new Dfu(port).dfuUpdate(blob, n => { progress.value = n })
    if (managed && !eraseOnly) {
      status.textContent = 'Firmware transferred. Waiting for the radio to restart…'
      await finish(port,chain || (esp() && erase))
      return
    }
    report=eraseOnly ? {phase:'erase-sent',checks:['Erase utility sent'],pending:['Wait for restart and install firmware']}
      : {phase:'transferred',checks:['Firmware transferred'],pending:['Verify startup and settings on the radio']}
    if (!eraseOnly) {
      progress.hidden=true
      steps.hidden=true
      showNextStep(selected,family,restarted)
    }
    status.textContent = eraseOnly && usb ? 'Erase utility sent. Choose Flash and configure when ready. No USB drive is required.'
      : eraseOnly ? 'Erase utility sent. Wait for the restart. If the drive is missing, enter DFU again. Then choose Flash.' : 'Transfer complete. Wait for your radio to restart.'
  } catch (error) {
    progress.hidden = true
    report={phase:'stopped',checks:[],pending:['Review the transfer message before retrying']}
    status.textContent = startingBootloader ? 'Could not start the bootloader over USB. Nothing was written. Close any other serial apps and retry.'
      : error.name === 'PartitionMismatch'
      ? 'Radio storage layout differs. Nothing was written. Back up before choosing a fresh install.'
      : writing
      ? esp() ? 'ESP32 transfer failed. Check the board, close other serial apps and retry in BOOT mode.' : 'Transfer failed. Check the cable, close other serial apps and enter bootloader mode again. '
      : error.name === 'NotFoundError' ? 'No port selected. Your radio is unchanged.'
      : error.name === 'SecurityError' ? 'USB access blocked. Allow serial access or use the UF2 file.'
      : 'Couldn’t verify the firmware. Nothing was written. Reload the page before trying again.'
  } finally {
    steps.hidden=true
    if (!eraseOnly) {
      match.checked = false
      if(chain) updateConfirmation()
    }
    busy = false
    controls()
  }
}
const catalogReady = init()
catalogReady.catch(error => { console.error(error); byId('count').textContent = 'Couldn’t load verified firmware. Please reload.' })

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

let edits = 0
for (const event of ['input','change','click']) document.addEventListener(event,()=>edits++,true)
const enabled = !!document.querySelector('meta[name="rdumesh-webmcp"][content="enabled"]')
mount(enabled, async () => {
  const [catalog, tools, network] = await Promise.all([catalogReady, import('./tools.js?v=evidence1'), import('./network.js')])
  return tools.pickerBundle(catalog, prepare, () => edits, {
    network:network.default, nameError:provisioning?.nameError, status:setupStatus
  })
})
