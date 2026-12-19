'use strict';
// CSS handles new nodes and YouTube's same-document navigation without a DOM observer.
async function applyPreferences() {
  const prefs = await browser.storage.local.get(defaults);
  for (const key of Object.keys(defaults)) {
    document.documentElement.toggleAttribute(`data-let-yt-${key}`, prefs.enabled && prefs[key]);
  }
}
browser.storage.onChanged.addListener((_, area) => {
  if (area === 'local') applyPreferences();
});
applyPreferences();
