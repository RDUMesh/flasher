import {register,field} from './webmcp.js'

export function registerPicker(catalog, prepare) {
  const choices = catalog.choices
  const role = choices[0]?.role
  if (!role) return
  const source = 'https://flasher.rdumesh.org/data/v1/manifest.json'
  const meta = key => document.querySelector('meta[name="rdumesh-'+key+'"]')?.content
  const revision = meta('catalog')
  const siteRevision = meta('site')
  const id = field('Exact target ID including any hardware variant')
  const family = field('Firmware family ID',catalog.families.map(f=>f.id))
  const folder = field('Exact build folder from list_firmware_releases')
  const find = query => choices.find(item=>item.id===query.id)
  const missing = {error:'No installable release for that exact target in this role. Check the variant and current catalog.'}
  const capabilities = ({releases,...device})=>({...device,families:releases.filter(r=>!r.previous).map(r=>r.family)})
  function stale(error) {
    prepare(null)
    return {error}
  }
  register([
    {name:'list_supported_devices',description:`List available ${role} radios and their exact variant IDs. Switch roles on the page for other radios.`,
      properties:{search:field('Optional model or maker substring')},
      run:({search=''})=>({role,devices:choices.map(capabilities).filter(d=>
        [d.id,d.name,d.maker,d.variant].join(' ').toLowerCase().includes(search.trim().toLowerCase()))})},
    {name:'get_device_capabilities',description:`Read transport, variant and firmware options for a ${role} target.`,
      properties:{id},required:['id'],run:q=>find(q)?{device:capabilities(find(q))}:missing},
    {name:'list_firmware_releases',description:`Show available current and previous packages for this ${role} target. Availability does not establish hardware qualification.`,
      properties:{id,family},required:['id'],run:q=>{
        const releases=find(q)?.releases.filter(r=>!q.family || r.family===q.family)
        return releases?.length?{id:q.id,role,releases}:missing
      }},
    {name:'prepare_flash',description:`Only on request, select an exact ${role} board and build in the page. Does not confirm, download, connect, erase or flash. The user must check hardware and back up first.`,
      properties:{id,family,folder},required:['id','family','folder'],run:async q=>{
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
      }}
  ],revision,source)
}
