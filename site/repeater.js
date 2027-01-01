// Only fixed queries and validated, reviewed settings reach the serial console.
import network from './network.js'
const {radio,profiles} = network
const defaults = profiles.repeater
const fields = [radio.frequencyHz/1e6, radio.bandwidthHz/1000, radio.spreadingFactor, radio.codingRateDenominator]
export const description = `${fields[0]} MHz · ${fields[1]} kHz · SF${fields[2]} · CR 4/${fields[3]}. Wildcard default with RDU regions and five flood rules. ${defaults.pathBytes}-byte paths. Local interval ${defaults.localMinutes} minutes, flood interval ${defaults.floodHours} hours. GPS for clock only where supported.`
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

export const policy = ['del flood.rule all',
 'set flood.rule.1 type=grp_txt hops=all channel=public in=none stop',
 'set flood.rule type=grp_txt hops=all channel=#hamradio in=none stop',
 'set flood.rule type=grp_txt hops=all channel=#rdumesh in=none stop',
 'region denyf * except-text except-advert',
 'region save',
 'set flood.rule type=advert hops=all in=none pri=200 stop',
 'set flood.rule type=any hops=all in=none drop']

function isSlot(line,slot){
 return line.startsWith('> '+slot+' ')||line.startsWith('set fr.'+slot+' ')
}

async function snapshot(query,room){
  const version=await query('ver',/^(.+\d+\.\d+.*)$/)
  await query('get role',room ? /^>\s*(room-server)$/i : /^>\s*(repeater)$/i)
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
  const filters=await query('get flood.rule',/^(.+)$/)
  const rules=[]
  let complete=!filters.includes('...')
  if(!complete){
   // The summary is capped at 160 bytes. Query the board's capacity, then
   // include empty slots in the scan because operators can leave gaps.
   const range=await query('get flood.rule.255',/^(.+)$/)
   const limit=Number(/^Err - filter slot(?: must be|:) 1-(\d+)$/.exec(range)?.[1])
   if(limit>=1&&limit<=254){
    for(let slot=1;slot<=limit;slot++){
     const line=await query('get flood.rule.'+slot,/^(.+)$/)
     if(line==='Err - empty filter slot')continue
     if(!isSlot(line,slot))throw Error('Could not read filter slot '+slot+'.')
     rules.push(line)
    }
    complete=true
   }
  }else{
   for(const match of filters.matchAll(/(?:^|\s)(\d{1,3})=/g)){
    const line=await query('get flood.rule.'+match[1],/^(.+)$/)
    if(!isSlot(line,Number(match[1])))throw Error('Unexpected rule detail.')
    rules.push(line)
   }
  }
  return {key,rules,filters,complete,version,name,reportedRegion,region,hash,local,flood,wildcard,tree}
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
 const missing=additions(before)
 for(const {name,parent} of missing)lines.push('region put '+name+' '+parent)
 if(region!==before.region)lines.push('region default '+region)
 if(missing.length||region!==before.region)lines.push('region save')
 if(hash!==before.hash)lines.push('set path.hash.mode '+hash)
 if(local!==before.local)lines.push('set advert.interval '+local)
 if(flood!==before.flood)lines.push('set flood.advert.interval '+flood)
 if(replace)lines.push(...policy,'region get *','get flood.rule')
 return lines
}

function tokens(line){
 return line.trim().toLowerCase().replace(/\bpri=/g,'priority=').split(/\s+/).sort().join(' ')
}

export function matchesPolicy(snapshot){
 if(!snapshot.complete||tokens(snapshot.wildcard)!=='except-advert except-text'||snapshot.rules.length!==5)return false
 return ['public','#hamradio','#rdumesh','*','*'].every((channel,i)=>{
  const type=i===4?'any':i===3?'advert':'grp_txt'
  const action=i===4?'drop':'stop'
  const expected=`> ${i+1} type=${type} mode=radio hops=all channel=${channel} prefix=* in=none priority=${i===3?200:0} ${action}`
  return tokens(snapshot.rules[i])===tokens(expected)
 })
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

async function configure(query,{name,password,version,gpsControl,preserve,reconnect,room,guest,verifyLoader},report) {
 const before=await snapshot(query,room)
 if(!before.version.includes(version)) throw Error('Unexpected firmware version.')
 if (verifyLoader) {
   const loader = await query('get bootloader.ver',/^>\s*(.+)$/)
   if (loader !== 'OTAFIX2.4.25') throw Error('Expected OTAFIX 2.4.25. Check the bootloader before configuring.')
 }
 if(preserve) {
   report('Verifying saved settings…','verify')
   await verifyRadio(query,true)
   if(!room && await query('get repeat',/^>\s*(.+)$/)!=='on')
     throw Error('Forwarding is off. No settings changed.')
   return before
 }
 if(reconnect && !confirm('Apply setup to '+before.name+' (key '+before.key.slice(0,12)+'…)?'))
   throw Error('Setup canceled.')
 // Read the post-boot identity: an erase can generate a new key.
 if(!room && !name) name='RDU-'+before.key.slice(0,8).toUpperCase()
 if(settingsError({name,password,room,guest})) throw Error('Check name and password.')
 const profile=room ? profiles.companion : defaults
 const target={name,region:profile.scope,hash:String(profile.pathBytes-1),local:String(defaults.localMinutes),flood:String(defaults.floodHours),replace:!room && !matchesPolicy(before)}
 const commands=plan(before,target)
  if(target.replace){
   if(!/^>\s*(off$|\d+=)/i.test(before.filters)||!before.complete)
    throw Error('Incomplete rule summary. Review filters manually.')
   await query('get flood.rule.5',/^(?:>\s*5\s+.+|set fr\.5 .+|Err - empty filter slot)$/i)
  }

   report('Applying RDUMesh settings…','apply')
   const echoed=await query('password '+password,/^password now: (.+)$/)
   if(echoed!==password || await query('get password',/^>\s*(.+)$/)!==password)
     throw Error('Admin password verification failed.')
   if(room){
     await query('set guest.password '+guest,/^OK$/)
     if(await query('get guest.password',/^>\s*(.+)$/)!==guest)
       throw Error('Guest password verification failed.')
   }
   for(const line of commands){
    if(line==='region get *'||line==='get flood.rule')continue // included in snapshot below

    if(line.startsWith('region put ')){
     await query(line,/^OK - \(flood allowed\)$/)
    }else if(line.startsWith('region default ')){
     const scope=await query(line,/^default scope is now (\S+)$/)
     if(scope!==target.region)throw Error('Unexpected region.')
    }else if(line==='region save'){
     await query(line,/^OK$/)
     for(const {name,parent} of additions(before)){
      const expected=name+(parent==='*'?'':' ('+parent+')')+' F'
      if(await query('region get '+name,/^(.+)$/)!==expected)throw Error('Check new region '+name+'.')
     }
    }else if(line.startsWith('set flood.rule')||line==='del flood.rule all'){
     await query(line,/^OK(?: - .+)?$/)
    }else await query(line,/^OK$/)
   }

   report('Verifying configuration…','verify')
   const after=await snapshot(query,room)
   for(const key of ['name','region','hash','local','flood'])
    if(after[key]!==target[key])throw Error('Readback mismatch for '+key+': expected '+target[key]+', received '+after[key]+'.')
   if(after.key!==before.key)throw Error('Identity changed.')
   if(room){
    if(after.repeat!==before.repeat)throw Error('Repeater setting changed unexpectedly.')
   }else if(target.replace){
    if(!matchesPolicy(after))throw Error('Check wildcard exceptions and all five flood rules, including advert priority 200.')
   }
   else if(after.filters!==before.filters||JSON.stringify(after.rules)!==JSON.stringify(before.rules)||
    after.wildcard!==before.wildcard)throw Error('Check the forwarding policy manually.')
   await verifyRadio(query,false)
   if(!room){
     if(await query('get repeat',/^>\s*(.+)$/)!=='on') await query('set repeat on',/^OK/i)
     await query('get repeat',/^>\s*on$/)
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
