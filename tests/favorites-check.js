// Run with JavaScriptCore from the repository root. Exercise the real controller
// with delayed requests so races and duplicate clicks are reproducible.
function assert(ok, message) { if (!ok) throw Error(message); }
class Element {
  constructor() { this.children = []; this.dataset = {}; this.attrs = {}; this.textContent = ''; }
  append(...nodes) { for (const node of nodes) { node.parent = this; this.children.push(node); } }
  replaceChildren(...nodes) { this.children = []; this.append(...nodes); }
  setAttribute(k, v) { this.attrs[k] = v; }
  matches(selector) {
    if (selector === '[data-favorite-kind]') return !!this.dataset.favoriteKind;
    if (selector === '[data-favorite-slot]') return !!this.dataset.favoriteSlot;
    return this.className === selector.slice(1);
  }
  querySelectorAll(selector) {
    return this.children.flatMap(n => [...(n.matches(selector) ? [n] : []), ...n.querySelectorAll(selector)]);
  }
  querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
  closest(selector) { return this.matches(selector) ? this : this.parent?.closest(selector); }
}
function deferred() { let resolve, reject; const promise = new Promise((a, b) => { resolve = a; reject = b; }); return {promise, resolve, reject}; }
const root = new Element(), events = {}, requests = [], timers = new Map();
let timerId = 0;
globalThis.document = {
  getElementById: () => ({textContent: JSON.stringify({saved: [], url: '/favorites/set', state_url: '/favorites/state', csrf: 'test-csrf'})}),
  createElement: () => new Element(), querySelectorAll: s => root.querySelectorAll(s),
  addEventListener: (name, fn) => events[name] = fn
};
globalThis.window = {addEventListener: (name, fn) => events[name] = fn};
globalThis.setTimeout = (fn) => { timers.set(++timerId, fn); return timerId; };
globalThis.clearTimeout = id => timers.delete(id);
globalThis.AbortController = class { constructor() { this.signal = {}; } abort() { this.signal.onabort?.(); } };
globalThis.fetch = (url, options) => {
  const wait = deferred(); requests.push({url, options, ...wait});
  options.signal.onabort = () => { const error = Error('aborted'); error.name = 'AbortError'; wait.reject(error); };
  return wait.promise;
};
load('mathsite/static/favorites.js');
const addSlot = () => { const slot = new Element(); root.append(slot); window.QuestionFavorites.mount(slot, 'math', 'P01'); return slot; };
const slot = addSlot(), duplicate = addSlot();
const button = () => slot.querySelector('[data-favorite-kind]');
const duplicateButton = () => duplicate.querySelector('[data-favorite-kind]');
const status = () => slot.querySelector('.favorite-status').textContent;
const click = b => events.click({target: b || button(), preventDefault() {}});
const reply = (request, data, status = 200) => request.resolve({ok: status === 200, status, json: async () => data});
(async () => {
  // A focus request reads old state, then a later click saves before it returns.
  const refresh = events.focus();
  const saving = click();
  assert(button().disabled && duplicateButton().disabled, 'all copies disable while saving');
  assert(button().attrs['aria-pressed'] === 'false', 'unconfirmed save must not look successful');
  await click(duplicateButton());
  assert(requests.length === 2, 'duplicate click does not send another write');
  assert(requests[1].options.headers['X-CSRF-Token'] === 'test-csrf', 'save carries CSRF token');
  reply(requests[1], {saved: true}); await saving;
  assert(button().attrs['aria-pressed'] === 'true' && !button().disabled, 'save updates and unlocks buttons');
  reply(requests[0], {saved: []}); await refresh;
  assert(button().attrs['aria-pressed'] === 'true', 'late refresh cannot overwrite a newer confirmed save');
  assert(duplicateButton().attrs['aria-pressed'] === 'true', 'duplicate controls stay synchronized');

  // Offline failure keeps the existing favorite and permits retry.
  const failed = click(); requests.at(-1).reject(new TypeError('Failed to fetch')); await failed;
  assert(button().attrs['aria-pressed'] === 'true' && !button().disabled, 'offline failure preserves confirmed state');
  assert(status().includes('网络异常'), 'network failure is understandable');
  const retry = click();
  assert(JSON.parse(requests.at(-1).options.body).saved === false, 'retry keeps intended removal');
  reply(requests.at(-1), {saved: false}); await retry;
  assert(button().attrs['aria-pressed'] === 'false', 'successful retry removes favorite');

  const expired = click(); reply(requests.at(-1), {}, 401); await expired;
  assert(status().includes('登录已过期') && !button().disabled, 'expired login is reported without changing state');
  const timeout = click(); for (const callback of [...timers.values()]) callback(); await timeout;
  assert(status().includes('连接超时') && !button().disabled, 'timeout restores a usable button');

  const fresh = events.focus(); reply(requests.at(-1), {saved: ['math:P01']}); await fresh;
  assert(button().attrs['aria-pressed'] === 'true', 'focus loads changes saved on other devices');
  // A video gate changes while its old favorite request is still in flight.
  const oldSave = click();
  window.QuestionFavorites.mount(slot, 'math-gate', 's01:version:g2');
  reply(requests.at(-1), {saved: false}); await oldSave;
  assert(button().dataset.favoriteTarget === 's01:version:g2' && button().attrs['aria-pressed'] === 'false', 'old request cannot alter a different question');
  assert(timers.size === 0, 'all request timers are cleared');
  print('PASS: favorites save/remove, duplicate controls, stale refresh, offline retry, login expiry, timeout and dynamic questions');
})().catch(error => { print(error.stack); quit(1); });
