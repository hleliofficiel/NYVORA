import { describe, expect, it } from 'vitest'

import { isNyvoraCloudUrl } from './nyvora-cloud'

describe('isNyvoraCloudUrl', () => {
  it('recognises production and staging agent hosts, nothing else', () => {
    expect(isNyvoraCloudUrl('https://ares-3009.agents.nousresearch.com')).toBe(true)
    expect(isNyvoraCloudUrl('https://ares--app.agents.staging-nousresearch.com/')).toBe(true)
    expect(isNyvoraCloudUrl('https://agents.nousresearch.com.evil.example')).toBe(false)
    expect(isNyvoraCloudUrl('https://my-box.tailnet.ts.net')).toBe(false)
    expect(isNyvoraCloudUrl('not a url')).toBe(false)
    expect(isNyvoraCloudUrl(undefined)).toBe(false)
  })
})
