import { vi } from 'vitest'

import type { NyvoraApiRequest } from '@/global'

/** Install a fake `window.nyvoraDesktop.api`, the preload bridge every REST helper sends through. */
export function installRestBridge(answer: (request: NyvoraApiRequest) => object) {
  const api = vi.fn(async (request: NyvoraApiRequest) => answer(request))

  Object.defineProperty(window, 'nyvoraDesktop', { configurable: true, value: { api }, writable: true })

  return api
}
