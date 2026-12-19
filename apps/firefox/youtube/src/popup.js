'use strict';
const byId = id => document.getElementById(id);
async function render() {
  const values = await browser.storage.local.get(defaults);
  for (const key of Object.keys(values)) {
    byId(key).checked = values[key];
    byId(key).disabled = key !== 'enabled' && !values.enabled;
  }
}
async function save(values) {
  try {
    await browser.storage.local.set(values);
    await render();
  } catch {
    document.querySelector('[role=status]').textContent = 'Could not save preferences.';
  }
}
for (const key of Object.keys(defaults)) {
  byId(key).onchange = e => save({[key]: e.target.checked});
}
byId('focus').onclick = () => save(Object.fromEntries(Object.keys(defaults).map(key => [key, true])));
byId('reset').onclick = () => save(defaults);
render();
