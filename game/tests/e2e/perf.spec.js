// NFR hiệu năng (theo skill threejs-performance / threejs-perf): đo các con số CPU-side tất định
// (lệnh vẽ, tam giác, bộ nhớ, thời gian bước logic) thay cho FPS — FPS trong Chrome headless không đáng tin.
import { test, expect } from '../fixtures/game.js';

const BUDGET = { calls: 700, tris: 2_600_000, stepMs: 8 };

test(`ngân sách khung hình: ≤ ${BUDGET.calls} lệnh vẽ, ≤ 2.6M tam giác (mức vừa)`, async ({ game }) => {
  for (const [x, z, h] of [[null, null, null], [0, 30, 3.1], [-4, 4, 2.4]]) {
    if (x !== null) await game.place(x, z, h); else await game.advance(200);
    const info = await game.eval(() => {
      const g = window.__GAME__, R = g.renderer;
      R.info.autoReset = false; R.info.reset(); g.render();
      const r = { calls: R.info.render.calls, tris: R.info.render.triangles };
      R.info.autoReset = true; return r;
    });
    expect(info.calls, JSON.stringify(info)).toBeLessThanOrEqual(BUDGET.calls);
    expect(info.tris, JSON.stringify(info)).toBeLessThanOrEqual(BUDGET.tris);
  }
});

test('GTAO (vẽ lại cả cảnh) chỉ bật ở mức cao; FPS thấp thì tự hạ mức', async ({ game }) => {
  const r = await game.eval(() => {
    const p = window.__GAME__.post, out = {};
    for (const L of [0, 1, 2]) { p.level = L; out[L] = p.ao.enabled; }
    p.level = 2; p.watch(20, 1.5); p.watch(20, 1.6);     // 3.1 giây dưới 40 fps
    out.after = p.level; p.level = 1;
    return out;
  });
  expect(r).toEqual({ 0: false, 1: false, 2: true, after: 1 });
});

test(`bước logic một khung < ${BUDGET.stepMs} ms (trung vị)`, async ({ game }) => {
  const ms = await game.eval(() => {
    const g = window.__GAME__, ts = [];
    for (let i = 0; i < 60; i++) { const t = performance.now(); g.step(1 / 60); ts.push(performance.now() - t); }
    ts.sort((a, b) => a - b); return ts[30];
  });
  expect(ms).toBeLessThan(BUDGET.stepMs);
});

test('không rò bộ nhớ GPU khi hồi sinh quái (N) 10 lần', async ({ game }) => {
  const count = () => game.eval(() => { const g = window.__GAME__; g.render(); return g.renderer.info.memory.geometries; });
  await game.press('KeyN', 200);
  const a = await count();
  for (let i = 0; i < 10; i++) await game.press('KeyN', 100);
  const b = await count();
  expect(b).toBeLessThanOrEqual(a + 2);
});

test('không rò bộ nhớ GPU sau 30 lần dùng chiêu', async ({ game }) => {
  await game.place(0, -60, 0);   // chỗ vắng: không có quái lần đầu hiện ra làm tăng số đếm (nạp lần đầu, không phải rò)
  const count = () => game.eval(() => { const g = window.__GAME__; g.render(); return g.renderer.info.memory.geometries; });
  const keys = ['KeyQ', 'KeyW', 'KeyE', 'KeyR', 'KeyD', 'KeyF'];
  // mỗi lần đặt lại chỗ cũ: Q/F lướt đi xa sẽ làm cảnh mới (quái, ô cây) nạp lần đầu, nhìn giống rò
  for (let i = 0; i < 6; i++) { await game.place(0, -60, 0); await game.clearCooldowns(); await game.press(keys[i], 3500); }   // làm nóng: mọi hiệu ứng đã tạo một lần
  const a = await count();
  for (let i = 0; i < 24; i++) { await game.place(0, -60, 0); await game.clearCooldowns(); await game.press(keys[i % 6], 3500); }
  const b = await count();
  expect(b, `trước ${a}, sau ${b}`).toBeLessThanOrEqual(a + 1);
});

test('quái ở xa bị ẩn và tạm dừng', async ({ game }) => {
  await game.place(0, -60, 0);
  const r = await game.eval(() => {
    const g = window.__GAME__;
    const far = g.enemies.list.filter((e) => e.kind !== 'boss' && Math.hypot(e.root.position.x - g.P.pos.x, e.root.position.z - g.P.pos.z) > 45);
    return { n: far.length, hidden: far.filter((e) => !e.root.visible).length };
  });
  expect(r.n).toBeGreaterThan(0);
  expect(r.hidden).toBe(r.n);
});
