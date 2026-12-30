import {pickerTools} from './descriptors.js?v=compat1'

export function pickerBundle(catalog, prepare, generation) {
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
  let request = 0
  return {tools:pickerTools(role,catalog.families),handlers:{
    list_supported_devices:({search=''})=>({role,devices:choices.map(capabilities).filter(d=>
        [d.id,d.name,d.maker,d.variant].join(' ').toLowerCase().includes(search.trim().toLowerCase()))}),
    get_device_capabilities:q=>find(q)?{device:capabilities(find(q))}:missing,
    list_firmware_releases:q=>{
        const releases=find(q)?.releases.filter(r=>!q.family || r.family===q.family)
        return releases?.length?{id:q.id,role,releases}:missing
      },
    prepare_flash:async (q,signal)=>{
        const ticket = ++request
        const initial = generation()
        const changed = () => ticket!==request || generation()!==initial ||
          (new URLSearchParams(location.search).get('role')==='repeater')!==(role==='repeater')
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
        return prepare(device,build)
      }
  },revision,source}
}
