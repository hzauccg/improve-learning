/* Small local diagrams. They illustrate the derivation; they do not grade students. */
(function (root) {
  'use strict';
  function position(x, y) {
    if (x === 0 && y === 0) return '原点';
    if (x === 0) return 'y 轴' + (y > 0 ? '正' : '负') + '半轴';
    if (y === 0) return 'x 轴' + (x > 0 ? '正' : '负') + '半轴';
    return '第' + (x > 0 ? (y > 0 ? '一' : '四') : (y > 0 ? '二' : '三')) + '象限';
  }
  function translate(x, y, dx, dy) { return [x + dx, y + dy]; }
  root.MathChapterLab = {position: position, translate: translate};
  if (typeof document === 'undefined') return;
  document.querySelectorAll('[data-math-lab]').forEach(function (lab) {
    const pick = (selector) => lab.querySelector(selector);
    const value = (name) => Number(pick('[data-value="' + name + '"]').value);
    const label = (name, text) => { pick('[data-label="' + name + '"]').textContent = text; };
    function update() {
      if (lab.dataset.mathLab === 'roots') {
        const a = value('area'), r = Math.sqrt(a), exact = Number.isInteger(r);
        const shown = exact ? String(r) : r.toFixed(3);
        const square = pick('[data-shape="square"]');
        square.setAttribute('width', r * 28); square.setAttribute('height', r * 28);
        pick('[data-point="positive"]').setAttribute('cx', 320 + 45 * r);
        pick('[data-point="negative"]').setAttribute('cx', 320 - 45 * r);
        label('area', '面积 a=' + a); label('side', '边长 √a' + (exact ? '=' : '≈') + shown);
        pick('[data-result]').textContent = a === 0 ? '面积为 0，图形退化；0 的平方根只有 0。' :
          '方程 x²=' + a + ' 有两个解：−√' + a + ' 与 √' + a + '；算术平方根是 √' + a + (exact ? '=' : '≈') + shown + '。';
      } else {
        const x = value('x'), y = value('y'), dx = value('dx'), dy = value('dy');
        const moved = translate(x, y, dx, dy);
        ['x','y','dx','dy'].forEach(k => { pick('[data-output="' + k + '"]').textContent = value(k); });
        [['original',x,y],['translated',moved[0],moved[1]]].forEach(function (entry) {
          const [name, px, py] = entry, cx = 280 + px * 28, cy = 280 - py * 28;
          pick('[data-shape="' + name + '"]').setAttribute('d', 'M'+cx+' '+cy+'L'+(cx+28)+' '+cy+'L'+cx+' '+(cy-28)+'Z');
          const dot = pick('[data-point="' + name + '"]'); dot.setAttribute('cx',cx); dot.setAttribute('cy',cy);
          const text = pick('[data-label="' + name + '"]'); text.setAttribute('x',cx-18); text.setAttribute('y',cy-10);
        });
        pick('[data-result]').textContent = 'P('+x+','+y+') 位于'+position(x,y)+'，到 x 轴距离为 '+Math.abs(y)+'，到 y 轴距离为 '+Math.abs(x)+'。平移 ('+dx+','+dy+') 后为 P′('+moved.join(',')+')，位于'+position(moved[0],moved[1])+'。';
      }
    }
    lab.addEventListener('input', update); update();
  });
})(typeof window === 'undefined' ? globalThis : window);
