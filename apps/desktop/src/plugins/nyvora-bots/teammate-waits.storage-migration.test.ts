// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'

const CURRENT = 'nyvora.plugin.nyvora-bots.teammate-waits-dismissed'
const LEGACY = 'hermes.plugin.hermes-bots.teammate-waits-dismissed'

afterEach(() => {
  localStorage.clear()
  vi.resetModules()
})

describe('Bot Mode dismissal storage rename', () => {
  it('copies the legacy dismissal map without deleting it or touching unrelated keys', async () => {
    localStorage.setItem(LEGACY, JSON.stringify({ deliveryA: true }))
    localStorage.setItem('unrelated.preference', 'keep')
    const { $dismissedDeliveries } = await import('./teammate-waits')

    expect($dismissedDeliveries.get()).toEqual({ deliveryA: true })
    expect(localStorage.getItem(CURRENT)).toBe(JSON.stringify({ deliveryA: true }))
    expect(localStorage.getItem(LEGACY)).toBe(JSON.stringify({ deliveryA: true }))
    expect(localStorage.getItem('unrelated.preference')).toBe('keep')
  })

  it('uses canonical NYVORA data when both namespaced keys exist', async () => {
    localStorage.setItem(LEGACY, JSON.stringify({ old: true }))
    localStorage.setItem(CURRENT, JSON.stringify({ current: true }))
    const { $dismissedDeliveries } = await import('./teammate-waits')

    expect($dismissedDeliveries.get()).toEqual({ current: true })
    expect(localStorage.getItem(LEGACY)).toBe(JSON.stringify({ old: true }))
    expect(localStorage.getItem(CURRENT)).toBe(JSON.stringify({ current: true }))
  })
})
