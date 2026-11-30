/* Pure geometry shared by the animation and numerical checks. No network dependency. */
(() => {
  'use strict';
  const add = (a, b) => a.map((v, i) => v + b[i]);
  const scale = (a, k) => a.map((v) => v * k);
  const mix = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
  const dot = (a, b) => a.reduce((sum, v, i) => sum + v * b[i], 0);
  const apply = (a, x) => a.map((row) => dot(row, x));
  const clamp = (x, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, x));
  const phase = (t, i) => clamp(t * 3 - i);
  const rotation = (angle) => [[Math.cos(angle), -Math.sin(angle)], [Math.sin(angle), Math.cos(angle)]];
  const determinant = (a) => a[0][0] * a[1][1] - a[0][1] * a[1][0];
  const format = (n) => Math.abs(n) < 1e-8 ? '0' : String(Number(n.toFixed(2)));
  const matrix = (rows) => String.raw`\begin{bmatrix}` + rows.map((r) => r.map(format).join('&')).join(String.raw`\\`) + String.raw`\end{bmatrix}`;
  const vector = (v) => matrix(v.map((n) => [n]));
  const A = [[2, 1], [1, 2]];
  function transform(t) { return [[1 + t, t], [t, 1 + t]]; }
  function elimination(t) {
    // Row 2 first doubles, then subtracts row 1; row 1 finally subtracts row 2/3.
    if (t <= 1 / 3) { const k = 1 + phase(t, 0); return [[2, 1, 4], [k, 2 * k, 5 * k]]; }
    if (t <= 2 / 3) { const k = phase(t, 1); return [[2, 1, 4], [2 - 2 * k, 4 - k, 10 - 4 * k]]; }
    const k = phase(t, 2);
    return [[2, 1 - k, 4 - 2 * k], [0, 3, 6]];
  }
  function svd(t, x) {
    const first = apply(rotation(-Math.PI / 4 * phase(t, 0)), x);
    const stretched = [first[0] * (1 + 2 * phase(t, 1)), first[1]];
    return apply(rotation(Math.PI / 4 * phase(t, 2)), stretched);
  }
  function rankScale(t, rank) { return [0, 1, 2].map((i) => i < rank ? 1 : 1 - t); }
  function projection(t) {
    const b = [2, 1, 2];
    const p = [2, 1, 0];
    return { b, p, moving: mix(b, p, t), residual: [0, 0, 2], error: 2 * (1 - t) };
  }
  // Orthographic camera: yaw around z followed by elevation, with equal scaling on all axes.
  function camera(point, yaw, pitch) {
    const right = Math.cos(yaw) * point[0] - Math.sin(yaw) * point[1];
    const back = Math.sin(yaw) * point[0] + Math.cos(yaw) * point[1];
    return [right, Math.sin(pitch) * back - Math.cos(pitch) * point[2], Math.cos(pitch) * back + Math.sin(pitch) * point[2]];
  }
  globalThis.GeometryLesson = { add, scale, mix, dot, apply, clamp, phase, rotation, determinant, format, matrix, vector, A, transform, elimination, svd, rankScale, projection, camera };
})();
