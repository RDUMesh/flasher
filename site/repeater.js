// Only fixed queries and validated, reviewed settings reach the serial console.
import network from './network.js'
const {radio,profiles} = network
const defaults = profiles.repeater
const fields = [radio.frequencyHz/1e6, radio.bandwidthHz/1000, radio.spreadingFactor, radio.codingRateDenominator]
export const description = `${fields[0]} MHz · ${fields[1]} kHz · SF${fields[2]} · CR 4/${fields[3]}. Wildcard default with RDU regions and eight factory rules on generalized Cascade 1.19.0.2. ${defaults.pathBytes}-byte paths. Local interval ${defaults.localMinutes} minutes, flood interval ${defaults.floodHours} hours. GPS for clock only where supported.`
export const roomDescription = fields[0]+' MHz · '+fields[1]+' kHz · SF'+fields[2]+' · CR 4/'+fields[3]+'. '+profiles.companion.scope+' · '+profiles.companion.pathBytes+'-byte paths. Local adverts every '+defaults.localMinutes+' minutes, flood adverts every '+defaults.floodHours+' hours.'
export const regionNames=network.regions.map(region=>region.id).reverse()
// Adapted from rdumesh.org/src/cascade.ts. Never report credential commands.
export async function provision(port, settings, report) {
 const deadline=performance.now()+30000
 for(;;){
   try {
     return await session(port,settings,report)
   } catch(error) {
     if(!error.starting || performance.now()>=deadline) throw error
     report('Waiting for the radio to restart…')
     await new Promise(resolve=>setTimeout(resolve,650))
     // Never substitute another authorized radio, even one with the same VID/PID.
     if(navigator.serial.getPorts) {
       while(!(await navigator.serial.getPorts()).includes(port)){
         if(performance.now()>=deadline) throw error
         await new Promise(resolve=>setTimeout(resolve,500))
       }
     }
   }
 }
}

async function session(port,settings,report){
 try {
   await port.open({baudRate:115200})
 } catch(error) {
   if(['NetworkError','NotFoundError'].includes(error.name)) error.starting=true
   throw error
 }
 const reader=port.readable.getReader()
 const writer=port.writable.getWriter()
 const decoder=new TextDecoder()
 let pending='',initial=true
 async function exchange(command){
  await writer.write(new TextEncoder().encode(command+'\r'))
  for(;;){
   const {value,done}=await reader.read()
   if(done) throw Error('USB disconnected.')
   pending+=decoder.decode(value,{stream:true})
   if(pending.length>16384) throw Error('Unexpected console output.')
   const lines=pending.split(/\r\n|[\r\n]/)
   pending=lines.pop()
   for(const line of lines){
    const reply=/^\s*->\s*(.*)$/.exec(line)
    if(reply)return reply[1].trim()
   }
  }
 }
 async function query(command,pattern){
  const label=command.startsWith('password ') ? 'admin password' : command.startsWith('set guest.password ') ? 'guest password' : command
  if(command==='ver') report('Checking firmware…')
  let timer,replyReceived=false
  try{
   const reply=await Promise.race([exchange(command),new Promise((_,reject)=>{
    timer=window.setTimeout(()=>reject(Error('No reply to '+label+'. Check the USB console and retry.')),4000)
   })])
   replyReceived=true
   const match=pattern.exec(reply)
   if(!match)throw Error('Unexpected reply to '+label+'. Check the selected role and firmware.')
   return (match[1]??match[0]).trim()
  }catch(error){
    // Only retry the first read, never replay configuration or announcements.
    if(initial && command==='ver' && !replyReceived) error.starting=true
    throw error
  }finally{initial=false; clearTimeout(timer)}
 }
 try{
  report('Opening the USB console…')
  await new Promise(resolve=>setTimeout(resolve,1500))
  return await configure(query, settings, report)
 }finally{
  await reader.cancel().catch(()=>{})
  reader.releaseLock()
  writer.releaseLock()
  await port.close()
 }
}

import {inspect,differences,writeSlot} from './forwarding.js'
export {diagnostics} from './forwarding.js'
const forwarding=network.profiles.repeater.forwarding
export const {build,commands,readback}=forwarding
export const policy=commands

async function snapshot(query,room){
  const version=await query('ver',/^(.+\d+\.\d+.*)$/)
  await query('get role',room ? /^>\s*(room-server)$/i : /^>\s*(repeater)$/i)
  if(!room&&!/^v[0-9.]+-halo-keymind-cascade-dev-[a-f0-9]+(?: |$)/i.test(version))throw Error('Expected a Cascade repeater.')
  const key=await query('get public.key',/^>\s*([0-9a-f]{64})$/i)
  const name=await query('get name',/^>\s*(.*)$/)
  const reportedRegion=await query('region default',/^default scope is (\S+)$/)
  // Cascade uses ID 0 for both the wildcard and an unset default.
  // Wildcard forwarding is independent and must still be checked below.
  const region=reportedRegion==='<null>'?'*':reportedRegion
  const hash=await query('get path.hash.mode',/^>\s*([012])$/)
  const local=await query('get advert.interval',/^>\s*(\d+)$/)
  const flood=await query('get flood.advert.interval',/^>\s*(\d+)$/)
  const wildcard=await query('region get *',/^\*\s*(.*)$/)
  const tree={}
  for(const key of regionNames){
   const line=await query('region get '+key,/^(.+)$/)
   if(/^Err - unknown region$/i.test(line))tree[key]='Missing'
   else if(line.split(' ')[0].toLowerCase()===key)tree[key]=line
   else throw Error('Could not confirm exact region '+key+'. Check the region tree manually.')
  }
  if(room){
   const repeat=await query('get repeat',/^>\s*(on|off)$/)
   return {key,version,name,region,hash,local,flood,tree,repeat}
  }
  return {key,...await inspect(query,version,forwarding),version,name,reportedRegion,region,hash,local,flood,wildcard,tree}
}


export function additions(before){
 return regionNames.flatMap((name,i)=>before.tree[name]==='Missing'
  ? [{name,parent:regionNames[i-1]??'*'}]:[])
}
export function plan(before, target){
 const {name,region,hash,local,flood,replace}=target
 if(!['*',...regionNames].includes(region)||!/^\d+$/.test(local)||Number(local)%2||
    Number(local)<60||Number(local)>240||!/^\d+$/.test(flood)||Number(flood)<3||
    Number(flood)>168||! /^[012]$/.test(hash))throw Error('Invalid settings.')
 const lines=[]
 if(name!==before.name){
  if(!/^[a-zA-Z0-9][a-zA-Z0-9 ._-]{0,23}$/.test(name))throw Error('Invalid name.')
  lines.push('set name '+name)
 }
 if(replace)lines.push(...differences(before,forwarding))
 const missing=additions(before)
 for(const {name,parent} of missing)lines.push('region put '+name+' '+parent)
 if(region!==before.region)lines.push('region default '+region)
 const open=replace && before.wildcard!=='F' && !(region==='*' && region!==before.region)
 if(open)lines.push(policy[8])
 if(open||missing.length||region!==before.region)lines.push('region save')
 if(hash!==before.hash)lines.push('set path.hash.mode '+hash)
 if(local!==before.local)lines.push('set advert.interval '+local)
 if(flood!==before.flood)lines.push('set flood.advert.interval '+flood)

 return lines
}

export function matchesPolicy(snapshot){
 return snapshot.complete && snapshot.generalized && snapshot.wildcard==='F' &&
   JSON.stringify(snapshot.rules)===JSON.stringify(readback)
}

export function nameError(name,room) {
 if(room && !name?.trim()) return 'Enter a room server name.'
 if(name && !/^[a-zA-Z0-9][a-zA-Z0-9 ._-]{0,23}$/.test(name))
   return 'Start the name with a letter or number. Use only letters, numbers, spaces, periods, underscores and hyphens.'
}

export function settingsError({name,password,room,guest}) {
 const issue=nameError(name,room)
 if(issue) return ['node',issue]
 if(room && !/^[!-~]{1,15}$/.test(guest || '')) return ['guest','Use 1–15 printable ASCII characters without spaces.']
 if(room && guest===password) return ['guest','Choose a guest password different from the admin password.']
 if(!password) return ['password','Enter an admin password.']
 if(password.length>15) return ['password','Admin password is too long. Use at most 15 characters.']
 if(!/^[!-~]+$/.test(password)) return ['password','Use printable ASCII characters without spaces.']
 if(password.toLowerCase()==='password') return ['password','Choose a different password from the factory default.']
 if(password.length<8) {
   const remaining=8-password.length
   return ['password','Password too short. Add '+remaining+' more character'+(remaining===1?'':'s')+'.']
 }
 return null
}

const preset = fields.join(',')

// Cascade stores frequency as a float. Its CLI can print 910.5250244 MHz.
export function matchesPreset(value) {
 const received = value.split(',')
 if (received.length !== 4 || !received.every(field => /^\d+(?:\.\d+)?$/.test(field.trim()))) return false
 const [frequency, bandwidth, sf, cr] = received.map(Number)
 return Math.fround(frequency) === Math.fround(fields[0]) && bandwidth === fields[1] && sf === fields[2] && cr === fields[3]
}

async function verifyRadio(query, preserve) {
 const read = () => query('get radio', /^>\s*([0-9., ]+)$/)
 let actual = await read()
 if (!preserve && !matchesPreset(actual)) {
   await query('set radio '+preset,/^OK/i)
   actual = await read()
 }
 if (!matchesPreset(actual)) throw Error('Radio preset mismatch. Expected '+preset+' but received '+actual+'.')
}

async function configure(query,{name,password,version,replaceFilters,erased,gpsControl,preserve,reconnect,room,guest,verifyLoader},report) {
 const before=await snapshot(query,room)
 if(before.version.split(' ')[0]!==version) throw Error('Unexpected firmware version.')
 if (verifyLoader) {
   const loader = await query('get bootloader.ver',/^>\s*(.+)$/)
   if (loader !== 'OTAFIX2.4.25') throw Error('Expected OTAFIX 2.4.25. Check the bootloader before configuring.')
 }
 const rulesOnly=preserve && !room && replaceFilters && !erased
 if(preserve) {
   report('Verifying saved settings…','verify')
   await verifyRadio(query,true)
   if(!room && await query('get repeat',/^>\s*(.+)$/)!=='on')
     throw Error('Forwarding is off. No settings changed.')
   if(!rulesOnly || matchesPolicy(before)) return before
 }
 if(reconnect && !confirm('Apply setup to '+before.name+' (key '+before.key.slice(0,12)+'…)?'))
   throw Error('Setup canceled.')
 // Read the post-boot identity: an erase can generate a new key.
 if(!preserve && !room && !name) name='RDU-'+before.key.slice(0,8).toUpperCase()
 if(!preserve && settingsError({name,password,room,guest})) throw Error('Check name and password.')
 const profile=room ? profiles.companion : defaults
 // Erase consent applies only to this transfer. Never infer it from a
 // reconnect or overwrite unexpected saved rows on a post-erase radio.
 const seed=erased && !room && before.generalized && before.complete &&
   before.rules.every(rule=>readback.includes(rule))
 const target=rulesOnly ? {...before,replace:true} : {name,region:profile.scope,hash:String(profile.pathBytes-1),local:String(defaults.localMinutes),flood:String(defaults.floodHours),replace:!room && (erased ? seed : replaceFilters) && !matchesPolicy(before)}
 if(!room && !target.replace && before.region!=='*' && before.wildcard!=='F')
   throw Error('Changing the default would reopen wildcard forwarding. Use Keep settings or review filters in the portal.')
 const commands=rulesOnly
   ? [...differences(before,forwarding), ...(before.wildcard==='F' ? [] : policy.slice(8))]
   : plan(before,target)
  if(target.replace && !seed){
   const backup=document.createElement('a')
   backup.href=URL.createObjectURL(new Blob([JSON.stringify(before,null,2)],{type:'application/json'}))
   backup.download='repeater-settings.json'
   backup.click()
   setTimeout(()=>URL.revokeObjectURL(backup.href),60000)
   if(!confirm(['Confirm you saved a backup. Changed slots are overwritten and extras deleted. Interrupted writes persist. Cancel stops setup after flashing.',
     'Current wildcard: '+(before.wildcard||'denied'),...before.rules,'Proposed changes:',...commands].join('\n')))
    throw Error('Setup canceled before configuration writes.')
   if(JSON.stringify(await snapshot(query,false))!==JSON.stringify(before))throw Error('Settings changed. Review again.')
  }

   try {
   report('Applying RDUMesh settings…','apply')
   if(!rulesOnly){
    const echoed=await query('password '+password,/^password now: (.+)$/)
    if(echoed!==password || await query('get password',/^>\s*(.+)$/)!==password)
      throw Error('Admin password verification failed.')
    if(room){
      await query('set guest.password '+guest,/^OK$/)
      if(await query('get guest.password',/^>\s*(.+)$/)!==guest)
        throw Error('Guest password verification failed.')
    }
   }
   for(const line of commands){

    if(line.startsWith('region put ')){
     await query(line,/^OK - \(flood allowed\)$/)
    }else if(line.startsWith('region default ')){
     const scope=await query(line,/^default scope is now (\S+)$/)
     if(scope!==target.region)throw Error('Unexpected region.')
    }else if(line==='region save'){
     await query(line,/^OK$/)
     if(!rulesOnly) for(const {name,parent} of additions(before)){
      const expected=name+(parent==='*'?'':' ('+parent+')')+' F'
      if(await query('region get '+name,/^(.+)$/)!==expected)throw Error('Check new region '+name+'.')
     }
    }else if(line.startsWith('set flood.rule')||line.startsWith('del flood.rule.')){
     await writeSlot(query,line,forwarding)
    }else await query(line,/^OK$/)
   }

   report('Verifying configuration…','verify')
   const after=await snapshot(query,room)
   for(const key of ['name','region','hash','local','flood'])
    if(after[key]!==target[key])throw Error('Readback mismatch for '+key+': expected '+target[key]+', received '+after[key]+'.')
   if(after.key!==before.key||after.version!==before.version)throw Error('Identity or firmware changed.')
   if(room){
    if(after.repeat!==before.repeat)throw Error('Repeater setting changed unexpectedly.')
   }else if(target.replace){
    if(!matchesPolicy(after))throw Error('Wildcard or eight-rule readback mismatch. Inspect the radio before retrying.')
   }
   else if(after.filters!==before.filters||JSON.stringify(after.rules)!==JSON.stringify(before.rules)||
    after.wildcard!==before.wildcard)throw Error('Check the forwarding policy manually.')
   if(rulesOnly) return after
   await verifyRadio(query,false)
   if(!room){
     if(await query('get repeat',/^>\s*(.+)$/)!=='on') await query('set repeat on',/^OK/i)
     await query('get repeat',/^>\s*on$/)
     if(after.gates.repeat)after.gates.repeat='> on'
   }
   after.timeStatus=await syncClock(query)
   if(gpsControl){
     const location=await configureLocation(query)
     Object.assign(after,location)
     if(!location.canAnnounce){
       after.announcement='Zero-hop announcement withheld because the position setting could not be confirmed.'
       return after
     }
   }
   // Cascade queues the packet after replying. Never retry or fall back to a flood.
   try {
     await query('advert.zerohop',/^OK - zerohop advert sent$/i)
     after.announcement='Zero-hop announcement queued for nearby companions.'
   } catch {
     after.announcement='Could not confirm the zero-hop announcement.'
   }
   return after
   }catch(error){
     throw Error('Partial changes possible. Read settings before retrying. '+error.message)
   }
}

const missingGps = /can['’]t find gps|gps unavailable|gps provider not found|no gps|gps not (?:found|installed|available)|unknown command|unsupported command/i
const noClock = 'No GPS clock detected.'

// Some modular boards include GPS commands even without a receiver. Verify
// the policy by reading it back, independent of the setter acknowledgement.
export async function configureLocation(query) {
 const read = command => query(command,/^(.+)$/)
 const saved = value => /^(?:>\s*)?prefs$/i.test(value)
 const unverified = {canAnnounce:false, gps:'Check position advertising on the radio.'}
 try {
   const state=await read('get gps')
   let policy=await read('gps advert')
   if(!saved(policy) && !missingGps.test(policy)){
     await read('gps advert prefs')
     policy=await read('gps advert')
   }
   if(saved(policy)){
     return {canAnnounce:true,gps:'Adverts use saved coordinates when set.',...await configureClock(query,state)}
   }
   // Without policy support, only announce if both coordinates are unset.
   if(!missingGps.test(policy)) return unverified
   const zero = value => /^(?:>\s*)?[+-]?0+(?:\.0+)?$/.test(value)
   if(!zero(await read('get lat')) || !zero(await read('get lon'))) return unverified
   return {canAnnounce:true,gps:'No saved position configured.',clockNote:noClock}
 } catch {
   return unverified
 }
}

export async function configureClock(query,state) {
 const clock = /^(?:>\s*)?clock(?:[, ]|$)/i
 const note = clockNote => ({clockNote})
 try {
   state ??= await query('get gps',/^(.+)$/)
   if(missingGps.test(state)) return note(noClock)
   if(!clock.test(state)){
     const reply=await query('set gps clock',/^(.+)$/)
     if(missingGps.test(reply)) return note(noClock)
     if(/paused/i.test(reply)) return note('GPS is paused by the serial bridge.')
     if(/could not be saved/i.test(reply)) return note('GPS clock mode could not be saved.')
     state=await query('get gps',/^(.+)$/)
   }
   if(clock.test(state)) return {gps:'Adverts use saved coordinates when set. GPS clock mode verified.'}
   return note(noClock)
 } catch {
   return note('Could not read GPS clock mode over USB.')
 }
}

// Local USB uses epoch seconds. "clock sync" uses a remote sender timestamp.
// The clock command reports UTC to the minute and Cascade refuses backwards steps.
export async function syncClock(query, now=Date.now) {
 const start=now()
 const epoch=Math.floor(start/1000)
 const failed='Clock sync could not be verified. Check the radio clock.'
 try {
   const reply=await query('time '+epoch,/^(.+)$/)
   const ahead=/clock cannot go backwards/i.test(reply)
   if(!ahead && !/^OK - clock(?: set)?:/i.test(reply)) return failed
   const utc=await query('clock',/^(.+)$/)
   const parts=/^(\d{2}):(\d{2}) - (\d{1,2})\/(\d{1,2})\/(\d{4}) UTC$/.exec(utc)
   if(!parts) return failed
   const [,hour,minute,day,month,year]=parts.map(Number)
   const reported=Date.UTC(year,month-1,day,hour,minute)
   if(reported>Math.floor(now()/60000)*60000)
     return 'Radio clock is ahead of this computer. Cascade will not move it backward.'
   if(reported<Math.floor(start/60000)*60000) return failed
   return 'Clock verified · '+utc
 } catch {
   return failed
 }
}
