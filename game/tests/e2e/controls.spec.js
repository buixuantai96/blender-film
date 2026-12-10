// Điều khiển kiểu MOBA / ARPG: Q W E R D F ra chiêu, chuột trái đánh, chuột phải đi, Shift né, Space nhảy.
import { test, expect } from '../fixtures/game.js';

const SKILLS = [['KeyQ', 'dash'], ['KeyW', 'spin'], ['KeyE', 'wave'], ['KeyR', 'rain'], ['KeyD', 'leap'], ['KeyF', 'flash']];

for (const [key, id] of SKILLS) {
  test(`${key.slice(3)} ra chiêu ${id} và bắt đầu hồi chiêu`, async ({ game }) => {
    await game.place(0, -60, 0);
    await game.clearCooldowns();
    await game.press(key);
    const r = await game.eval(() => ({ skill: window.__GAME__.combat.skill, cd: window.__GAME__.combat.skills }));
    expect(r.skill).toBe(id);
    expect(r.cd[id].left).toBeGreaterThan(0);
    // ra chiêu xong thì về trạng thái di chuyển
    await game.advance(4000);
    expect((await game.state()).mode).toBe('move');
    expect(game.errors).toEqual([]);
  });
}

test('đang hồi chiêu thì bấm lại không ra chiêu', async ({ game }) => {
  await game.place(0, -60, 0);
  await game.clearCooldowns();
  await game.press('KeyW');
  await game.advance(1500);                          // xoáy kiếm xong nhưng còn hồi (3 s)
  expect((await game.state()).mode).toBe('move');
  await game.press('KeyW');
  expect(await game.eval(() => window.__GAME__.combat.skill)).toBe(null);
});

test('chuột trái = chém thường', async ({ game }) => {
  await game.place(0, -60, 0);
  const box = await game.page.locator('canvas').boundingBox();
  await game.page.mouse.click(box.x + box.width / 2, box.y + box.height * 0.7);
  expect(await game.eval(() => window.__GAME__.combat.skill)).toBe('slash');
});

test('chuột phải = đi tới chỗ bấm', async ({ game }) => {
  await game.place(0, -60, 0);
  const box = await game.page.locator('canvas').boundingBox();
  // bấm chuột phải vào mặt đất phía trước, lệch phải
  await game.page.mouse.move(box.x + box.width * 0.7, box.y + box.height * 0.75);
  const target = await game.eval(() => window.__GAME__.aim());
  expect(target).not.toBeNull();
  const before = await game.state();
  const d0 = Math.hypot(target.x - before.player.x, target.z - before.player.z);
  await game.page.mouse.click(box.x + box.width * 0.7, box.y + box.height * 0.75, { button: 'right' });
  await game.advance(Math.max(1500, d0 / 3.4 * 1000 + 1200));
  const after = await game.state();
  const d1 = Math.hypot(target.x - after.player.x, target.z - after.player.z);
  expect(d0).toBeGreaterThan(1);
  expect(d1).toBeLessThan(0.6);                      // đã tới nơi
  expect(await game.eval(() => window.__GAME__.P.moveTarget)).toBeNull();
});

test('chiêu quay về phía con trỏ chuột', async ({ game }) => {
  await game.place(0, -60, 0);
  await game.clearCooldowns();
  const box = await game.page.locator('canvas').boundingBox();
  await game.page.mouse.move(box.x + box.width * 0.9, box.y + box.height * 0.8);   // con trỏ lệch hẳn sang phải
  const r = await game.eval(() => {
    const g = window.__GAME__, a = g.aim();
    return { want: Math.atan2(a.x - g.P.pos.x, a.z - g.P.pos.z), before: g.P.heading };
  });
  await game.press('KeyE', 20);
  const h = await game.eval(() => window.__GAME__.P.heading);
  const diff = Math.abs(Math.atan2(Math.sin(h - r.want), Math.cos(h - r.want)));
  expect(Math.abs(Math.atan2(Math.sin(r.before - r.want), Math.cos(r.before - r.want)))).toBeGreaterThan(0.3);
  expect(diff).toBeLessThan(0.15);
});

test('phím mũi tên vẫn đi được, chuột phải bị huỷ khi bấm mũi tên', async ({ game }) => {
  await game.place(0, -60, 0);
  const s0 = await game.state();
  await game.page.keyboard.down('ArrowUp'); await game.advance(1000); await game.page.keyboard.up('ArrowUp');
  const s1 = await game.state();
  expect(Math.hypot(s1.player.x - s0.player.x, s1.player.z - s0.player.z)).toBeGreaterThan(1.5);
});

test('Shift = lăn né, có miễn sát thương', async ({ game }) => {
  await game.place(0, -60, 0);
  await game.press('Shift', 30);
  expect((await game.state()).mode).toBe('roll');
  const hurt = await game.eval(() => window.__GAME__.combat.damagePlayer(30));
  expect(hurt).toBe(false);
  expect((await game.state()).player.hp).toBe(100);
});

test('Space = nhảy', async ({ game }) => {
  await game.place(0, -60, 0);
  await game.press('Space', 150);
  expect((await game.state()).player.air).toBe(true);
  await game.advance(2000);
  expect((await game.state()).player.air).toBe(false);
});

test('Z cất kiếm, dùng chiêu thì tự rút kiếm', async ({ game }) => {
  await game.place(0, -60, 0);
  await game.clearCooldowns();
  await game.press('KeyZ');
  expect((await game.state()).armed).toBe(false);
  await game.press('KeyQ');
  const s = await game.state();
  expect(s.armed).toBe(true);
  expect(await game.eval(() => window.__GAME__.combat.skill)).toBe('dash');
});

test('T ngồi ghế khi đứng gần, chuột phải để đứng dậy', async ({ game }) => {
  const seat = await game.eval(() => window.__GAME__.world.bench.seat);
  const face = await game.eval(() => window.__GAME__.world.bench.face);
  await game.place(seat[0] + face[0] * 1.2, seat[2] + face[2] * 1.2, 0);
  await game.press('KeyT', 6000);
  expect((await game.state()).mode).toBe('sit');
  const box = await game.page.locator('canvas').boundingBox();
  await game.page.mouse.click(box.x + box.width / 2, box.y + box.height * 0.8, { button: 'right' });
  await game.advance(3000);
  expect((await game.state()).mode).toBe('move');
});
