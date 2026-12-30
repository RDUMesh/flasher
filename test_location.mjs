import assert from 'node:assert/strict'
import {existsSync, readFileSync, writeFileSync, unlinkSync} from 'node:fs'
const generated = !existsSync('site/network.js')
if (generated) {
  writeFileSync('site/network.js','export default '+readFileSync('catalog/network.json','utf8'),{flag:'wx'})
  process.on('exit',()=>unlinkSync('site/network.js'))
}
const {configureLocation,matchesPreset} = await import('./site/repeater.js')

async function run(policy, lat='> 0', lon='> 0', state="Can't find GPS") {
  const responses = {'get gps':state, 'get lat':lat, 'get lon':lon, 'gps advert none':'Err - rejected'}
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
assert.equal((await run(['> none'])).commands.includes('gps advert none'),false)
assert.equal((await run(['> prefs','> none'],'> 35')).canAnnounce,true)
assert.equal((await run(['> prefs','> prefs'],'> 35')).canAnnounce,false)
assert.equal((await run(['> prefs','> prefs'],'> 0','> -78')).canAnnounce,false)
assert.equal((await run(['> share','> share'])).canAnnounce,false)
assert.equal((await run(['> prefs','> prefs'],'unknown')).canAnnounce,false)
assert.equal((await run(['> none'],'> 0','> 0','clock, powered')).gps,'Position advertising off. GPS clock mode verified.')

assert.equal(matchesPreset('910.5250244,62.500,7,5'),true)
assert.equal(matchesPreset('910.525,62.5,7,5'),true)
for (const wrong of ['909,62.5,7,5','910.525,125,7,5','910.525,62.5,8,5','910.525,62.5,7,6','']) {
  assert.equal(matchesPreset(wrong),false)
}
