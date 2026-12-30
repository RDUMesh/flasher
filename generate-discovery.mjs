import {mkdirSync,writeFileSync,rmSync} from 'node:fs'
import {build} from './capabilities.mjs'
import {guide} from './discovery.mjs'

const info = build(process.env.PUBLIC_WEBMCP==='true',process.env.PUBLIC_WEBMCP_ALIAS!=='false')
const {doc,title,json,markdown} = info
const root = doc.site==='portal'?'dist/':'site/'
mkdirSync(root+'agents',{recursive:true})
writeFileSync(root+'agents/capabilities.json',json)
writeFileSync(root+'llms.txt',markdown)
const alias = root+'.well-known/webmcp'
if (doc.experimentalAlias) {
  mkdirSync(root+'.well-known',{recursive:true})
  writeFileSync(alias,json)
} else rmSync(alias,{force:true})
if (doc.site==='flasher') {
  writeFileSync(root+'agents/index.html',`<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Agent guide · ${title}</title>
<link rel="canonical" href="${doc.guide}">
<link rel="describedby" type="application/json" href="${doc.capabilities}">
</head><body style="background:#f6fafb;color:#163246">${guide(info)}</body></html>`)
}
