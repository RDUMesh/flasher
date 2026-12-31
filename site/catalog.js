export const roles = ['companion','repeater','room-server']

export function familiesFor(role) {
  if (!roles.includes(role)) throw Error('Unknown radio role')
  return role !== 'companion' ? [
    {id:'cascade',name:'KeyMind Cascade',path:'/'+role+'.json',prefix:role+'-',description:'KeyMind Cascade'}
  ] : [
    {id:'meshcore',name:'MeshCore', path:'/manifest.json', prefix:'companion-', description:'Start here for simple messaging on your phone.'},
    {id:'cascade',name:'KeyMind Cascade', path:'/cascade.json', prefix:'cascade-', description:'Choose this companion for more control over power and alerts. Useful for experienced users and repeater operators.'},
    {id:'mishmesh',name:'MishMesh',path:'/mishmesh.json',prefix:'mishmesh-',description:'Read messages and send quick replies using the controls on your radio.'},
    {id:'wadamesh',name:'Wadamesh',path:'/wadamesh.json',prefix:'wadamesh-',description:'Chat and browse contacts with the keyboard or touchscreen on your radio.'},
    {id:'squatch',name:'Squatch Mesh',path:'/squatch.json',prefix:'squatch-',description:'Type messages and reply on the radio without a phone.'},
    {id:'solo',name:'MeshCore Solo',path:'/solo.json',prefix:'solo-',description:'Read messages on the screen and reply using your KeyShield keypad.'}
  ]
}

// One selector for the picker, static API and browser tools. No hardware APIs.
export async function loadCatalog(role, fetchFile) {
  const managed = role !== 'companion'
  let boards
  const esp = id => boards[id].chip.startsWith('ESP32')
  const manual = id => boards[id].chip === 'uf2'
  const families = familiesFor(role)
  function finishProfile(id, family) {
    const profile = boards[id].finish?.[family.id]
    if (manual(id)) return profile === 'manual' ? profile : null
    if (profile === 'phone') return profile
    if (['radio', 'radio-phone'].includes(profile) && boards[id].radioHelp?.[family.id]) return profile
    return null
  }

  function releaseFor(id, family) {
    return family.byBoard ? family.byBoard.get(id) : family.release
  }

  function supported(id, family, image = releaseFor(id, family)) {
    const extensions = esp(id) ? ['.bin', '-merged.bin'] : manual(id) ? ['.uf2'] : ['.zip', '.uf2']
    return (managed || (boards[id][family.id] && finishProfile(id, family))) &&
      extensions.every(ext => /^[a-f0-9]{64}$/.test(image?.files?.[id + ext]))
  }
  const models = managed ? {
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
  if (role === 'room-server') {
    models.rak_4631 = {rak_4631:'Standard',rak_4631_ethernet:'RAK13800 Ethernet'}
    delete models.rak_3401
    delete models.heltec_v4.heltec_v4_expansionkit
    delete models.xiao_s3_wio
    delete models.sensecapindicator_lora
  }
  const grouped = new Set(Object.values(models).flatMap(options => Object.keys(options)))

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

  if (!managed) {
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
    if (!managed && !Object.values(boards).some(board => board[family.id])) return
    if (!managed && !['meshcore','cascade'].includes(family.id)) {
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
  if (managed) boards = families[0].release.boards
  // The role catalogs use the same physical model IDs.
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
    return !managed || targets.every(target => boards[target] && families.some(family => supported(target, family)))
  }).map(([id, {name, maker}]) => ({
    id, name: id === 'rak_3401' ? 'RAK3401' : name, maker: maker === 'RAK WisBlock' ? 'RAK' : maker
  }))
  if (!devices.length) throw Error('No installable packages')
  devices.sort((a,b) => order.compare(a.maker,b.maker) || order.compare(a.name,b.name))

  function hasPrevious(id, family, current) {
    const older = current?.previous
    return older && older.version !== current.version &&
      supported(id, family, older) &&
      (!managed || older.boards?.[id]?.target === boards[id].target)

  }

  const choices = devices.flatMap(device => {
    const variants = models[device.id] || {[device.id]:''}
    return Object.entries(variants).flatMap(([id,variant]) => {
      if (!boards[id]) return []
      const releases = families.filter(f => supported(id,f)).flatMap(family => {
        const current = releaseFor(id,family)
        const versions = hasPrevious(id,family,current) ? [current,current.previous] : [current]
        return versions.map((r,index) => ({
          family:family.id, familyName:family.name, version:r.version, folder:r.folder || r.version,
          previous:index === 1, finish:managed ? role : finishProfile(id,family),
          qualification:r.qualified === false ? 'unqualified' : 'no hardware claim'
        }))
      })
      return releases.length ? [{...device,model:device.id,id,variant,
        role,chip:boards[id].chip,
        transport:manual(id)?'manual UF2':esp(id)?'ESP32 USB':'Nordic DFU', releases}] : []
    })
  })
  return {boards, families, devices, models, choices, supported, finishProfile, releaseFor, hasPrevious}
}
