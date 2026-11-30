(() => {
  'use strict';
  const data = JSON.parse(document.getElementById('knowledgeData').textContent);
  const nodes = data.nodes;
  const byId = new Map(nodes.map(node => [node.id, node]));
  const $ = id => document.getElementById(id);
  const idFor = id => `k-${id.replace(/\./g, '-')}`;
  const cards = new Map(nodes.map(node => [node.id, $(idFor(node.id))]));
  const key = 'junior-math-atlas-progress-v1';
  let mastered = new Set();
  let activeGoal = null;
  let onlyRoute = false;
  let toastTimer;
  try {
    const saved = JSON.parse(localStorage.getItem(key) || '[]');
    if (Array.isArray(saved)) mastered = new Set(saved.filter(id => byId.has(id)));
  } catch (_) {
    $('storage-notice').textContent = '当前环境不支持保存，将仅记录本次进度。';
  }
  const normalize = text => text.normalize('NFKC').toLowerCase();
  const searchText = new Map(nodes.map(node => [node.id, normalize([
    node.title, node.topic, node.domain, node.grade, node.section, node.page ? `p.${node.page}` : '',
    (data.chapters.find(chapter => chapter.id === node.chapter) || {}).title || ''
  ].join(' '))]));
  function notify(text) {
    $('notice').textContent = text;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { $('notice').textContent = ''; }, 3500);
  }
  function updateProgress() {
    $('progress-text').textContent = `${mastered.size} / ${nodes.length}`;
    $('progress').value = mastered.size;
    $('progress').textContent = String(mastered.size);
    cards.forEach((card, id) => {
      const done = mastered.has(id);
      card.classList.toggle('is-mastered', done);
      card.querySelector('.mastered').checked = done;
      card.querySelector('.done-mark').hidden = !done;
    });
  }
  function routeSet() {
    return activeGoal ? new Set([...byId.get(activeGoal).ancestors, activeGoal]) : new Set();
  }
  function filter() {
    const terms = normalize($('search').value.trim()).split(/\s+/).filter(Boolean);
    const route = onlyRoute ? routeSet() : null;
    let visible = 0;
    nodes.forEach(node => {
      const status = $('status').value;
      const matches = terms.every(term => searchText.get(node.id).includes(term)) &&
        (!$('domain').value || node.domain === $('domain').value) &&
        (!$('grade').value || node.grade === $('grade').value) &&
        (!$('kind').value || node.kind === $('kind').value) &&
        (!route || route.has(node.id)) &&
        (!status || (status === 'done' && mastered.has(node.id)) ||
          (status === 'pending' && !mastered.has(node.id)) ||
          (status === 'ready' && !mastered.has(node.id) && node.direct.every(id => mastered.has(id))));
      cards.get(node.id).hidden = !matches;
      if (matches) visible++;
    });
    $('list-title').textContent = onlyRoute ? '目标路径中的知识点' : `全部 ${nodes.length} 个知识点`;
    const orderLabel = {book: '按原书章节', frequency: '按分值占比', dependency: '按依赖顺序'}[$('sort').value];
    $('list-count').textContent = `${visible} / ${nodes.length} 项 · ${orderLabel}${onlyRoute ? ' · 已限定目标路径' : ''}`;
    $('empty').hidden = visible !== 0;
  }
  function clearFilters() {
    ['search', 'domain', 'grade', 'kind', 'status'].forEach(id => { $(id).value = ''; });
    onlyRoute = false;
  }
  function sortCards() {
    const list = [...nodes];
    if ($('sort').value === 'book') list.sort((a, b) => a.chapter - b.chapter || a.page - b.page || a.sourceOrder - b.sourceOrder);
    if ($('sort').value === 'frequency') list.sort((a, b) => (b.exam?.primaryScore || 0) - (a.exam?.primaryScore || 0) || a.order - b.order);
    const fragment = document.createDocumentFragment();
    list.forEach(node => fragment.append(cards.get(node.id)));
    $('cards').append(fragment);
    filter();
  }
  function nodeLink(node) {
    const link = document.createElement('a');
    link.href = `#${idFor(node.id)}`;
    link.className = 'node-link';
    link.dataset.node = node.id;
    link.append(document.createTextNode(node.title));
    const small = document.createElement('small');
    small.textContent = `#${node.order}`;
    link.append(small);
    return link;
  }
  function renderRoute() {
    if (!activeGoal) return;
    const goal = byId.get(activeGoal);
    const path = routeSet();
    const routeNodes = nodes.filter(node => path.has(node.id));
    const unfinished = routeNodes.filter(node => !mastered.has(node.id)).length;
    $('route-title').textContent = `学习目标：${goal.title}`;
    $('route-summary').textContent = `共 ${routeNodes.length} 项（含目标），尚未标记掌握 ${unfinished} 项。下面按先修依赖排列；绿色标记表示已掌握，深绿色表示目标。各分支可并行，顺序不表示相邻两项之间一定存在直接依赖。`;
    const fragment = document.createDocumentFragment();
    routeNodes.forEach(node => {
      const li = document.createElement('li');
      li.classList.toggle('done', mastered.has(node.id));
      li.classList.toggle('goal', node.id === activeGoal);
      const link = nodeLink(node);
      if (mastered.has(node.id)) link.setAttribute('aria-label', `${node.title}，已掌握`);
      if (node.id === activeGoal) link.setAttribute('aria-current', 'step');
      li.append(link);
      fragment.append(li);
    });
    $('route-list').replaceChildren(fragment);
    $('route-panel').hidden = false;
  }
  function openNode(id, announce = true) {
    const card = cards.get(id);
    if (!card) return;
    if (card.hidden) {
      clearFilters();
      filter();
      if (announce) notify('已清除筛选，显示所选知识点。');
    }
    card.querySelector('details').open = true;
    card.scrollIntoView({block: 'start', behavior: 'auto'});
    card.querySelector('summary').focus({preventScroll: true});
  }
  function followHash() {
    const hash = decodeURIComponent(location.hash.slice(1));
    const target = document.getElementById(hash);
    if (!target) return;
    if (target.classList.contains('knowledge')) openNode(target.dataset.id, false);
    if (target.classList.contains('chapter-guide')) {
      target.open = true;
      target.scrollIntoView({block: 'start'});
    }
  }
  document.addEventListener('click', event => {
    const goalButton = event.target.closest('[data-goal]');
    if (goalButton) {
      activeGoal = goalButton.dataset.goal;
      renderRoute();
      if (onlyRoute) filter();
      $('route-panel').scrollIntoView({block: 'start'});
      $('route-panel').focus({preventScroll: true});
      return;
    }
    const link = event.target.closest('a[data-node]');
    if (link && !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) {
      event.preventDefault();
      const id = link.dataset.node;
      openNode(id);
      if (location.hash !== `#${idFor(id)}`) location.hash = idFor(id);
    }
    const chapterLink = event.target.closest('a[href^="#chapter-"]');
    if (chapterLink) {
      const chapter = document.getElementById(chapterLink.hash.slice(1));
      if (chapter) chapter.open = true;
    }
  });
  document.addEventListener('change', event => {
    if (!event.target.matches('.mastered')) return;
    const id = event.target.dataset.id;
    if (event.target.checked) mastered.add(id); else mastered.delete(id);
    try { localStorage.setItem(key, JSON.stringify([...mastered])); }
    catch (_) { $('storage-notice').textContent = '无法持久保存，将仅记录本次进度。'; }
    updateProgress();
    renderRoute();
    filter();
  });
  $('search').addEventListener('input', filter);
  ['domain', 'grade', 'kind', 'status'].forEach(id => $(id).addEventListener('change', filter));
  $('sort').addEventListener('change', sortCards);
  $('reset-filters').addEventListener('click', () => { clearFilters(); filter(); });
  $('route-only').addEventListener('click', () => {
    clearFilters();
    onlyRoute = true;
    $('sort').value = 'dependency';
    sortCards();
    $('knowledge-list').scrollIntoView({block: 'start'});
  });
  $('route-all').addEventListener('click', () => { clearFilters(); filter(); });
  $('close-route').addEventListener('click', () => {
    $('route-panel').hidden = true;
    onlyRoute = false;
    activeGoal = null;
    filter();
    $('search').focus();
  });
  $('expand-guides').addEventListener('click', () => {
    const guides = [...document.querySelectorAll('.chapter-guide')];
    const open = guides.some(guide => !guide.open);
    guides.forEach(guide => { guide.open = open; });
    $('expand-guides').textContent = open ? '收起全部导学' : '展开全部导学';
  });
  // Explicitly open visible cards while printing, then restore their reading state.
  let printState = null;
  window.addEventListener('beforeprint', () => {
    if (printState) return;
    printState = new Map();
    cards.forEach(card => {
      const details = card.querySelector('details');
      printState.set(details, details.open);
      if (!card.hidden) details.open = true;
    });
  });
  window.addEventListener('afterprint', () => {
    if (printState) printState.forEach((open, details) => { details.open = open; });
    printState = null;
  });
  $('print').addEventListener('click', () => window.print());
  window.addEventListener('hashchange', followHash);
  updateProgress();
  filter();
  followHash();
})();
