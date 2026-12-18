import type { BaseLayoutProps } from 'fumadocs-ui/layouts/shared';
import { localizedHref, OPERATOR_MARKETPLACE_URL, publicHref, type Locale } from './urls';

export function layoutOptions(locale: Locale): BaseLayoutProps {
  return {
    nav: {
      url: localizedHref('/', locale),
      title: <><img src={publicHref('/img/nyvora-wordmark.png')} alt="" height={28} className="h-7 w-auto" /><span className="sr-only">NYVORA Agent</span></>,
    },
    links: [
      { text: 'Docs', url: localizedHref('/', locale) },
      ...(OPERATOR_MARKETPLACE_URL
        ? [
            { text: 'Skills', url: OPERATOR_MARKETPLACE_URL.skills, external: true },
            { text: 'Plugins', url: OPERATOR_MARKETPLACE_URL.plugins, external: true },
          ]
        : []),
      { text: 'Download', url: localizedHref('/getting-started/installation', locale), external: false },
    ],
    themeSwitch: { enabled: true },
  };
}
