mock = """
window.commands=[]
window.requests=0
window.resets=0
window.startPid=0x002a
window.reenumerate=pid=>{
 const previous=window.selectedPort
 window.selectedPort={...previous,getInfo:()=>({usbVendorId:0x239a,usbProductId:pid})}
}
window.serialEvents=new EventTarget()
window.radioName=''
window.identity='3a7f92bc'
window.local='120'
window.regions={us:'us F','us-southeast':'us-southeast F','us-nc':'us-nc F',rdu:'rdu F'}
window.rules=['1 type=grp_txt hops=all channel=public in=none stop']
Object.defineProperty(navigator,'serial',{value:{addEventListener:serialEvents.addEventListener.bind(serialEvents),
 removeEventListener:serialEvents.removeEventListener.bind(serialEvents),
 getPorts:async()=>[window.selectedPort,...(window.ambiguous?[{...window.selectedPort}]:[]),{open(){throw Error('Wrong radio')}}],
 requestPort:async()=>{
 requests++
 if(window.ambiguous){window.ambiguous=false;return window.selectedPort}
 let queue
 const pid=window.startPid
 return window.selectedPort={getInfo:()=>({usbVendorId:0x239a,usbProductId:pid}),open:async()=>{
   window.closedPort=false
   if(window.openFailures>0){openFailures--;throw new DOMException('Booting','NetworkError')}
 }, close:async()=>{window.closedPort=true},
 readable:new ReadableStream({start(c){queue=c}}),
 writable:new WritableStream({write(bytes){
 const query=new TextDecoder().decode(bytes).trim()
 commands.push(query)
 const replies={'get bootloader.ver':'> '+(window.loaderVersion || 'OTAFIX2.4.25'),'advert.zerohop':'OK - zerohop advert sent','get radio':'> '+(window.radioValue||'910.5250244,62.500,7,5'),'get repeat':'> on','gps advert prefs':'ok','gps advert':window.policy||'> none','get lat':'> 0.0000000','get lon':'> 0',
 'set gps clock':'OK - GPS clock (saved)','get gps':window.gpsState||'off, unpowered','get password':'> '+window.secret,'ver':'VERSION_PLACEHOLDER (Build: test)','get role':'> repeater',
  'get public.key':'> '+identity.repeat(8),'get name':'> '+window.radioName,'region default':'default scope is '+(window.defaultRegion||'*'),
  'region get *':window.wildcard||'* except-text','get path.hash.mode':'> 2','get advert.interval':'> '+local,
  'get flood.advert.interval':'> 47','get flood.rule':'> '+(rules.map((_,i)=>(i+1)+'=rule').join(' ')||'off')}
 if(window.room){
   if(window.previousVersion)replies.ver=window.previousVersion+' (Build: test)'
   replies['get role']='> room-server'
   replies['get repeat']=window.forwarding || '> off'
   replies['get path.hash.mode']='> '+(window.hashMode || '2')
   if(query==='set path.hash.mode 1'){window.hashMode='1';replies[query]='OK'}
   if(query==='region default us-nc'){window.defaultRegion='us-nc';replies[query]='default scope is now us-nc'}
   if(query.startsWith('set guest.password ')){window.guestValue=query.slice(19);replies[query]='OK'}
   replies['get guest.password']='> '+window.guestValue
 }
 for(const [key,val] of Object.entries(regions))replies['region get '+key]=val
 if(query==='region put us-east us'){
  regions['us-east']='us-east (us) F'
  replies[query]='OK - (flood allowed)'
 }
 if(query.startsWith('time ')){
   const date=new Date(Number(query.slice(5))*1000)
   window.utc=date.toISOString().slice(11,16)+' - '+date.getUTCDate()+'/'+(date.getUTCMonth()+1)+'/'+date.getUTCFullYear()+' UTC'
   replies[query]='OK - clock set: '+window.utc
 }
 if(query==='clock')replies[query]=window.utc
 if(query.startsWith('set radio '))replies[query]='OK'
 if(query.startsWith('password ')){window.secret=query.slice(9);replies[query]='password now: '+secret}
 if(query.startsWith('set name ')){window.radioName=query.slice(9);replies[query]='OK'}
 if(query==='get flood.rule.5'&&rules.length<5)replies[query]='Err - empty filter slot'
 if(window.longTable&&query==='get flood.rule')replies[query]='> 1=grp_txt~stop ...'
 if(query.startsWith('get flood.rule.')){
  const rule=rules[Number(query.split('.').pop())-1]
  replies[query]=rule?'> '+rule:'Err - empty filter slot'
 }
 if(window.longTable&&query==='get flood.rule.255')replies[query]='Err - filter slot must be 1-63'
 if(window.longTable&&query==='get flood.rule.63')replies[query]='set fr.63 0 24'
 if(query==='set advert.interval 240'){
  if(!window.mismatch)window.local='240'
  replies[query]='OK'
 }
 if(query==='region default *'){window.defaultRegion='<null>';replies[query]='default scope is now *'}
 if(query==='del flood.rule all'){window.rules=[]; replies[query]='OK - all flood filters removed'}
 if(query.startsWith('set flood.rule')){
  const rule=(rules.length+1)+' '+query.slice(query.indexOf('type=')).replace('in=none drop','channel=* in=none drop')
  rules.push(rule.replace('in=none pri=200 stop','channel=* prefix=* in=none priority=200 stop').replace(' hops=', ' mode=radio hops=').replace(' in=none stop',' prefix=* in=none  priority=0 stop').replace(' in=none drop',' prefix=* in=none drop priority=0'))
  replies[query]='OK - '+rule
 }
 if(query==='region denyf * except-text except-advert'){
  window.wildcard='* except-advert except-text'
  replies[query]='OK'
 }
 if(query==='region save')replies[query]='OK'
 if(query==='set gps clock' && !window.rejectCommand)window.gpsState='clock, powered'
 if(query==='gps advert prefs' && query!==window.rejectCommand)window.policy='> prefs'
 if(query===window.rejectCommand)replies[query]='Err - rejected'

 if(query===window.disconnectAt || (window.drop && query==='get name')){queue.close();return}
 const line=query+'\\r\\n  -> '+(replies[query]||'Err - unknown region')+'\\r\\n'
 for(const part of [line.slice(0,-3),line.slice(-3)])queue.enqueue(new TextEncoder().encode(part))
 }})}
}}})
"""
def simulate_transfer(page):
    page.evaluate("""async () => {
      const {Dfu} = await import('/lib/dfu.js')
      const {ESPLoader, Transport} = await import('/lib/esp32.js')
      ESPLoader.prototype.main = async function(){ this.chip = {CHIP_NAME:window.chip} }
      ESPLoader.prototype.flashId = ESPLoader.prototype.after = Transport.prototype.disconnect = async () => {}
      ESPLoader.prototype.readFlash = async function(address, length) {
        if (address !== 0x8000 || length !== 4096) throw Error('Wrong partition address')
        return window.partition
      }
      ESPLoader.prototype.writeFlash = async function(options) {
        const file = options.fileArray[0]
        if (file.data[options.eraseAll && window.chip==='ESP32' ? 4096 : 0] !== 0xe9) throw Error('Invalid ESP image')
        window.espWrite = [file.address, options.eraseAll, file.data.length]
      }
      Dfu.forceDfuMode = async () => { window.dfu = true; window.resets++; reenumerate(0x002a) }
      Dfu.prototype.sendImage = async function(image, report) {
        window.imageModes.push(image.mode)
        if (image.mode===2) {
          if(this.port!==window.selectedPort || !window.erased || image.firmware.length!==40960)
            throw Error('Unexpected bootloader transfer')
          reenumerate(0x0029)
          report(image.firmware.length)
          return
        }
        if (window.chainErase) {
          window.chainErase=false
          window.erased=image.firmware.length
          if(this.port!==window.selectedPort) throw Error('Wrong bootloader')
          reenumerate(0x002a)
          window.ambiguous=window.extraBootloader
          report(image.firmware.length)
          return
        }
        if (window.sendingEraser) {
          window.erased = image.firmware.length
          report(image.firmware.length)
          return
        }
        if(this.port!==window.selectedPort || ![0x002a,0x0029].includes(this.port.getInfo().usbProductId))
          throw Error('Expected the selected serial bootloader')
        reenumerate(0x8029)
        window.writes++
        report(image.firmware.length)
      }
    }""")
    page.evaluate("window.writes=0;window.imageModes=[]")

# Synthetic USB ports only. Changing modes replaces the SerialPort object.
companion_mock = """
window.writes=window.touches=window.requests=0
window.usePort=info=>window.currentPort={getInfo:()=>info}
Object.defineProperty(navigator,'serial',{value:Object.assign(new EventTarget(),{
  getPorts:async()=>[currentPort],
  requestPort:async({filters}={})=>{
    requests++
    if(window.cancelPort) throw new DOMException('Cancelled','NotFoundError')
    window.bootId=filters?.[0] ?? {usbVendorId:123,usbProductId:100}
    window.appId=filters?.at(-1) ?? bootId
    return usePort(window.fromApplication ? appId : bootId)
  }
})})
"""
