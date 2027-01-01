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
window.rules=['set fr.1 5 c=public i=n s']
window.factory={"build": "v1.19.0.2-halo-keymind-cascade-dev-86ece2b4", "commands": ["set flood.rule.1 type=ota hops=all drop suspend=tempradio", "set flood.rule.2 type=any channel=#wardriving hops=3+ drop", "set flood.rule.3 type=any channel=#wardriving hops=all mode=bridge,cross drop", "set flood.rule.4 type=req hops=10+ in=none drop", "set flood.rule.5 type=group_data hops=10+ in=none drop", "set flood.rule.6 type=req rate=6/min by=src", "set flood.rule.7 type=path rate=6/min by=src", "set flood.rule.8 type=anon_req rate=6/min by=src", "region allowf *", "region save"], "readback": ["set fr.1 12 d f=t", "set fr.2 any 3+ c=#wardriving d", "set fr.3 any m=bc c=#wardriving d", "set fr.4 0 10+ i=n d", "set fr.5 6 10+ i=n d", "set fr.6 0 by=src q=6", "set fr.7 8 by=src q=6", "set fr.8 7 by=src q=6"]}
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
 if(query.startsWith('get fr.')||query.startsWith('get flood.rule.')){
  const slot=Number(query.split('.').pop())
  replies[query]=rules.find(line=>line.startsWith('set fr.'+slot+' '))||'Err - empty filter slot'
 }
 replies['get fr.1 sender']='>'
 replies['get flood.rule.255']='Err - filter slot must be 1-'+(window.capacity||63)
 if(window.longTable)replies['get fr.63']='set fr.63 0 24'
 if(query==='del flood.rule.63'){window.longTable=false;replies[query]='OK'}
 if(query==='set advert.interval 240'){
  if(!window.mismatch)window.local='240'
  replies[query]='OK'
 }
 if(query==='region default *'){window.defaultRegion='<null>';window.wildcard='* F';replies[query]='default scope is now *'}
 if(query.startsWith('set flood.rule.')){
  const index=factory.commands.indexOf(query)
  if(index>=0 && !window.ignoreWrite){rules[index]=factory.readback[index]}
  replies[query]='OK'
 }
 if(query==='region allowf *'){window.wildcard='* F';replies[query]='OK'}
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
      Dfu.forceDfuMode = async () => { window.dfu = true; window.resets++; reenumerate(window.bootPid || 0x002a) }
      Dfu.prototype.sendImage = async function(image, report) {
        window.imageModes.push(image.mode)
        if (image.mode===2) {
          if(this.port!==window.selectedPort || (!window.erased && !window.expectUpdateLoader) || image.firmware.length!==40960)
            throw Error('Unexpected bootloader transfer')
          reenumerate(0x0029)
          window.ambiguous=window.afterLoaderPrompt
          report(image.firmware.length)
          return
        }
        if (window.chainErase) {
          window.chainErase=false
          window.erased=image.firmware.length
          if(this.port!==window.selectedPort) throw Error('Wrong bootloader')
          reenumerate(window.bootPid || 0x002a)
          window.ambiguous=window.extraBootloader
          report(image.firmware.length)
          return
        }
        if (window.sendingEraser) {
          window.erased = image.firmware.length
          report(image.firmware.length)
          return
        }
        if(this.port!==window.selectedPort || ![0x002a,0x0029,0x0071].includes(this.port.getInfo().usbProductId))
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
