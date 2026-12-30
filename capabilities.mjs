import {familiesFor} from './site/catalog.js'
import {pickerTools} from './site/descriptors.js'
import {discovery} from './discovery.mjs'

export const build = (enabled,alias) => discovery('flasher',
  ['companion','repeater'].map(role=>({role,tools:pickerTools(role,familiesFor(role==='repeater'))})),
  enabled,alias)
