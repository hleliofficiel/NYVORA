import type { ReactNode } from 'react'

import { useI18n } from '@/i18n'

import type { CatalogKind } from './catalog-data'

/** One banner for every catalog. The wing and copy are shared; the page supplies its own management actions. NYVORA ships no submission or docs destination, so no external CTAs are offered. */
export function CatalogDeveloper({ actions }: { kind: CatalogKind; actions?: ReactNode }) {
  const { t } = useI18n()
  const d = t.catalog.developer

  return (
    <section data-catalog-section="developer">
      <header className="catalog-section-heading"><h2>{d.heading}</h2></header>
      <div className="catalog-developer">
        <div aria-hidden className="catalog-developer-art" />
        <div className="catalog-developer-content">
          <span aria-hidden className="catalog-developer-mark" />
          <h3>{d.title}</h3>
          <p className="text-sm text-(--ui-text-secondary)">{d.pitch}<br />{d.pitchFollowUp}</p>
        </div>
      </div>
      {actions && <div className="catalog-developer-management">{actions}</div>}
    </section>
  )
}
