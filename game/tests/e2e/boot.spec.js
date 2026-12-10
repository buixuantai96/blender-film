// Khởi động: tải được, không lỗi, trạng thái đọc được, HUD đúng bố cục phím, canvas có hình.
import { test, expect } from '../fixtures/game.js';

test('tải game trong 60 giây, không lỗi console', async ({ game }) => {
  expect(game.loadMs).toBeLessThan(60_000);
  await game.advance(500);
  expect(game.errors, game.errors.join('\n')).toEqual([]);
});

test('render_game_to_text trả về trạng thái hợp lệ', async ({ game }) => {
  const s = await game.state();
  expect(s.mode).toBe('move');
  expect(s.armed).toBe(true);
  expect(s.gfx).toBe('vừa');                       // mặc định mức vừa (không GTAO)
  expect(s.player.hp).toBe(100);
  for (const k of ['x', 'y', 'z', 'heading', 'speed']) expect(Number.isFinite(s.player[k])).toBe(true);
  expect(s.boss.alive).toBe(true);
  expect(s.boss.hp).toBeGreaterThan(0);
  expect(Array.isArray(s.enemies)).toBe(true);
});

test('thanh kỹ năng theo bố cục Chuột / Q W E R / D F + Z', async ({ game }) => {
  const keys = await game.eval(() => Object.values(window.__GAME__.combat.skills).map((s) => s.key));
  expect(keys).toEqual(['Chuột', 'Q', 'W', 'E', 'R', 'D', 'F']);
  await expect(game.page.getByText('Cất kiếm')).toBeVisible();
  await expect(game.page.locator('#help')).toContainText('Chuột phải');
});

test('canvas có hình (không đen / không một màu)', async ({ game }) => {
  const stats = await game.eval(() => {
    const g = window.__GAME__; g.post.level = 0; g.render();
    const gl = g.renderer.getContext(), w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
    const px = new Uint8Array(4 * 64), cols = new Set();
    let sum = 0;
    for (let i = 0; i < 16; i++) {
      gl.readPixels(Math.floor(((i % 4) + 0.5) * w / 4), Math.floor((Math.floor(i / 4) + 0.5) * h / 4), 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
      cols.add(px.slice(0, 3).join()); sum += px[0] + px[1] + px[2];
    }
    g.post.level = 1;
    return { distinct: cols.size, mean: sum / 48 };
  });
  expect(stats.distinct).toBeGreaterThan(4);
  expect(stats.mean).toBeGreaterThan(20);
  await game.page.screenshot({ path: 'tests/results/boot.png' });   // để xem bằng mắt khi cần
});
