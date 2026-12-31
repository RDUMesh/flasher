// MeshCore boards/rak4631.json and wiscore_rak4631_board/board.h.
// A PID indicates mode, not identity. Never take over an already present peer.
const products = {boot:[0x0029,0x002a], application:[0x8029,0x802a]}
export function filters(mode) {
  return (mode ? products[mode] : Object.values(products).flat())
    .map(usbProductId => ({usbVendorId:0x239a,usbProductId}))
}
export function modeOf(port) {
  const info = port.getInfo?.()
  if (info?.usbVendorId !== 0x239a) return
  return Object.keys(products).find(mode => products[mode].includes(info.usbProductId))
}

const sleep = ms => new Promise(resolve => setTimeout(resolve,ms))

// Observe before the reset. Some browsers replace the SerialPort object,
// others reuse it. A connect event can occur before the transfer resolves.
export async function transition(port, mode, perform, waiting, serial=navigator.serial) {
  const before = new Set(await serial.getPorts())
  before.add(port)
  let left = false
  const disconnect = event => { if (event.target === port) left = true }
  serial.addEventListener('disconnect',disconnect)
  try {
    await perform()
    waiting()
    const deadline = performance.now()+30000
    let candidate
    while (performance.now()<deadline) {
      await sleep(350)
      // Once a write has finished, permission loss needs selection, not a retry.
      const ports = await serial.getPorts().catch(()=>null)
      if (!ports) return null
      if (!ports.includes(port)) left = true
      const matching = ports.filter(p => modeOf(p) === mode)
      if (matching.length>1 || (matching[0]!==port && before.has(matching[0]))) return null
      const next = matching[0]
      if (left && next && (next===port || (!ports.includes(port) && !before.has(next)))) {
        if (next===candidate) return next
        candidate=next
      } else candidate=undefined
    }
    return null
  } finally {
    serial.removeEventListener('disconnect',disconnect)
  }
}
