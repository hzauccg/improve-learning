(() => {
  'use strict';
  const config = document.getElementById('favorites-config');
  if (!config) return;
  const cfg = JSON.parse(config.textContent), saved = new Set(cfg.saved), pending = new Set();
  const key = (kind, target) => kind + ':' + target;
  let refreshing = false, revision = 0;

  function sync(kind, target, on) {
    const id = key(kind, target);
    on ? saved.add(id) : saved.delete(id);
    for (const b of document.querySelectorAll('[data-favorite-kind]')) {
      if (b.dataset.favoriteKind !== kind || b.dataset.favoriteTarget !== target) continue;
      b.setAttribute('aria-pressed', String(on));
      b.textContent = on ? '★ 已收藏' : '☆ 收藏题目';
      b.title = on ? '再次点击取消收藏' : '收藏这道题';
      b.disabled = pending.has(id);
    }
  }

  function mount(container, kind, target) {
    if (!container) return;
    const old = container.querySelector('[data-favorite-kind]');
    if (old?.dataset.favoriteKind === kind && old.dataset.favoriteTarget === target) return;
    const wrap = document.createElement('span'), b = document.createElement('button');
    wrap.className = 'favorite-control';
    b.type = 'button';
    b.className = 'favorite-button';
    b.dataset.favoriteKind = kind;
    b.dataset.favoriteTarget = target;
    const status = document.createElement('span');
    status.className = 'favorite-status';
    status.setAttribute('role', 'status');
    wrap.append(b, status);
    container.replaceChildren(wrap);
    sync(kind, target, saved.has(key(kind, target)));
  }
  window.QuestionFavorites = {mount};

  async function refresh() {
    if (refreshing || pending.size) return;
    refreshing = true;
    // A focus request can finish after a newer save has already completed.
    const startedAt = revision;
    const controller = new AbortController(), timer = setTimeout(() => controller.abort(), 15000);
    try {
      const r = await fetch(cfg.state_url, {cache: 'no-store', headers: {'Accept': 'application/json'}, signal: controller.signal});
      if (!r.ok || r.redirected) return;
      const data = await r.json();
      if (pending.size || revision !== startedAt || !Array.isArray(data.saved)) return;
      saved.clear();
      data.saved.forEach(k => saved.add(k));
      for (const b of document.querySelectorAll('[data-favorite-kind]')) {
        sync(b.dataset.favoriteKind, b.dataset.favoriteTarget, saved.has(key(b.dataset.favoriteKind, b.dataset.favoriteTarget)));
      }
    } catch (_) {
      // Keep the last confirmed state when offline.
    } finally {
      clearTimeout(timer);
      refreshing = false;
    }
  }
  window.addEventListener('pageshow', e => { if (e.persisted) refresh(); });
  window.addEventListener('focus', refresh);

  for (const slot of document.querySelectorAll('[data-favorite-slot]')) {
    mount(slot, slot.dataset.favoriteSlot, slot.dataset.favoriteKey);
  }
  document.addEventListener('click', async e => {
    const b = e.target.closest('[data-favorite-kind]');
    if (!b) return;
    e.preventDefault();
    const kind = b.dataset.favoriteKind, target = b.dataset.favoriteTarget, id = key(kind, target);
    if (pending.has(id)) return;
    const desired = !saved.has(id), status = b.closest('.favorite-control').querySelector('.favorite-status');
    revision++;
    pending.add(id);
    sync(kind, target, !desired);
    status.textContent = '正在保存…';
    const controller = new AbortController(), timer = setTimeout(() => controller.abort(), 15000);
    try {
      const response = await fetch(cfg.url, {
        method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': cfg.csrf},
        body: JSON.stringify({kind, target, saved: desired}), signal: controller.signal
      });
      if (response.redirected || response.status === 401) throw Error('登录已过期，请重新登录后重试。');
      if (response.status === 400) throw Error('页面已过期，请刷新后重试。');
      if (response.status >= 500) throw Error('服务暂时不可用，请稍后重试。');
      const data = await response.json();
      if (!response.ok) throw Error(data.error || '保存失败，请重试。');
      if (typeof data.saved !== 'boolean') throw Error('保存结果未能确认，请刷新后重试。');
      sync(kind, target, data.saved);
      status.textContent = data.saved ? '已保存到我的收藏。' : '已取消收藏。';
    } catch (error) {
      status.textContent = error.name === 'AbortError' ? '连接超时，请重试。' :
        error instanceof TypeError ? '网络异常，请联网后重试。' : error.message || '保存失败，请重试。';
    } finally {
      clearTimeout(timer);
      pending.delete(id);
      sync(kind, target, saved.has(id));
    }
  });
})();
