import { describe, expect, it } from 'vitest'

import {
  normalizeNyvoraOpenString,
  pathFromNyvoraDeepLink,
  pathFromOpenDeepLink,
  resolveNyvoraOpenPath
} from './nyvora-open-target'

describe('normalizeNyvoraOpenString', () => {
  it('accepts hash-router paths and strips a leading hash', () => {
    expect(normalizeNyvoraOpenString('/index-network/intent/1')).toBe('/index-network/intent/1')
    expect(normalizeNyvoraOpenString('#/index-network/intent/1')).toBe('/index-network/intent/1')
  })

  it('maps plugin-scoped nyvora:// deep links to the same path', () => {
    expect(normalizeNyvoraOpenString('nyvora://index-network/intent/1')).toBe('/index-network/intent/1')
    expect(normalizeNyvoraOpenString('nyvora://index-network/intent/1?focus=true')).toBe(
      '/index-network/intent/1?focus=true'
    )
  })

  it('maps nyvora://open/… deep links by stripping the open host', () => {
    expect(normalizeNyvoraOpenString('nyvora://open/index-network/intent/1')).toBe('/index-network/intent/1')
    expect(normalizeNyvoraOpenString('nyvora://open/settings/plugins')).toBe('/settings/plugins')
  })

  it('rejects reserved nyvora kinds and unsafe paths', () => {
    expect(normalizeNyvoraOpenString('nyvora://blueprint/morning-brief')).toBeNull()
    expect(normalizeNyvoraOpenString('nyvora://plugin/install')).toBeNull()
    expect(normalizeNyvoraOpenString('https://example.com/x')).toBeNull()
    expect(normalizeNyvoraOpenString('/../etc/passwd')).toBeNull()
    expect(normalizeNyvoraOpenString('index-network')).toBeNull()
  })
})

describe('resolveNyvoraOpenPath', () => {
  it('merges structured path + params', () => {
    expect(resolveNyvoraOpenPath({ path: '/index-network/intent/1', params: { focus: 'true' } })).toBe(
      '/index-network/intent/1?focus=true'
    )
  })

  it('resolves href the same as a bare string', () => {
    expect(resolveNyvoraOpenPath({ href: 'nyvora://index-network/intent/1' })).toBe('/index-network/intent/1')
  })
})

describe('pathFromNyvoraDeepLink', () => {
  it('builds the navigate path from a plugin-scoped deep-link payload', () => {
    expect(pathFromNyvoraDeepLink('index-network', 'intent/1')).toBe('/index-network/intent/1')
  })

  it('builds the navigate path from nyvora://open/… payloads', () => {
    expect(pathFromOpenDeepLink('index-network/intent/1')).toBe('/index-network/intent/1')
    expect(pathFromNyvoraDeepLink('open', 'agent/42')).toBe('/agent/42')
  })

  it('ignores reserved kinds', () => {
    expect(pathFromNyvoraDeepLink('blueprint', 'morning-brief')).toBeNull()
    expect(pathFromNyvoraDeepLink('plugin', 'install')).toBeNull()
  })
})
