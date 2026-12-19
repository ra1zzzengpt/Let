'use strict';
const $ = id => document.getElementById(id);
const engines = {Google: 'https://www.google.com/search?q=', DuckDuckGo: 'https://duckduckgo.com/?q=', GitHub: 'https://github.com/search?q='};
const defaults = {
  palette: 'mono', engine: 'Google', tasks: [], timer: {remaining: 1500, end: 0},
  links: [['GitHub', 'https://github.com/'], ['YouTube', 'https://www.youtube.com/'],
    ['MDN', 'https://developer.mozilla.org/'], ['Arch Wiki', 'https://wiki.archlinux.org/']]
};
let state = defaults;
function site(value) {
  try {
    const url = new URL(value);
    if (['https:', 'http:'].includes(url.protocol) && !url.username && !url.password) return url.href;
  } catch { /* Invalid addresses are not used as links. */ }
  return null;
}
function save(change) {
  return browser.storage.local.set(change).catch(() => { $('status').textContent = 'Could not save your settings.'; });
}
function node(tag, text = '') {
  const item = document.createElement(tag);
  item.textContent = text;
  return item;
}
function control(name, text, action) {
  const button = node('button', text);
  button.setAttribute('aria-label', name);
  button.onclick = action;
  return button;
}
function remove(key, index, name) {
  return control(`Remove ${name}`, '×', () => save({[key]: state[key].filter((_, i) => i !== index)}));
}
function links() {
  $('links').replaceChildren();
  state.links.forEach(([name, url], index) => {
    if (!site(url)) return;
    const chip = node('span');
    const link = node('a', name);
    link.href = site(url);
    chip.append(link, remove('links', index, name));
    $('links').append(chip);
  });
  $('links').append(control('Add shortcut', '+', () => $('shortcut').showModal()));
}
function tasks() {
  $('tasks').replaceChildren();
  $('total').textContent = `${state.tasks.filter(item => item.done).length} / ${state.tasks.length}`;
  state.tasks.forEach(({text, done}, index) => {
    const row = node('li');
    const label = node('label');
    const check = node('input');
    check.type = 'checkbox';
    check.checked = done;
    check.onchange = () => save({tasks: state.tasks.map((item, i) => i === index ? {...item, done: check.checked} : item)});
    label.append(check, text);
    row.append(label, remove('tasks', index, text));
    $('tasks').append(row);
  });
}
const pad = n => String(n).padStart(2, '0');
function remaining() {
  const t = state.timer;
  return t.end ? Math.max(0, Math.ceil((t.end - Date.now()) / 1000)) : t.remaining;
}
function tick() {
  const now = new Date();
  $('clock').textContent = `${pad(now.getHours())}:${pad(now.getMinutes())}`;
  $('date').textContent = now.toLocaleDateString(undefined, {weekday: 'long', month: 'long', day: 'numeric'});
  const left = remaining();
  $('progress').value = 1500 - left;
  $('digits').textContent = `${pad(Math.floor(left / 60))}:${pad(left % 60)}`;
  $('phase').textContent = !left ? 'Complete' : state.timer.end ? 'Focusing' : left === 1500 ? 'Ready' : 'Paused';
  $('start').textContent = !left ? 'Again' : state.timer.end ? 'Pause' : left === 1500 ? 'Start' : 'Resume';
}
async function render() {
  state = await browser.storage.local.get(defaults);
  document.documentElement.dataset.palette = state.palette;
  for (const button of document.querySelectorAll('[data-theme]')) {
    button.setAttribute('aria-pressed', String(button.dataset.theme === state.palette));
  }
  $('engine').value = state.engine;
  links(); tasks(); tick();
}
$('start').onclick = () => {
  const left = remaining();
  save({timer: state.timer.end && left ? {end: 0, remaining: left} : {end: Date.now() + (left || 1500) * 1000}});
};
$('reset').onclick = () => save({timer: defaults.timer});
$('engine').onchange = () => save({engine: $('engine').value});
$('search').onsubmit = event => {
  event.preventDefault();
  const q = $('query').value.trim();
  if (!q) return;
  const address = /^[\w-]+(?:\.[\w-]+)+(?:[/:?#]|$)/.test(q) && !/\s/.test(q) ? `https://${q}` : q;
  location.assign(site(address) || engines[$('engine').value] + encodeURIComponent(q));
};
$('new-task').onsubmit = event => {
  event.preventDefault();
  const text = $('task-name').value.trim();
  if (text) save({tasks: [...state.tasks, {text, done: false}]});
  $('task-name').value = '';
};
$('close').onclick = () => $('shortcut').close();
$('url').oninput = () => $('url').setCustomValidity('');
$('new-link').onsubmit = event => {
  event.preventDefault();
  const address = site($('url').value);
  const name = $('link-name').value.trim();
  if (!address) {
    $('url').setCustomValidity('Use an HTTP(S) URL without credentials.');
    $('url').reportValidity();
    return;
  }
  if (!name) return;
  save({links: [...state.links, [name, address]]});
  $('shortcut').close();
  event.target.reset();
};
for (const button of document.querySelectorAll('[data-theme]')) button.onclick = () => save({palette: button.dataset.theme});
browser.storage.onChanged.addListener(render);
document.addEventListener('visibilitychange', () => { if (!document.hidden) tick(); });
setInterval(() => { if (!document.hidden) tick(); }, 1000);
render();
