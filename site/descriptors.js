import {describe,field} from './webmcp.js?v=compat1'

export function pickerTools(role,families) {
  const id = field('Exact target ID including any hardware variant')
  const family = field('Firmware family ID',families.map(f=>f.id))
  const folder = field('Exact build folder from list_firmware_releases')
  const target = {id,family,folder}
  const required = Object.keys(target)
  const example = {id:'<exact target>',family:families[0].id,folder:'<current folder>'}
  const proposal = {...target,scope:field('Expected fixed regional scope'),pathBytes:field('Expected path width in bytes',['1','2','3'])}
  if (role !== 'companion') proposal.name = field('Public node name only, up to 24 characters. Never supply a password.')
  const sample = role==='companion' ? example : {...example,name:'Oak Hill'}
  const evidence = type => ({
    type:'object',required:['value','status'],additionalProperties:false,
    properties:{
      value:{type,description:'Expected catalog value, including on mismatch.'},
      status:{type:'string',enum:['assumed','validated','mismatch']}
    }
  })
  return describe([
    {name:'get_configuration_defaults',description:'Show regional settings, repeater rule commands where supported, setup requirements and cautions for this '+role+' build.',
      properties:target,required,effect:'read',returns:{role:'string',defaults:'object'},example},
    {name:'validate_configuration',description:'Check public inputs against catalog defaults only. Omitted values are assumed, explicit matches are validated and conflicts report mismatch. Repeater replacement requires full Cascade 1.19.0.2 and live slot checks. No radio is queried.',
      properties:proposal,required,effect:'read',returns:{role:'string',valid:'boolean',issues:'array',scope:evidence('string'),pathBytes:evidence('integer'),hardwareVerified:{const:false}},example:sample},
    {name:'prepare_configuration',description:'Only on request, select this build and prefill supported public fields for review. Never submit passwords. Does not confirm or write to a radio.',
      properties:proposal,required,effect:'selection',returns:{role:'string',id:'string',build:'object',warnings:'array',confirmed:{const:false}},external:true,example:sample},
    {name:'get_provisioning_status',description:'Report this tab’s setup progress, verified checks and remaining steps without querying a radio or returning credentials.',
      properties:{},effect:'read',returns:{role:'string',phase:'string',checks:'array',pending:'array'},example:{}},
    {name:'list_supported_devices',description:`List available ${role} radios and their exact variant IDs. Switch roles on the page for other radios.`,
      properties:{search:field('Optional model or maker substring')},effect:'read',returns:{role:'string',devices:'array'},external:true,example:{search:'Heltec'}},
    {name:'get_device_capabilities',description:`Read transport, variant and firmware options for a ${role} target.`,
      properties:{id},required:['id'],effect:'read',returns:{device:'object'},external:true,example:{id:'<exact target>'}},
    {name:'list_firmware_releases',description:`Show available current and previous packages for this ${role} target. Availability does not establish hardware qualification.`,
      properties:{id,family},required:['id'],effect:'read',returns:{role:'string',id:'string',releases:'array'},external:true,example:{id:'<exact target>'}},
    {name:'prepare_flash',description:`Only on request, select an exact ${role} board and build in the page. Does not confirm, download, connect, erase or flash. The user must check hardware and back up first.`,
      properties:{id,family,folder},required:['id','family','folder'],effect:'selection',returns:{role:'string',id:'string',build:'object',warnings:'array',confirmed:{const:false}},external:true,example:{id:'<exact target>',family:families[0].id,folder:'<current folder>'}}
  ])
}
