import {pickerTools} from './descriptors.js?v=evidence1'

export function pickerBundle(catalog, prepare, generation, setup) {
  const choices = catalog.choices
  const role = choices[0]?.role
  if (!role) return
  const source = 'https://flasher.rdumesh.org/data/v1/manifest.json'
  const meta = key => document.querySelector('meta[name="rdumesh-'+key+'"]')?.content
  const revision = meta('catalog')
  const siteRevision = meta('site')
  const find = query => choices.find(item=>item.id===query.id)
  const missing = {error:'No installable release for that exact target in this role. Check the variant and current catalog.'}
  const capabilities = ({releases,...device})=>({...device,families:releases.filter(r=>!r.previous).map(r=>r.family)})
  function stale(error) {
    prepare(null)
    return {error}
  }
  const room = role === 'room-server'
  const companion = role === 'companion'
  function defaults(device,build) {
    const {profiles,radio}=setup.network
    const {scope,pathBytes}=profiles[role==='repeater'?'repeater':'companion']
    const base={radio,scope,pathBytes,finish:build.finish,qualification:build.qualification}
    if(companion) return {...base,settings:'Regional targets. Verify on the radio after installation. No editable setup fields.'}
    const image=catalog.releaseFor(device.id,catalog.families.find(f=>f.id===build.family))
    const gps=(build.previous ? image.previous : image).boards[device.id].gpsControl
    return {...base,localMinutes:profiles.repeater.localMinutes,floodHours:profiles.repeater.floodHours,
      position:gps?'Saved coordinates shared in local and flood adverts. May appear on public maps.':'Position control unavailable in this build.',
      name:room?'Required':'Optional, generated from public key if omitted',
      admin:'Enter and confirm manually. Use 8–15 printable ASCII characters without spaces.',
      preserve:'Keep settings skips configuration writes.',
      ...(room ? {guest:'Default hello allows anyone who knows it to join and post. Change manually if needed.',
        forwarding:'Off by default. Existing state preserved. Relaying consumes battery and airtime.'}
        : {forwarding:build.family==='cascade' && build.version==='repeater-'+profiles.repeater.forwarding.build
          ? {...profiles.repeater.forwarding,verified:false,procedure:'Require generalized repeater and 8 readable slots. Fresh erase installs verify factory rules and fill missing slots automatically. Updates keep rules by default. With backup and confirmation write changed slots, verify each, delete surplus individually, enable wildcard last. Independent gates and radio delivery unverified.'}
          : {verified:false,procedure:'Keep filters. Use full Cascade 1.19.0.2 for replacement.'}})}
  }
  function configuration(action) {
    return (q,signal)=>{
      const device=find(q)
      const build=device?.releases.find(r=>r.family===q.family && r.folder===q.folder)
      if(!build) return missing
      const profile=defaults(device,build)
      if(action==='defaults') return {role,defaults:profile}
      const issues=[]
      if(role==='repeater'&&!profile.forwarding.commands)issues.push('Community filter replacement unavailable on this release.')
      const name=q.name?.trim()
      const reason=!companion && setup.nameError(name,room)
      if(reason) issues.push(reason)
      function evidence(key) {
        const value=profile[key]
        if(!Object.hasOwn(q,key)) return {value,status:'assumed'}
        return {value,status:q[key]===String(value) ? 'validated' : 'mismatch'}
      }
      const scope=evidence('scope')
      const pathBytes=evidence('pathBytes')
      if(scope.status==='mismatch') issues.push('Expected scope '+scope.value)
      if(pathBytes.status==='mismatch') issues.push('Expected '+pathBytes.value+'-byte paths')
      if(action==='validate') return {role,valid:!issues.length,issues,scope,pathBytes,hardwareVerified:false}
      if(issues.length) return {error:issues.join('. ')}
      return select(q,signal,name)
    }
  }
  let request = 0
  return {tools:pickerTools(role,catalog.families),handlers:{
    get_configuration_defaults:configuration('defaults'),
    validate_configuration:configuration('validate'),
    prepare_configuration:configuration('prepare'),
    get_provisioning_status:()=>({role,...setup.status()}),
    list_supported_devices:({search=''})=>({role,devices:choices.map(capabilities).filter(d=>
        [d.id,d.name,d.maker,d.variant].join(' ').toLowerCase().includes(search.trim().toLowerCase()))}),
    get_device_capabilities:q=>find(q)?{device:capabilities(find(q))}:missing,
    list_firmware_releases:q=>{
        const releases=find(q)?.releases.filter(r=>!q.family || r.family===q.family)
        return releases?.length?{id:q.id,role,releases}:missing
      },
    prepare_flash:(q,signal)=>select(q,signal)
  },revision,source}

  async function select(q,signal,name){
    const ticket = ++request
    const initial = generation()
    const changed = () => ticket!==request || generation()!==initial ||
      (new URLSearchParams(location.search).get('role') || 'companion') !== role
    const conflict = {error:'The page changed. Check the current selection.'}
    if (changed()) return conflict
    const device=find(q)
    const build=device?.releases.find(r=>r.family===q.family && r.folder===q.folder)
    if(!build) return stale(missing.error)
    try {
      const response=await fetch('/data/v1/manifest.json',{cache:'no-store',signal:AbortSignal.any([signal,AbortSignal.timeout(7000)])})
      const live=await response.json()
      signal.throwIfAborted()
      if (changed()) return conflict
      if (!response.ok || !siteRevision || live.siteRevision!==siteRevision || live.revision!==revision)
        return stale('The catalog changed. Reload before selecting.')
    } catch {
      signal.throwIfAborted()
      return changed() ? conflict : stale('Could not verify the current catalog. Reload before selecting.')
    }
    return prepare(device,build,name)
  }
}
