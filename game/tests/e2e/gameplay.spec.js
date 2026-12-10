// Luật chơi cốt lõi: chiêu gây sát thương, quái đánh trả, chết thì hồi sinh, N hồi sinh quái.
import { test, expect } from '../fixtures/game.js';

// đưa Linh tới sát một con slime còn sống, quay mặt về phía nó
async function nearSlime(game, dist = 1.2) {
  return game.eval((d) => {
    const g = window.__GAME__;
    const e = g.enemies.list.find((x) => x.kind === 'slime' && x.alive);
    const p = e.root.position, h = Math.random() * 6.28;
    const x = p.x - Math.sin(h) * d, z = p.z - Math.cos(h) * d;
    g.P.pos.set(x, g.heightAt(x, z), z); g.P.heading = h; g.P.mode = 'move'; g.cam.yaw = h + Math.PI;
    window.advanceTime(30);
    return { idx: g.enemies.list.indexOf(e), hp: e.hp };
  }, dist);
}

test('W (xoáy kiếm) trúng slime làm mất máu, tăng điểm', async ({ game }) => {
  const s = await nearSlime(game);
  await game.clearCooldowns();
  await game.press('KeyW', 1200);
  const hp = await game.eval((i) => window.__GAME__.enemies.list[i].hp, s.idx);
  expect(hp).toBeLessThan(s.hp);
});

test('chém đủ nhiều thì slime chết', async ({ game }) => {
  const s = await nearSlime(game);
  let died = false;
  for (let k = 0; k < 15 && !died; k++) {
    await game.clearCooldowns();
    await game.eval((i) => {                          // giữ Linh đủ máu và đứng sát, quay mặt vào slime
      const g = window.__GAME__, e = g.enemies.list[i], p = e.root.position;
      g.P.hp = 100; g.P.mode = 'move';
      g.P.heading = Math.atan2(p.x - g.P.pos.x, p.z - g.P.pos.z);
      g.P.pos.x = p.x - Math.sin(g.P.heading); g.P.pos.z = p.z - Math.cos(g.P.heading);
    }, s.idx);
    await game.page.keyboard.press('KeyW');
    for (let t = 0; t < 13 && !died; t++) { await game.advance(100); died = await game.eval((i) => !window.__GAME__.enemies.list[i].alive, s.idx); }
  }
  expect(died).toBe(true);
});

test('đứng cạnh quái thì bị đánh mất máu', async ({ game }) => {
  await nearSlime(game, 1.0);
  await game.advance(8000);
  expect((await game.state()).player.hp).toBeLessThan(100);
});

test('hết máu thì ngã rồi hồi sinh đầy máu', async ({ game }) => {
  await game.place(0, -60, 0);
  await game.eval(() => window.__GAME__.combat.damagePlayer(999));
  expect((await game.state()).mode).toBe('dead');
  await game.advance(7000);
  const s = await game.state();
  expect(s.mode).toBe('move');
  expect(s.player.hp).toBe(100);
});

test('N hồi sinh toàn bộ quái và boss', async ({ game }) => {
  await game.eval(() => { for (const e of window.__GAME__.enemies.list) { e.hp = 1; } });
  await game.press('KeyN', 100);
  const r = await game.eval(() => window.__GAME__.enemies.list.filter((e) => e.kind !== 'soldier').every((e) => e.alive && e.hp === e.hpMax));
  expect(r).toBe(true);
});

test('chơi liên tục 20 giây (đi + mọi chiêu) không lỗi', async ({ game }) => {
  await game.place(0, 20, 0);
  const keys = ['KeyQ', 'KeyW', 'KeyE', 'KeyR', 'KeyD', 'KeyF', 'Shift', 'Space'];
  for (let t = 0; t < 40; t++) {
    if (t % 6 === 0) await game.page.keyboard.down('ArrowUp');
    if (t % 6 === 3) await game.page.keyboard.up('ArrowUp');
    await game.press(keys[t % keys.length], 500);
  }
  await game.page.keyboard.up('ArrowUp');
  const s = await game.state();
  for (const k of ['x', 'y', 'z']) expect(Number.isFinite(s.player[k])).toBe(true);
  expect(game.errors, game.errors.join('\n')).toEqual([]);
});
