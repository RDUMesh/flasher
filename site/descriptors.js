import {describe,field} from './webmcp.js?v=discovery1'

export function pickerTools(role,families) {
  const id = field('Exact target ID including any hardware variant')
  const family = field('Firmware family ID',families.map(f=>f.id))
  const folder = field('Exact build folder from list_firmware_releases')
  return describe([
    {name:'list_supported_devices',description:`List available ${role} radios and their exact variant IDs. Switch roles on the page for other radios.`,
      properties:{search:field('Optional model or maker substring')},effect:'read',example:{search:'Heltec'}},
    {name:'get_device_capabilities',description:`Read transport, variant and firmware options for a ${role} target.`,
      properties:{id},required:['id'],effect:'read',example:{id:'<exact target>'}},
    {name:'list_firmware_releases',description:`Show available current and previous packages for this ${role} target. Availability does not establish hardware qualification.`,
      properties:{id,family},required:['id'],effect:'read',example:{id:'<exact target>'}},
    {name:'prepare_flash',description:`Only on request, select an exact ${role} board and build in the page. Does not confirm, download, connect, erase or flash. The user must check hardware and back up first.`,
      properties:{id,family,folder},required:['id','family','folder'],effect:'selection',example:{id:'<exact target>',family:families[0].id,folder:'<current folder>'}}
  ])
}
