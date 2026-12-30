import {register} from './webmcp.js?v=discovery1'
import {pickerTools} from './descriptors.js'

export function registerPicker(catalog, prepare) {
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
  register(pickerTools(role,catalog.families), {
    list_supported_devices:({search=''})=>({role,devices:choices.map(capabilities).filter(d=>
        [d.id,d.name,d.maker,d.variant].join(' ').toLowerCase().includes(search.trim().toLowerCase()))}),
    get_device_capabilities:q=>find(q)?{device:capabilities(find(q))}:missing,
    list_firmware_releases:q=>{
        const releases=find(q)?.releases.filter(r=>!q.family || r.family===q.family)
        return releases?.length?{id:q.id,role,releases}:missing
      },
    prepare_flash:async q=>{
        const device=find(q)
        const build=device?.releases.find(r=>r.family===q.family && r.folder===q.folder)
        if(!build) return stale(missing.error)
        try {
          const response=await fetch('/data/v1/manifest.json',{cache:'no-store'})
          const live=await response.json()
          if (!response.ok || !siteRevision || live.siteRevision!==siteRevision || live.revision!==revision)
            return stale('The catalog changed. Reload before selecting.')
        } catch {return stale('Could not verify the current catalog. Reload before selecting.')}
        return prepare(device,build)
      }
  },revision,source)
}
