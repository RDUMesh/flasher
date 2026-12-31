import assert from 'node:assert/strict'
import {existsSync, readFileSync, writeFileSync, unlinkSync} from 'node:fs'
const generated = !existsSync('site/network.js')
if (generated) {
  writeFileSync('site/network.js','export default '+readFileSync('catalog/network.json','utf8'),{flag:'wx'})
  process.on('exit',()=>unlinkSync('site/network.js'))
}
const {configureLocation,matchesPreset} = await import('./site/repeater.js')

async function run(policy, lat='> 0', lon='> 0', state="Can't find GPS") {
  const responses = {'get gps':state, 'get lat':lat, 'get lon':lon, 'gps advert prefs':'ok'}
  const commands = []
  const result = await configureLocation(async command => {
    commands.push(command)
    return command === 'gps advert' ? policy.shift() : responses[command]
  })
  return {...result, commands}
}

for (const reply of ['> prefs','GPS unavailable','Err - unknown command']) {
  const result = await run([reply,reply])
  assert.equal(result.canAnnounce,true)
  assert.equal(result.clockNote,'No GPS clock detected.')
  assert(!result.commands.includes('set gps clock'))
}
assert.deepEqual((await run(['> prefs'],'> 35','> -78')).commands,['get gps','gps advert'])
for (const initial of ['> none','> share']) {
  const result=await run([initial,'> prefs'],'> 35','> -78')
  assert.equal(result.canAnnounce,true)
  assert.deepEqual(result.commands,['get gps','gps advert','gps advert prefs','gps advert'])
  assert.equal((await run([initial,initial])).canAnnounce,false)
}
assert.equal((await run(['GPS unavailable'],'> 35')).canAnnounce,false)
assert.equal((await run(['GPS unavailable'],'unknown')).canAnnounce,false)
assert.equal((await run(['> prefs'],'> 0','> 0','clock, powered')).gps,'Adverts use saved coordinates when set. GPS clock mode verified.')

assert.equal(matchesPreset('910.5250244,62.500,7,5'),true)
assert.equal(matchesPreset('910.525,62.5,7,5'),true)
for (const wrong of ['909,62.5,7,5','910.525,125,7,5','910.525,62.5,8,5','910.525,62.5,7,6','']) {
  assert.equal(matchesPreset(wrong),false)
}
