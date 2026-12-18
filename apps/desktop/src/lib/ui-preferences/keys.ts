/**
 * Which persisted keys are machine-level UI preferences (#145213).
 *
 * Only these leave localStorage for the machine's shared store, so native
 * Desktop and every browser that opens this machine's Webapp show the same
 * choices. Scoped families keep their scope inside the key name (a
 * `….profile.<name>` or per-connection suffix): only the location changes.
 *
 * Deliberately NOT here (they stay in this browser/window):
 * - credentials, grants and connection config: gateway registry, custom model
 *   endpoints, plugin decisions and preview-script grants, embed permissions;
 * - per-window or per-device runtime state: layout tree, open tiles and tabs,
 *   last route/session, scroll, zoom, pet and popout geometry, keep-awake;
 * - drafts, queues, journals and caches: composer queue, in-flight turns,
 *   pending/prepared submissions, previews, pricing, backend skin cache, the
 *   "provider configured" onboarding cache (each backend answers that itself);
 * - one-off notices: butterbar, update and real-profile prompts.
 */

const SHARED_KEYS: ReadonlySet<string> = new Set([
  // Appearance.
  'nyvora-desktop-theme-v2',
  'nyvora-desktop-mode-v1',
  'nyvora-desktop-profile-themes-v1',
  'nyvora-desktop-profile-modes-v1',
  'nyvora-desktop-user-themes-v1',
  'nyvora.desktop.backdrop.v1',
  'nyvora.desktop.chat-text-scale.v1',
  'nyvora.desktop.interfaceMode.v1',
  'nyvora.desktop.portalAccent.v1',
  'nyvora.desktop.portalArtwork.v1',
  'nyvora.desktop.portalDensity.v1',
  'nyvora.desktop.portalReadingWidth.v1',
  'nyvora.desktop.portalSidebarStyle.v1',
  'nyvora.desktop.textDirection',
  'nyvora.desktop.translucency.v2',
  'nyvora.desktop.user-bubble-transparency.v1',
  // Sessions sidebar and profile rail.
  'nyvora.desktop.agentShell.v1',
  'nyvora.desktop.agentsGroupedByWorkspace',
  'nyvora.desktop.profileColors',
  'nyvora.desktop.profileOrder',
  'nyvora.desktop.profileRailVisible',
  'nyvora.desktop.sessionListDensity',
  'nyvora.desktop.sessionOrder',
  'nyvora.desktop.sessionOrder.manual',
  'nyvora.desktop.showAllProfiles',
  'nyvora.desktop.sidebarAgentsGrouped.allProfiles',
  'nyvora.desktop.sidebarCardRows',
  'nyvora.desktop.sidebarGrouping',
  'nyvora.desktop.sidebarGrouping.allProfiles',
  'nyvora.desktop.sidebarHideMessaging',
  'nyvora.desktop.sidebarRowMeta',
  'nyvora.desktop.sidebarShowAllSessions',
  'nyvora.desktop.sidebarShowArchived',
  'nyvora.desktop.sidebarSortKey',
  // Status bar.
  'nyvora.desktop.statusbarHidden.v2',
  'nyvora.desktop.statusbarOrder.v1',
  'nyvora.desktop.statusbarVisible.v2',
  // Transcript and tools.
  'nyvora.desktop.hideThreadTimeline',
  'nyvora.desktop.reasoning.collapsedByDefault',
  'nyvora.desktop.toolView.hideCodeDiffs',
  'nyvora.desktop.toolView.technical',
  // Shell, panes and behaviour.
  'nyvora.desktop.alwaysExternalLinks.v1',
  'nyvora.desktop.capabilities.catalogCardView',
  'nyvora.desktop.composerPopout.enabled',
  'nyvora.desktop.composerPopout.gesturesEnabled',
  'nyvora.desktop.files.showIgnored',
  'nyvora.desktop.keybinds',
  'nyvora.desktop.layoutPresets.v2',
  'nyvora.desktop.panesFlipped',
  'nyvora.desktop.tabStripDefault',
  'nyvora.desktop.titlebarAppActions',
  // Guidance: what the user already skipped, saw or dismissed does not come
  // back in every new browser or origin (#145600).
  'nyvora-onboarding-skipped-v1',
  'nyvora.desktop.guidance.v1',
  'nyvora.desktop.tips.last.v1',
  'nyvora.desktop.tips.next.v1',
  'nyvora.desktop.tips.retired.v1',
  'nyvora.desktop.tips.rotation.v1',
  'nyvora.desktop.tips.shownAt.v1',
  'nyvora.desktop.tours.v1',
  // Sound and media.
  'nyvora.desktop.autoSpeakReplies',
  'nyvora.desktop.completionSoundVariantId',
  'nyvora.desktop.hapticsMuted',
  'nyvora.desktop.videoPlaybackSpeed',
  // Model picker.
  'nyvora.desktop.collapsed-providers',
  'nyvora.desktop.favorite-models',
  // visible-models is a diff against known-models: they only make sense together.
  'nyvora.desktop.known-models',
  'nyvora.desktop.model-presets',
  'nyvora.desktop.visible-models'
])

/** Families whose scope rides in the key suffix (gateway aliases/order/collapsed). */
const SHARED_PREFIXES: readonly string[] = ['nyvora.desktop.sidebar.gatewayGroups.v1.']

export function isSharedPreferenceKey(key: string): boolean {
  return SHARED_KEYS.has(key) || SHARED_PREFIXES.some(prefix => key.startsWith(prefix))
}
