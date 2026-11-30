(() => {
  'use strict';
  const G = window.GeometryLesson;
  const root = document.getElementById('geometry-lab');
  if (!G || !root) return;
  const $ = (id) => document.getElementById(id);
  const raw = String.raw;
  const c = { blue: '#65cfff', green: '#8ce7c5', gold: '#ffcd75', pink: '#ee91bc', white: '#e5effb', dim: '#7088a5', grid: '#253c58' };
  const state = { scene: 'combination', t: 0, x: 1, y: 2, rank: 2, yaw: -.65, pitch: .55, zoom: 1, playing: false, speed: 1, frame: 0, lastTime: 0, lastStep: -1 };
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const definitions = {
    combination: {
      label: '线性组合', chapter: 'vectors', dimension: 2,
      steps: ['选两个方向', '缩放第一个向量', '第二个首尾相接', '读出总位移'],
      text: ['蓝色 u 与绿色 v 是两种基本移动。先看它们各自的方向，再预测按指定系数组合后的终点。', '系数 x₁ 决定 u 的长度和正负方向。虚线保留原向量，实线表示缩放后的作用。', '将 x₂v 的起点移到 x₁u 的终点。平移箭头不会改变它代表的位移。', '金色箭头连接原点与最终终点。这就是 Ax：矩阵的两列按 x₁、x₂ 加权相加。'],
      prompt: '先预测：把 x₂ 改成负数，终点会往哪边走？',
      note: '两列固定为 u=(2,1)、v=(1,2)。改变系数后可重新播放，观察每项如何贡献输出。',
      legend: [['blue', 'u / x₁u'], ['green', 'v / x₂v'], ['gold', '合向量 Ax']]
    },
    transform: {
      label: '矩阵变换', chapter: 'matrices', dimension: 2,
      steps: ['从标准基出发', '观察两列的去向', '整张网格一起变化', '读出面积与输出'],
      text: ['标准基 e₁、e₂ 撑起单位正方形。矩阵的两列将决定它们的终点。', '蓝色与绿色箭头分别朝 (2,1)、(1,2) 移动。只确定这两个输出，就确定了所有点的输出。', '平行线仍然平行，原点保持不动。金色向量始终是两个变换后基向量的线性组合。', '在动画终点，单位正方形的面积从 1 变成 3。整个过程中两列不共线，变换仍覆盖整个平面，可以逆向还原。'],
      prompt: '预测：只知道两列的去向，为什么就能画出整个变换？',
      note: '动画展示 Aₜ=(1−t)I+tA 的连续过渡；它不是对同一个向量反复乘 A。',
      legend: [['blue', 'Aₜe₁'], ['green', 'Aₜe₂'], ['gold', 'Aₜ(1,1)'], ['dim', '原始网格']]
    },
    elimination: {
      label: '消元演算', chapter: 'systems', dimension: 2,
      steps: ['两条直线相交', '第二行乘以 2', '第二行减第一行', '消去第一行的 x₂'],
      text: ['每个方程是一条直线；交点同时满足两个方程。金色点 (1,2) 是我们要找的解。', '把整个第二个等式乘以 2，得到同一条直线。系数变了，几何约束没有变。', 'R₂←R₂−R₁ 让绿色直线逐渐转成水平线。它始终经过同一交点，终点给出 3x₂=6。', 'R₁←R₁−R₂/3 逐渐消去第一行的 x₂，使蓝线成为竖直线。到达终点后读出 2x₁=2、3x₂=6，即 x=(1,2)。'],
      prompt: '看住交点：为什么直线转动时，两个方程的共同解不变？',
      note: '每一帧都对应可逆的行操作。行操作必须同时作用于系数和右端常数。',
      legend: [['blue', '第一行方程'], ['green', '第二行方程'], ['gold', '共同解 (1,2)']]
    },
    eigen: {
      label: '特征方向', chapter: 'eigen', dimension: 2,
      steps: ['比较三种方向', '作用同一个矩阵', '找没有偏离的直线', '将一般向量拆开'],
      text: ['蓝色 p₁=(1,1)、绿色 p₂=(1,−1) 是候选方向；金色 w=(1,0) 用来对比。', '同一个 Aₜ 作用于三个向量。蓝色向量只伸长，绿色向量保持不变，金色向量开始转向。', '蓝、绿箭头始终落在各自的虚线上。这些直线在变换下保持不变，就是特征方向。', 'A 的特征值分别为 3、1；而 Aw=(2,1) 不与 w 平行。将 w 拆成两个特征方向，就可分开计算各自的伸缩。'],
      prompt: '先猜：所有向量都会伸缩，但哪些向量不会偏离原来的直线？',
      note: '动画用 Aₜ=(1−t)I+tA 过渡，终点才是 A，其特征值为 3、1。负特征值还会翻转方向；特征向量必须非零。',
      legend: [['blue', 'p₁：特征方向'], ['green', 'p₂：特征方向'], ['gold', 'w：一般方向']]
    },
    projection: {
      label: '三维投影', chapter: 'orthogonality', dimension: 3,
      steps: ['目标不在平面内', '沿法线寻找落点', '分开投影与残差', '用正交条件验证'],
      text: ['蓝色目标 b=(2,1,2) 不在 z=0 平面内。这个平面代表所有允许的输出。', '小圆点沿垂直方向下降，帮助你定位落点。拖动空间，从侧面观察它与平面的关系。', '绿色 p=(2,1,0) 在平面内；粉色 r=b−p=(0,0,2) 垂直于平面。两部分相加还原 b。', 'r 与平面基向量 e₁、e₂ 的点积都为 0。对任意平面内 q，‖b−q‖²=‖r‖²+‖p−q‖²，所以 p 最近。'],
      prompt: '转动视角：最短误差是斜着走，还是沿垂直于平面的方向？',
      note: '移动圆点只是辅助定位，不是平面内的候选解。最终投影误差 ‖b−p‖=2，不是零。',
      legend: [['blue', '目标 b'], ['green', '投影 p / 输出平面'], ['pink', '残差 r']]
    },
    rank: {
      label: '秩与降维', chapter: 'rank', dimension: 3,
      steps: ['三个独立方向', '压缩指定方向', '接近退化的极限', '数剩下的维数'],
      text: ['单位立方体的三条边对应 e₁、e₂、e₃。当前三条独立方向撑起三维体积。', '变换只缩短指定坐标方向，保留其他方向。旋转视角，区分图上重叠与真正的空间压缩。', '只要被压缩方向的系数还不为零，数学上的秩仍是 3；看起来很薄，不代表已经降维。', '到达终点，指定方向被精确送到零。数一数还剩几个独立方向：面是秩 2，线是秩 1，原点是秩 0。'],
      prompt: '先预测：立方体被压成平面后，哪些不同输入会落到同一个输出？',
      note: '“目标秩”指动画终点。t<1 时三个对角元素仍非零，秩仍为 3；只有 t=1 才真正丢失方向。',
      legend: [['blue', '第一列'], ['green', '第二列'], ['pink', '第三列'], ['gold', '变换后的立方体']]
    },
    svd: {
      label: 'SVD 分解', chapter: 'svd', dimension: 2,
      steps: ['单位圆与输入', 'Vᵀ：转动输入轴', 'Σ：分方向伸缩', 'U：转到输出方向'],
      text: ['单位圆装着各个方向的单位向量。追踪蓝、绿两条半径，看看分解如何作用于每个方向。', '先旋转 −45°，即作用 Vᵀ。圆看起来没变，但带颜色的半径确实变了方向。', '沿当前横轴逐渐放大到 3 倍，纵轴保持不变。单位圆变成半轴为 3、1 的椭圆。', '最后旋转 +45°。这一步的终点，总作用恰好是 A=[2 1;1 2]，与直接乘 A 相同；椭圆长短轴对应奇异值。'],
      prompt: '为什么第一步圆的轮廓没有变化，却不能说“没有发生变换”？',
      note: '这里 U=V=旋转 45° 的矩阵，Σ=diag(3,1)。三段按 Vᵀ、Σ、U 的顺序作用。',
      legend: [['blue', '原 e₁ 的去向'], ['green', '原 e₂ 的去向'], ['gold', '单位圆的像']]
    }
  };
  const svg = $('geometry-canvas');
  const NS = 'http://www.w3.org/2000/svg';
  let shapes = [], labels = [], point;
  function node(tag, attrs, parent, text) {
    const el = document.createElementNS(NS, tag);
    Object.entries(attrs).forEach(([key, value]) => el.setAttribute(key, String(value)));
    if (text !== undefined) el.textContent = text;
    parent.appendChild(el); return el;
  }
  function project(v) {
    if (definitions[state.scene].dimension === 3) {
      const p = G.camera(v, state.yaw, state.pitch);
      const unit = state.scene === 'rank' ? 145 : 85;
      return [370 + p[0] * unit * state.zoom, 325 + p[1] * unit * state.zoom, p[2]];
    }
    const extent = state.scene === 'combination' ? Math.max(4, Math.abs(2 * state.x + state.y) + 1, Math.abs(state.x + 2 * state.y) + 1) : 4.1;
    const s = 190 / extent * state.zoom;
    return [390 + v[0] * s, 270 - v[1] * s, 0];
  }
  function line(a, b, color, width = 1.5, dashed = false, opacity = 1) {
    const p = point(a), q = point(b);
    shapes.push({ depth: (p[2] + q[2]) / 2, draw(parent) { node('line', { x1: p[0], y1: p[1], x2: q[0], y2: q[1], stroke: color, 'stroke-width': width, opacity, ...(dashed ? { 'stroke-dasharray': '6 5' } : {}) }, parent); } });
  }
  function polygon(vertices, color, opacity = .13) {
    const projected = vertices.map(point);
    shapes.push({ depth: projected.reduce((s, v) => s + v[2], 0) / vertices.length, draw(parent) { node('polygon', { points: projected.map(p => `${p[0]},${p[1]}`).join(' '), fill: color, 'fill-opacity': opacity, stroke: color, 'stroke-opacity': .45, 'stroke-width': 1 }, parent); } });
  }
  function text(v, label, color, dy = -12) { const p = point(v); labels.push({ p, label, color, dy }); }
  function arrow(a, b, color, label, dy = -13) {
    const p = point(a), q = point(b);
    line(a, b, color, 3);
    const dx = q[0] - p[0], dy2 = q[1] - p[1], len = Math.hypot(dx, dy2);
    shapes.push({ depth: q[2], draw(parent) {
      if (len < 1) { node('circle', { cx: q[0], cy: q[1], r: 4, fill: color }, parent); return; }
      const size = Math.min(11, len / 2), ux = dx / len, uy = dy2 / len;
      node('polygon', { points: `${q[0]},${q[1]} ${q[0] - size * ux - size * .4 * uy},${q[1] - size * uy + size * .4 * ux} ${q[0] - size * ux + size * .4 * uy},${q[1] - size * uy - size * .4 * ux}`, fill: color }, parent);
    } });
    if (label) text(b, label, color, dy);
  }
  function dot(v, color, radius = 5) { const p = point(v); shapes.push({ depth: p[2] + .02, draw(parent) { node('circle', { cx: p[0], cy: p[1], r: radius, fill: color, stroke: '#0b1525', 'stroke-width': 2 }, parent); } }); }
  function grid2(map = v => v, bright = false) {
    for (let k = -4; k <= 4; k++) {
      line(map([k, -4]), map([k, 4]), bright ? '#3e6c96' : c.grid, k === 0 ? 1.4 : .8, false, bright ? .75 : .8);
      line(map([-4, k]), map([4, k]), bright ? '#3e6c96' : c.grid, k === 0 ? 1.4 : .8, false, bright ? .75 : .8);
    }
  }
  function axes2() { text([3.9, 0], 'x₁', c.dim, 20); text([0, 3.9], 'x₂', c.dim); text([0, 0], '0', c.dim, 18); text([1, 0], '1', c.dim, 18); text([0, 1], '1', c.dim); }
  function axes3() {
    for (let k = -2; k <= 3; k++) { line([k, -2, 0], [k, 3, 0], c.grid, .8); line([-2, k, 0], [3, k, 0], c.grid, .8); }
    arrow([0, 0, 0], [3, 0, 0], '#57718f', 'x₁'); arrow([0, 0, 0], [0, 3, 0], '#57718f', 'x₂'); arrow([0, 0, 0], [0, 0, 3], '#57718f', 'x₃');
    text([0, 0, 0], '0', c.dim, 20);
  }
  function drawCombination() {
    grid2(); axes2(); const u = [2, 1], v = [1, 2], a = G.scale(u, state.x), b = G.scale(v, state.y), sum = G.add(a, b);
    line([0, 0], u, c.blue, 2, true); line([0, 0], v, c.green, 2, true);
    const first = G.mix(u, a, G.phase(state.t, 0));
    arrow([0, 0], first, c.blue, state.t < 1 / 3 ? 'u → x₁u' : 'x₁u', 24);
    if (state.t < 1 / 3) arrow([0, 0], v, c.green, 'v');
    else {
      const from = G.scale(a, G.phase(state.t, 1));
      const second = G.mix(v, b, G.phase(state.t, 1));
      arrow(from, G.add(from, second), c.green, 'x₂v', -18);
      if (state.t >= 2 / 3) { line([0, 0], b, c.green, 1.5, true, .6); arrow([0, 0], G.scale(sum, G.phase(state.t, 2)), c.gold, 'Ax', 24); }
    }
  }
  function drawTransform() {
    grid2(); const a = G.transform(state.t), map = v => G.apply(a, v); grid2(map, true); axes2();
    polygon([[0, 0], [1, 0], [1, 1], [0, 1]].map(map), c.blue, .16);
    arrow([0, 0], map([1, 0]), c.blue, 'Aₜe₁', 24); arrow([0, 0], map([0, 1]), c.green, 'Aₜe₂');
    arrow([0, 0], map([1, 1]), c.gold, 'Aₜ(1,1)', -18);
  }
  function drawElimination() {
    grid2(); axes2(); const rows = G.elimination(state.t);
    rows.forEach(([a, b, d], i) => {
      const n = a * a + b * b, foot = [a * d / n, b * d / n], dir = [-b / Math.sqrt(n), a / Math.sqrt(n)];
      line(G.add(foot, G.scale(dir, -9)), G.add(foot, G.scale(dir, 9)), i ? c.green : c.blue, 2.8);
    });
    dot([1, 2], c.gold, 7); text([1, 2], '(1, 2) 始终不动', c.gold, -18);
  }
  function drawEigen() {
    grid2(); axes2(); const a = G.transform(state.t);
    line([-4, -4], [4, 4], c.blue, 1.2, true, .7); line([-4, 4], [4, -4], c.green, 1.2, true, .7);
    arrow([0, 0], G.apply(a, [1, 1]), c.blue, 'Aₜp₁', -16); arrow([0, 0], G.apply(a, [1, -1]), c.green, 'Aₜp₂', 25);
    line([0, 0], [1, 0], c.gold, 2, true); arrow([0, 0], G.apply(a, [1, 0]), c.gold, 'Aₜw', 24);
    if(state.t>2/3){const part=G.scale(G.apply(a,[1,1]),.5);line([0,0],part,c.blue,3,true);line(part,G.apply(a,[1,0]),c.green,3,true);dot(part,c.white,4);}
  }
  function drawProjection() {
    axes3(); const { b, p, moving } = G.projection(state.t);
    polygon([[-1, -1, 0], [3, -1, 0], [3, 3, 0], [-1, 3, 0]], c.green, .12);
    arrow([0, 0, 0], b, c.blue, 'b = (2,1,2)', -16);
    line(p, b, c.pink, 1.6, true); dot(moving, c.gold, 5);
    if (state.t > 0) arrow([0, 0, 0], p, c.green, 'p = (2,1,0)', 24);
    if (state.t > 1 / 3) {
      arrow(p, b, c.pink, 'r = b − p', 24);
      line([2.2, 1, 0], [2.2, 1, .2], c.white); line([2.2, 1, .2], [2, 1, .2], c.white);
    }
    text([-1, 2.7, 0], '允许的输出：z = 0', c.green, 20);
  }
  function drawRank() {
    axes3(); const scales = G.rankScale(state.t, state.rank), map = v => v.map((x, i) => x * scales[i]);
    const vertices = [[0,0,0],[1,0,0],[1,1,0],[0,1,0],[0,0,1],[1,0,1],[1,1,1],[0,1,1]];
    const edges = [[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,7],[7,4],[0,4],[1,5],[2,6],[3,7]];
    edges.forEach(([a,b]) => line(vertices[a], vertices[b], c.dim, 1, true, .5));
    const points = vertices.map(map);
    [[0,1,2,3],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]].forEach(face => polygon(face.map(i => points[i]), c.gold, .1));
    edges.forEach(([a,b]) => line(points[a], points[b], c.gold, 1.6));
    arrow([0,0,0], map([1,0,0]), c.blue, 'Aₜe₁', 24); arrow([0,0,0], map([0,1,0]), c.green, 'Aₜe₂', -18); arrow([0,0,0], map([0,0,1]), c.pink, 'Aₜe₃', -44);
    if (state.t === 1 && state.rank === 0) { dot([0,0,0], c.gold, 7); }
  }
  function drawSVD() {
    grid2(); axes2(); const map = v => G.svd(state.t, v); grid2(map, true);
    for (let i = 0; i < 96; i++) { const a = i / 96 * 2 * Math.PI, b = (i + 1) / 96 * 2 * Math.PI; line(map([Math.cos(a),Math.sin(a)]),map([Math.cos(b),Math.sin(b)]),c.gold,2.6); }
    arrow([0,0], map([1,0]), c.blue, 'e₁ 的去向', 24); arrow([0,0], map([0,1]), c.green, 'e₂ 的去向', -18);
  }
  const drawings = { combination: drawCombination, transform: drawTransform, elimination: drawElimination, eigen: drawEigen, projection: drawProjection, rank: drawRank, svd: drawSVD };
  function stepAt(){if(state.scene==='rank')return state.t===0?0:state.t<=1/3?1:state.t<1?2:3;return Math.max(0,Math.min(3,Math.ceil(state.t*3-1e-8)));}
  function formula() {
    const t = state.t, k = stepAt();
    if (state.scene === 'combination') {
      const sum = [2 * state.x + state.y, state.x + 2 * state.y];
      return raw`\begin{aligned}x_1u+x_2v&=${state.x}${G.vector([2,1])}+(${state.y})${G.vector([1,2])}\\[.5em]&=${G.vector(sum)}\end{aligned}`;
    }
    if (state.scene === 'transform') return raw`\begin{gathered}A_t=${G.matrix(G.transform(t))}\\[.5em]\det A_t=1+2t=${G.format(1+2*t)}\end{gathered}`;
    if (state.scene === 'elimination') {
      const rows = G.elimination(t), labels = [raw`Ax=b`,raw`R_2\gets2R_2`,raw`R_2\gets R_2-R_1`,raw`R_1\gets R_1-\frac13 R_2`];
      return raw`\begin{gathered}${labels[k]}\\[.5em]\left[\begin{array}{cc|c}${rows.map(r=>r.map(G.format).join('&')).join(raw`\\`)}\end{array}\right]\end{gathered}`;
    }
    if (state.scene === 'eigen') return raw`\begin{aligned}A_tp_1&=${G.format(1+2*t)}p_1\\ A_tp_2&=p_2\\ A_tw&=${G.vector([1+t,t])}${k===3?raw`\\[.5em]w&=\tfrac12p_1+\tfrac12p_2`:''}\end{aligned}`;
    if (state.scene === 'projection') return k < 2 ? raw`\begin{gathered}b=${G.vector([2,1,2])}\\[.4em]q(t)=${G.vector(G.projection(t).moving)}\end{gathered}` : raw`\begin{gathered}b=\underbrace{${G.vector([2,1,0])}}_{p}+\underbrace{${G.vector([0,0,2])}}_{r}\\ r\perp\operatorname{span}\{e_1,e_2\},\quad\lVert r\rVert=2\end{gathered}`;
    if (state.scene === 'rank') {
      const s = G.rankScale(t,state.rank), volume=s.reduce((a,b)=>a*b,1), rank=t<1?3:state.rank;
      const exactSmall = n => { if(n!==0 && Math.abs(n)<.01){const [base,exp]=n.toExponential(2).split('e');return raw`${Number(base)}\times10^{${Number(exp)}}`;}return G.format(n); };
      return raw`\begin{gathered}A_t=\operatorname{diag}(${s.map(exactSmall).join(',')})\\[.5em]\det A_t=${exactSmall(volume)},\quad\operatorname{rank}(A_t)=${rank}\end{gathered}`;
    }
    const angle = [-45 * G.phase(t,0),45 * G.phase(t,2)];
    return raw`\begin{aligned}V_t^{\mathsf T}&=R(${G.format(angle[0])}^\circ)\\[.3em]\Sigma_t&=\operatorname{diag}(${G.format(1+2*G.phase(t,1))},1)\\[.3em]U_t&=R(${G.format(angle[1])}^\circ)\\[.5em]y&=U_t\Sigma_tV_t^{\mathsf T}x\end{aligned}`;
  }
  let lastMath = '';
  function updateStory(force = false) {
    const def = definitions[state.scene], step = stepAt();
    if (force || step !== state.lastStep) {
      $('scene-kicker').textContent = `${def.label} / ${step + 1} OF 4`;
      $('scene-title').textContent = def.steps[step]; $('scene-text').textContent = def.text[step];
      $('scene-prompt').textContent = def.prompt; $('scene-footnote').textContent = def.note;
      $('scene-note-link').href = `#${def.chapter}`;
      document.querySelectorAll('[data-geometry-step]').forEach((button,i) => {
        button.querySelector('span').textContent=def.steps[i];
        if(i===step) button.setAttribute('aria-current','step'); else button.removeAttribute('aria-current');
      });
      $('geometry-live').textContent=`${def.label}，第 ${step+1} 步：${def.steps[step]}。${def.text[step]}`;
      state.lastStep=step;
    }
    const tex=formula();
    if(tex!==lastMath){
      if(window.katex) window.katex.render(tex,$('scene-math'),{displayMode:true,throwOnError:true,trust:false,output:'htmlAndMathml'});
      else $('scene-math').textContent=tex;
      lastMath=tex;
    }
    $('geometry-progress').value=Math.round(state.t*1000); $('geometry-percent').textContent=`${Math.round(state.t*100)}%`;
    $('geometry-prev').disabled=state.t<=0; $('geometry-next').disabled=state.t>=1;
    $('geometry-description').textContent=`${def.label}。${def.text[step]} 当前进度 ${Math.round(state.t*100)}%。`;
  }
  function draw() {
    shapes=[]; labels=[]; point=project; drawings[state.scene]();
    const group=$('geometry-drawing'); group.replaceChildren();
    shapes.sort((a,b)=>a.depth-b.depth).forEach(s=>s.draw(group));
    labels.forEach(({p,label,color,dy})=>node('text',{x:Math.max(24,Math.min(725,p[0]+10)),y:Math.max(50,Math.min(470,p[1]+dy)),fill:color,'font-size':14,'font-family':'sans-serif','paint-order':'stroke',stroke:'#0b1525','stroke-width':4,'stroke-linejoin':'round'},group,label));
  }
  function render(force=false){draw();updateStory(force);}
  function pause(){state.playing=false;cancelAnimationFrame(state.frame);state.frame=0;state.lastTime=0;$('geometry-play').textContent='播放演示';$('geometry-play').setAttribute('aria-pressed','false');}
  let lastRender=0;
  function tick(now){
    if(!state.playing)return;
    if(!state.lastTime)state.lastTime=now;
    const delta=Math.min(now-state.lastTime,100);state.lastTime=now;
    state.t=G.clamp(state.t+delta*state.speed/14000);
    if(now-lastRender>40||state.t===1){render();lastRender=now;}
    if(state.t===1){pause();return;}
    state.frame=requestAnimationFrame(tick);
  }
  function go(t){pause();state.t=G.clamp(t);render();}
  function selectScene(name){
    if(!definitions[name])return;pause();state.scene=name;state.t=0;state.lastStep=-1;lastMath='';state.zoom=1;
    const def=definitions[name];
    document.querySelectorAll('[data-geometry-scene]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.geometryScene===name)));
    $('geometry-view').classList.toggle('spatial',def.dimension===3);
    $('geometry-front').hidden=def.dimension!==3;
    $('geometry-dimension').textContent=def.dimension===3?'3D / 可旋转空间':'2D / 平面几何';
    $('geometry-hint').textContent=def.dimension===3?'拖动旋转 · 方向键调整视角 · + / − 缩放 · 0 复位':'拖动下方进度条观察中间步骤 · + / − 缩放 · 0 复位';
    $('geometry-combination-controls').hidden=name!=='combination';$('geometry-rank-controls').hidden=name!=='rank';
    const legend=$('geometry-legend');legend.replaceChildren();def.legend.forEach(([key,value])=>{const span=document.createElement('span');span.style.setProperty('--dot',c[key]);span.textContent=value;legend.appendChild(span);});
    render(true);
  }
  document.querySelectorAll('[data-geometry-scene]').forEach(b=>b.addEventListener('click',()=>selectScene(b.dataset.geometryScene)));
  document.querySelectorAll('[data-open-geometry]').forEach(a=>a.addEventListener('click',()=>selectScene(a.dataset.openGeometry)));
  document.querySelectorAll('[data-geometry-step]').forEach(b=>b.addEventListener('click',()=>go(Number(b.dataset.geometryStep)/3)));
  $('geometry-progress').addEventListener('input',e=>go(Number(e.target.value)/1000));
  $('geometry-prev').addEventListener('click',()=>go((Math.ceil(state.t*3-1e-8)-1)/3));
  $('geometry-next').addEventListener('click',()=>go((Math.floor(state.t*3+1e-8)+1)/3));
  $('geometry-reset').addEventListener('click',()=>go(0));
  $('geometry-play').addEventListener('click',()=>{
    if(state.playing){pause();return;}
    if(reducedMotion.matches){go(state.t>=1?0:(Math.floor(state.t*3+1e-8)+1)/3);return;}
    if(state.t>=1)state.t=0;state.playing=true;state.lastTime=0;$('geometry-play').textContent='暂停演示';$('geometry-play').setAttribute('aria-pressed','true');state.frame=requestAnimationFrame(tick);
  });
  $('geometry-speed').addEventListener('change',e=>{state.speed=Number(e.target.value);});
  ['x','y'].forEach(axis=>$(`geometry-${axis}`).addEventListener('input',e=>{pause();state[axis]=Number(e.target.value);$(`geometry-${axis}-out`).textContent=G.format(state[axis]);render();}));
  $('geometry-rank').addEventListener('change',e=>{state.rank=Number(e.target.value);go(0);});
  function cameraAction(action){
    if(action==='in')state.zoom=G.clamp(state.zoom+.15,.65,1.7);
    if(action==='out')state.zoom=G.clamp(state.zoom-.15,.65,1.7);
    if(action==='reset'){state.zoom=1;state.yaw=-.65;state.pitch=.55;}
    if(action==='front'){state.yaw=0;state.pitch=.05;}
    draw();
  }
  document.querySelectorAll('[data-camera]').forEach(b=>b.addEventListener('click',()=>cameraAction(b.dataset.camera)));
  let drag=null;
  svg.addEventListener('pointerdown',e=>{if(definitions[state.scene].dimension!==3||e.button!==0)return;drag={id:e.pointerId,x:e.clientX,y:e.clientY};svg.setPointerCapture(e.pointerId);});
  svg.addEventListener('pointermove',e=>{if(!drag||drag.id!==e.pointerId)return;state.yaw+=(e.clientX-drag.x)*.008;state.pitch=G.clamp(state.pitch+(e.clientY-drag.y)*.006,-1.25,1.25);drag.x=e.clientX;drag.y=e.clientY;draw();});
  ['pointerup','pointercancel','lostpointercapture'].forEach(type=>svg.addEventListener(type,()=>{drag=null;}));
  svg.addEventListener('keydown',e=>{
    const spatial=definitions[state.scene].dimension===3;
    if(['+','=','-','0'].includes(e.key)){e.preventDefault();cameraAction(e.key==='-'?'out':e.key==='0'?'reset':'in');}
    if(spatial&&['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key)){e.preventDefault();state.yaw+=e.key==='ArrowLeft'?-.12:e.key==='ArrowRight'?.12:0;state.pitch=G.clamp(state.pitch+(e.key==='ArrowUp'?.1:e.key==='ArrowDown'?-.1:0),-1.25,1.25);draw();}
  });
  document.addEventListener('visibilitychange',()=>{if(document.hidden)pause();});
  window.addEventListener('beforeprint',pause);
  reducedMotion.addEventListener('change',pause);
  if('IntersectionObserver' in window)new IntersectionObserver(entries=>{if(!entries[0].isIntersecting)pause();},{threshold:0}).observe(root);
  document.querySelectorAll('.geometry-js').forEach(el=>{el.hidden=false;});
  $('geometry-fallback').hidden=true;
  selectScene('combination');
})();
