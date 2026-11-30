(() => {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const NS = 'http://www.w3.org/2000/svg';
  const colors = { green: '#176350', blue: '#375d92', orange: '#ae512d', grid: '#e1e7dd', axis: '#9aa997' };
  const format = (value) => Math.abs(value) < 1e-9 ? '0' : Number(value.toFixed(3)).toString();
  const pair = (values) => `(${values.map(format).join(', ')})`;
  const texMatrix = (rows) => String.raw`\begin{bmatrix}` + rows.map((row) => row.map(format).join('&')).join(String.raw`\\`) + String.raw`\end{bmatrix}`;
  function renderStatus(node, tex, explanation) {
    if (!window.katex) return;
    const formula = document.createElement('span');
    formula.className = 'status-math';
    try {
      window.katex.render(tex, formula, { throwOnError: true, trust: false, output: 'htmlAndMathml' });
      const note = document.createElement('span');
      note.className = 'status-explanation';
      note.textContent = explanation;
      node.replaceChildren(formula, note);
    } catch (error) {
      console.error('Experiment math rendering failed:', error);
    }
  }
  const matrixIds = ['a11', 'a12', 'a21', 'a22'];
  const presets = {
    main: [2, 1, 1, 2], identity: [1, 0, 0, 1], rotation: [0, -1, 1, 0],
    shear: [1, 1, 0, 1], collapse: [1, 2, 1, 2], reflection: [1, 0, 0, -1]
  };

  function element(tag, attrs, parent, text) {
    const node = document.createElementNS(NS, tag);
    Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, String(value)));
    if (text !== undefined) node.textContent = text;
    parent.appendChild(node);
    return node;
  }

  function plane(group, extent) {
    group.replaceChildren();
    const scale = 142 / extent;
    const point = ([x, y]) => [240 + x * scale, 190 - y * scale];
    const step = extent <= 4 ? 1 : extent <= 8 ? 2 : 4;
    const limitX = 205 / scale;
    const limitY = 153 / scale;
    for (let value = -Math.ceil(limitX / step) * step; value <= limitX; value += step) {
      const px = point([value, 0])[0];
      if (px >= 35 && px <= 445) element('line', { x1: px, y1: 37, x2: px, y2: 343, stroke: colors.grid }, group);
    }
    for (let value = -Math.ceil(limitY / step) * step; value <= limitY; value += step) {
      const py = point([0, value])[1];
      if (py >= 37 && py <= 343) element('line', { x1: 35, y1: py, x2: 445, y2: py, stroke: colors.grid }, group);
    }
    element('path', { d: 'M25 190H455M240 25V355', fill: 'none', stroke: colors.axis }, group);
    element('text', { x: 248, y: 206, fill: '#5e7069', 'font-size': 11 }, group, '0');
    element('text', { x: 450, y: 208, fill: '#5e7069', 'font-size': 12 }, group, 'x₁');
    element('text', { x: 248, y: 30, fill: '#5e7069', 'font-size': 12 }, group, 'x₂');
    const tick = point([step, 0]);
    element('text', { x: tick[0], y: 206, fill: '#5e7069', 'font-size': 11, 'text-anchor': 'middle' }, group, format(step));
    element('text', { x: 24, y: 370, fill: '#5e7069', 'font-size': 11 }, group, `每格 ${step} 个单位 · 横纵等比例`);
    return point;
  }

  function segment(group, point, start, end, color, dashed = false, width = 2) {
    const a = point(start), b = point(end);
    return element('line', { x1: a[0], y1: a[1], x2: b[0], y2: b[1], stroke: color,
      'stroke-width': width, ...(dashed ? { 'stroke-dasharray': '5 5' } : {}) }, group);
  }

  function arrow(group, point, start, end, color, width = 2.5) {
    const a = point(start), b = point(end);
    const dx = b[0] - a[0], dy = b[1] - a[1], length = Math.hypot(dx, dy);
    if (length < 0.01) {
      element('circle', { cx: b[0], cy: b[1], r: 3.5, fill: color }, group);
      return;
    }
    segment(group, point, start, end, color, false, width);
    const ux = dx / length, uy = dy / length, size = Math.min(9, length / 2);
    const base = [b[0] - size * ux, b[1] - size * uy];
    element('polygon', { points: `${b.join(',')} ${base[0] - size * .42 * uy},${base[1] + size * .42 * ux} ${base[0] + size * .42 * uy},${base[1] - size * .42 * ux}`, fill: color }, group);
  }

  function label(group, point, location, text, color, offsetY = -12) {
    const [x, y] = point(location);
    const right = x > 330;
    element('text', { x: Math.max(35, Math.min(445, x + (right ? -10 : 10))),
      y: Math.max(19, Math.min(351, y + offsetY)), fill: color, 'font-size': 12,
      'text-anchor': right ? 'end' : 'start', 'paint-order': 'stroke', stroke: '#fffef9', 'stroke-width': 3 }, group, text);
  }

  function readRange(id) {
    const value = Number($(id).value);
    $(`${id}-out`).textContent = format(value);
    return value;
  }

  function updateMatrix() {
    const [a, b, c, d] = matrixIds.map(readRange);
    const x = [readRange('vector-x'), readRange('vector-y')];
    const ax = [a * x[0] + b * x[1], c * x[0] + d * x[1]];
    const col1 = [a, c], col2 = [b, d], sum = [a + b, c + d];
    const extent = Math.max(3, ...[x, ax, col1, col2, sum].flat().map(Math.abs));
    const group = $('matrix-drawing');
    const point = plane(group, extent);
    const points = (vectors) => vectors.map((v) => point(v).join(',')).join(' ');
    element('polygon', { points: points([[0, 0], [1, 0], [1, 1], [0, 1]]), fill: '#e4eadd',
      'fill-opacity': .45, stroke: '#82957d', 'stroke-dasharray': '4 4' }, group);
    element('polygon', { points: points([[0, 0], col1, sum, col2]), fill: '#a8cbb7',
      'fill-opacity': .35, stroke: colors.green, 'stroke-width': 1.5 }, group);
    arrow(group, point, [0, 0], col1, colors.green);
    arrow(group, point, [0, 0], col2, colors.green);
    label(group, point, col1, 'Ae₁', colors.green, 20);
    label(group, point, col2, 'Ae₂', colors.green, -19);
    arrow(group, point, [0, 0], x, colors.blue, 3);
    arrow(group, point, [0, 0], ax, colors.orange, 3);
    label(group, point, x, 'x', colors.blue, 25);
    label(group, point, ax, 'Ax', colors.orange, -10);
    const determinant = a * d - b * c;
    const rank = Math.abs(determinant) > 1e-9 ? 2 : [a, b, c, d].some((v) => Math.abs(v) > 1e-9) ? 1 : 0;
    const meaning = rank === 2 ? `秩为 2，可逆；面积缩放 ${format(Math.abs(determinant))} 倍，${determinant > 0 ? '保持定向' : '翻转定向'}。`
      : rank === 1 ? '秩为 1，不可逆；整个平面被压到一条过原点的直线上，面积为 0。'
        : '秩为 0，不可逆；所有输入都被送到原点。';
    const description = `A = [${format(a)} ${format(b)}; ${format(c)} ${format(d)}]；x = ${pair(x)}；Ax = ${pair(ax)}；det A = ${format(determinant)}。${meaning}`;
    $('matrix-result').textContent = description;
    $('matrix-desc').textContent = description;
    renderStatus($('matrix-result'), String.raw`A=${texMatrix([[a, b], [c, d]])},\quad x=${texMatrix(x.map((v) => [v]))},\quad Ax=${texMatrix(ax.map((v) => [v]))},\quad\det A=${format(determinant)}`, meaning);
  }

  function setPreset(name) {
    const values = presets[name];
    if (!values) return;
    matrixIds.forEach((id, index) => { $(id).value = values[index]; });
    $('matrix-preset').value = name;
    updateMatrix();
  }

  function updateProjection() {
    const b = [readRange('target-x'), readRange('target-y')];
    const t = (2 * b[0] + b[1]) / 5;
    const p = [2 * t, t];
    const r = [b[0] - p[0], b[1] - p[1]];
    const extent = Math.max(3.5, ...[b, p].flat().map(Math.abs));
    const group = $('projection-drawing');
    const point = plane(group, extent);
    segment(group, point, [-extent * 1.3, -extent * .65], [extent * 1.3, extent * .65], colors.green, false, 1.5);
    arrow(group, point, [0, 0], b, colors.blue, 3);
    arrow(group, point, [0, 0], p, colors.green, 3);
    segment(group, point, p, b, colors.orange, true, 2.5);
    const residual = Math.hypot(...r);
    if (residual > 1e-9) {
      const corner = point(p);
      const bu = point([p[0] + 2 / Math.sqrt(5), p[1] + 1 / Math.sqrt(5)]);
      const br = point([p[0] + r[0] / residual, p[1] + r[1] / residual]);
      const normalize = (end) => {
        const dx = end[0] - corner[0], dy = end[1] - corner[1], length = Math.hypot(dx, dy);
        return [dx / length * 10, dy / length * 10];
      };
      const u = normalize(bu), v = normalize(br);
      element('path', { d: `M${corner[0] + u[0]} ${corner[1] + u[1]}l${v[0]} ${v[1]}l${-u[0]} ${-u[1]}`,
        fill: 'none', stroke: colors.orange, 'stroke-width': 1.3 }, group);
    }
    label(group, point, b, 'b', colors.blue, -12);
    label(group, point, p, 'p', colors.green, 22);
    label(group, point, [extent, extent / 2], 'span{(2,1)}', colors.green, -15);
    const description = `b=${pair(b)}；t=${format(t)}；p=${pair(p)}；r=${pair(r)}；uᵀr=${format(2 * r[0] + r[1])}；误差长度 ‖r‖≈${format(residual)}。${residual < 1e-9 ? '目标就在直线上，误差为零。' : '残差与直线正交，p 是唯一的最近点。'}`;
    $('projection-result').textContent = description;
    $('projection-desc').textContent = description;
    renderStatus($('projection-result'), String.raw`t=${format(t)},\quad p=${texMatrix(p.map((v) => [v]))},\quad r=${texMatrix(r.map((v) => [v]))},\quad u^{\mathsf T}r=0,\quad\lVert r\rVert\approx${format(residual)}`, residual < 1e-9 ? '目标就在直线上，误差为零。' : '残差与直线正交，p 是唯一的最近点。');
  }

  matrixIds.forEach((id) => $(id).addEventListener('input', () => {
    $('matrix-preset').value = 'custom';
    updateMatrix();
  }));
  ['vector-x', 'vector-y'].forEach((id) => $(id).addEventListener('input', updateMatrix));
  $('matrix-preset').addEventListener('change', (event) => setPreset(event.target.value));
  $('matrix-reset').addEventListener('click', () => {
    $('vector-x').value = 1;
    $('vector-y').value = 2;
    setPreset('main');
  });
  ['target-x', 'target-y'].forEach((id) => $(id).addEventListener('input', updateProjection));
  $('projection-reset').addEventListener('click', () => {
    $('target-x').value = 1;
    $('target-y').value = 2;
    updateProjection();
  });
  updateMatrix();
  updateProjection();
  document.querySelectorAll('.lab-controls').forEach((node) => { node.hidden = false; });

  const navLinks = [...document.querySelectorAll('.sidebar nav a')];
  const sections = navLinks.map((link) => document.querySelector(link.getAttribute('href')));
  let scrollPending = false;
  function updateReading() {
    const scrollMax = document.documentElement.scrollHeight - window.innerHeight;
    document.querySelector('.reading-progress').style.width = `${scrollMax > 0 ? Math.min(100, Math.max(0, window.scrollY / scrollMax * 100)) : 0}%`;
    let current = sections[0];
    sections.forEach((section) => { if (section.getBoundingClientRect().top <= 140) current = section; });
    navLinks.forEach((link) => {
      if (link.getAttribute('href') === `#${current.id}`) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    });
    scrollPending = false;
  }
  function scheduleReading() {
    if (!scrollPending) { scrollPending = true; requestAnimationFrame(updateReading); }
  }
  window.addEventListener('scroll', scheduleReading, { passive: true });
  window.addEventListener('resize', scheduleReading);
  document.querySelectorAll('details').forEach((node) => node.addEventListener('toggle', scheduleReading));
  updateReading();

  let closedForPrint = [];
  window.addEventListener('beforeprint', () => {
    closedForPrint = [...new Set([...closedForPrint, ...document.querySelectorAll('details:not([open])')])];
    closedForPrint.forEach((node) => { node.open = true; });
  });
  window.addEventListener('afterprint', () => {
    closedForPrint.forEach((node) => { node.open = false; });
    closedForPrint = [];
  });
  $('print-page').hidden = false;
  $('print-page').addEventListener('click', () => window.print());
})();
