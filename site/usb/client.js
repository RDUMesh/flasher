const get = id => document.getElementById(id)
const connect = get('connect'), form = get('rename'), info = get('info')
const message = text => { get('message').textContent = text }
const encode = text => new TextEncoder().encode(text)
const decode = bytes => new TextDecoder().decode(bytes).split('\0')[0]
let session

// MeshCore companion frames, independent of the flashing transport.
class Companion {
  constructor(port) {
    this.port = port
    this.reader = port.readable.getReader()
    this.writer = port.writable.getWriter()
    this.buffer = []
  }
  async read() {
    try {
      while (true) {
        const {value, done} = await this.reader.read()
        if (done) break
        for (const byte of value) {
          const buf = this.buffer
          if (!buf.length && byte !== 62) continue
          buf.push(byte)
          if (buf.length < 3) continue
          const size = buf[1] + 256 * buf[2]
          if (!size || size > 255) this.buffer = []
          else if (buf.length === size + 3) {
            this.buffer = []
            if (buf[3] === this.expected) this.resolve?.(new Uint8Array(buf.slice(3)))
            else if (buf[3] === 1) this.reject?.(new Error('Radio declined the request.'))
          }
        }
      }
    } catch { /* Port removed */ }
    if (session === this) await disconnect('Radio disconnected.')
  }
  async request(payload, expected) {
    this.expected = expected
    const reply = new Promise((resolve, reject) => Object.assign(this, {resolve, reject}))
    const timer = setTimeout(() => this.reject(new Error('No response. Check USB support and the selected port, then reconnect.')), 5000)
    try {
      const write = this.writer.write(new Uint8Array([60, payload.length, 0, ...payload]))
      return await Promise.race([reply, write.then(() => reply)])
    } finally {
      clearTimeout(timer)
      this.resolve = this.reject = null
    }
  }
  async refresh() {
    const data = await this.request([1,0,0,0,0,0,0,0,...encode('RDUMesh')], 5)
    if (data.length < 58) throw new Error('Incomplete radio settings.')
    const view = new DataView(data.buffer)
    get('radio').textContent = [view.getUint32(48,true)/1000 + ' MHz',
      view.getUint32(52,true)/1000 + ' kHz', 'SF' + data[56], 'CR 4/' + data[57]].join(' · ')
    return form.elements.nickname.value = decode(data.slice(58))
  }
}

async function disconnect(reason) {
  const current = session
  session = null
  connect.disabled = info.hidden = true
  current.reject?.(new Error(reason))
  await Promise.allSettled([current.reader.cancel(), current.writer.abort()])
  current.reader.releaseLock()
  current.writer.releaseLock()
  await current.port.close().catch(() => {})
  message(reason)
  connect.textContent = 'Connect via USB'
  connect.disabled = false
}

connect.onclick = async () => {
  if (session) return disconnect('Disconnected.')
  connect.disabled = true
  let port, current
  try {
    port = await navigator.serial.requestPort()
    message('Waiting for the radio…')
    await port.open({baudRate:115200})
    current = session = new Companion(port)
    current.read()
    await new Promise(resolve => setTimeout(resolve, 1800))
    if (session !== current) return
    const device = await current.request([22,10], 13)
    if (device.length < 80) throw new Error('Unsupported companion firmware.')
    get('device').textContent = decode(device.slice(20,60)) + ' · ' + decode(device.slice(60,80))
    await current.refresh()
    info.hidden = false
    connect.textContent = 'Disconnect'
    message('Connected.')
    connect.disabled = false
  } catch (error) {
    if (current) {
      if (session === current) await disconnect(error.message)
    } else {
      await port?.close().catch(() => {})
      message(error.name === 'NotFoundError' ? 'Connection canceled.' : 'Could not open the port. Close other serial apps and try again.')
      connect.disabled = false
    }
  }
}

form.onsubmit = async event => {
  event.preventDefault()
  const current = session
  const name = form.elements.nickname.value.trim()
  if (!current || connect.disabled) return
  if (!name || encode(name).length > 31 || /[\x00-\x1f\x7f]/.test(name)) return message('Use a name of 1–31 bytes without control characters.')
  connect.disabled = form.querySelector('button').disabled = form.elements.nickname.disabled = true
  try {
    await current.request([8,...encode(name)], 0)
    message(await current.refresh() === name ? 'Name saved.' : 'The radio reported a different name.')
  } catch (error) {
    if (session === current) await disconnect('Could not verify the name. ' + error.message)
  } finally {
    form.querySelector('button').disabled = form.elements.nickname.disabled = false
    if (session === current) connect.disabled = false
  }
}
if (!navigator.serial) {
  connect.disabled = true
  message('Open this page in desktop Chrome or Edge to use Web Serial.')
}
