// MeshCore boards/*.json (application IDs and 1200-baud touch) and
// meshtastic/nRF52_Bootloader src/boards/*/board.h (UF2 and serial-only).
// These IDs describe USB mode, never a unique device or proof of model.
const commonBoot=[0x239a0029,0x239a002a]
const commonApp=[0x239a8029,0x239a802a]
export const profiles={
  standard:{boot:commonBoot, application:commonApp},
  heltec:{boot:[...commonBoot,0x239a0071], application:commonApp},
  micro:{boot:[...commonBoot,0x239a00b3], application:commonApp},
  tracker:{boot:[...commonBoot,0x28860057], application:commonApp},
  pocket:{boot:commonBoot, application:[0x239a4405]},
  think:{boot:[...commonBoot,0x239a00da], application:[0x239a4405]},
  xiao:{boot:[0x28860044], application:[0x28868044]},
  wio:{boot:[0x28861667], application:[0x28861668]}
}
export function filters(profile,mode) {
  return (mode ? profile[mode] : Object.values(profile).flat())
    .map(id=>({usbVendorId:id>>>16,usbProductId:id&0xffff}))
}
export function modeOf(profile,port) {
  const info=port.getInfo?.()
  if (!info) return
  const id=info.usbVendorId*65536+info.usbProductId
  return Object.keys(profile).find(mode=>profile[mode].includes(id))
}

const sleep = ms => new Promise(resolve => setTimeout(resolve,ms))

// Observe before the reset. Some browsers replace the SerialPort object,
// others reuse it. A connect event can occur before the transfer resolves.
export async function transition(profile, port, mode, perform, waiting, timeout=30000, serial=navigator.serial) {
  const before = new Set(await serial.getPorts())
  before.add(port)
  let left = false
  const disconnect = event => { if (event.target === port) left = true }
  serial.addEventListener('disconnect',disconnect)
  try {
    await perform()
    waiting()
    const deadline = performance.now()+timeout
    let candidate
    while (performance.now()<deadline) {
      await sleep(350)
      // Once a write has finished, permission loss needs selection, not a retry.
      const ports = await serial.getPorts().catch(()=>null)
      if (!ports) return null
      if (!ports.includes(port)) left = true
      const matching = ports.filter(p => modeOf(profile,p) === mode)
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
