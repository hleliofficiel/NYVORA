import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { usageStatsCopy } from './usage-stats-copy'
import { UsageStatsDialog } from './usage-stats-dialog'

const copy = usageStatsCopy('en')
const originalDesktop = window.nyvoraDesktop

afterEach(() => {
  cleanup()
  window.nyvoraDesktop = originalDesktop
})

describe('UsageStatsDialog', () => {
  it('offers no hosted documentation destination for the shared-metrics page', () => {
    const openExternal = vi.fn()

    window.nyvoraDesktop = { ...originalDesktop, openExternal } as typeof window.nyvoraDesktop

    render(<UsageStatsDialog choose={vi.fn()} onClose={vi.fn()} reask={false} saving={false} />)

    expect(screen.queryByRole('link', { name: copy.dialog.seeShared })).toBeNull()
    expect(openExternal).not.toHaveBeenCalled()
  })
})
