import {Dfu, DfuMode, readDfuPackage} from './lib/dfu.js'

const byId = id => document.getElementById(id)
const choices = byId('choices'), status = byId('status'), match = byId('match')
const install = byId('install'), download = byId('download')
const progress = document.querySelector('progress')
let release, selected, busy = false

async function fetchFile(path) {
  const response = await fetch(path, {cache:'no-store'})
  if (!response.ok) throw Error('Release unavailable')
  return response
}

function controls() {
  install.disabled = busy || !match.checked || !navigator.serial
  match.disabled = busy
  document.querySelector('fieldset').disabled = busy
  download.hidden = busy
}

function select(id, name) {
  selected = id
  match.checked = false
  byId('setup').hidden = !release
  byId('confirm').querySelector('span').textContent = 'I checked the model. My radio is a ' + name + '.'
  download.href = release ? '/firmware/' + release.version + '/' + id + '.uf2' : '#'
  download.download = id + '-' + release?.version + '-rdumesh.uf2'
  status.textContent = navigator.serial ? 'Use Chrome or Edge on a computer.' : 'USB flashing needs desktop Chrome or Edge. You can also install by copying the UF2 file from a computer.'
  progress.hidden = true
  controls()
}

async function init() {
  const boards = await (await fetchFile('/boards.json')).json()
  try {
    release = await (await fetchFile('/manifest.json')).json()
    byId('version').textContent = 'RDUMesh · MeshCore ' + release.version.replace('companion-', '')
  } catch {
    byId('version').textContent = 'Firmware unavailable. Please check back after the next successful build.'
  }
  for (const [id, [name, maker]] of Object.entries(boards)) {
    const label = document.createElement('label')
    label.className = 'board'
    label.innerHTML = '<input type="radio" name="board"><img alt=""><span></span><b></b>'
    label.querySelector('input').value = id
    label.querySelector('img').src = '/img/' + id + '.svg'
    label.querySelector('span').textContent = maker
    label.querySelector('b').textContent = name
    label.addEventListener('change', () => select(id, name))
    choices.append(label)
  }
}
match.onchange = controls
window.addEventListener('beforeunload', e => {
  if (busy) { e.preventDefault(); e.returnValue = true }
})
install.onclick = async () => {
  if (busy || !match.checked || !release) return
  busy = true
  controls()
  let writing = false
  try {
    status.textContent = 'Select your radio’s USB bootloader port.'
    const port = await navigator.serial.requestPort()
    status.textContent = 'Checking firmware…'
    const file = selected + '.zip'
    const blob = await (await fetchFile('/firmware/' + release.version + '/' + file)).blob()
    const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', await blob.arrayBuffer()))
    const digest = Array.from(hash, b => b.toString(16).padStart(2,'0')).join('')
    if (digest !== release.files[file]) throw Error('Checksum mismatch')
    const images = await readDfuPackage(blob)
    if (images.length !== 1 || images[0].mode !== DfuMode.APPLICATION) throw Error('Invalid package')
    progress.value = 0
    progress.hidden = false
    writing = true
    status.textContent = 'Installing firmware. Keep your radio connected.'
    await new Dfu(port).dfuUpdate(blob, n => { progress.value = n })
    status.textContent = 'Transfer complete. Wait for your radio to restart, then pair your phone.'
  } catch (error) {
    progress.hidden = true
    status.textContent = writing
      ? 'Transfer failed. Check the cable, close other serial apps and enter bootloader mode again. You can also use the UF2 file.'
      : error.name === 'NotFoundError' ? 'No port selected. Your radio is unchanged.'
      : error.name === 'SecurityError' ? 'USB access blocked. Allow serial access or use the UF2 file.'
      : 'Couldn’t verify the firmware. Nothing was written. Reload the page before trying again.'
  } finally {
    match.checked = false
    busy = false
    controls()
  }
}
init().catch(() => { byId('version').textContent = 'Couldn’t load the device list. Please reload.' })
