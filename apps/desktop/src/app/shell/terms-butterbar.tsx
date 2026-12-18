import { useStore } from '@nanostores/react'

import { useI18n } from '@/i18n'
import { type ButterbarItem, useButterbar } from '@/store/butterbar'
import { $freeTierStatus } from '@/store/free-tier'

function TermsNotice() {
  const copy = useI18n().t.butterbar.legal

  return <>{copy.before}</>
}

// Module-level so the item keeps one identity across renders.
const TERMS_BUTTERBAR: ButterbarItem = { id: 'free-tier-terms', node: <TermsNotice />, priority: -1, tone: 'neutral' }

/** Accountless free-tier users get a persistent notice that free-tier use is
 *  subject to terms. NYVORA ships no hosted Terms/Privacy pages to link to,
 *  so the notice is plain text rather than a legacy-hosted link. Not
 *  closeable: it stands for as long as they use the free tier. */
export function TermsButterbar() {
  const freeTier = useStore($freeTierStatus)

  useButterbar(freeTier?.available ? TERMS_BUTTERBAR : null)

  return null
}
