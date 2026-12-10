// Fixture dùng chung: mở game, chờ tải xong, dừng vòng lặp thời gian thực để test chạy bằng advanceTime (tất định hơn).
import { test as base, expect } from '@playwright/test';

export const test = base.extend({
  game: async ({ page }, use) => {
    const errors = [];
    page.on('pageerror', (e) => errors.push(String(e)));
    page.on('console', (m) => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errors.push(m.text()); });
    page.on('response', (r) => { if (r.status() >= 400) errors.push(`HTTP ${r.status()} ${r.url()}`); });   // ghi rõ URL hỏng

    const t0 = Date.now();
    await page.goto('/');
    await page.waitForFunction(() => window.__GAME__ && window.render_game_to_text, null, { timeout: 90_000 });
    const loadMs = Date.now() - t0;
    await page.evaluate(() => {
      const g = window.__GAME__;
      g.paused = true;                                            // dừng vòng lặp rAF, test tự bước thời gian
      document.getElementById('loading').style.display = 'none';  // ẩn màn tải, KHÔNG bấm "Bắt đầu" (nhạc)
      Math.random = mulberry32(12345);                            // ngẫu nhiên có hạt giống cho tái lập
      function mulberry32(a) { return () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
    });

    const api = {
      page, errors, loadMs,
      state: async () => JSON.parse(await page.evaluate(() => window.render_game_to_text())),
      advance: (ms) => page.evaluate((v) => window.advanceTime(v), ms),
      eval: (fn, arg) => page.evaluate(fn, arg),
      // bấm phím rồi cho game chạy một chút để phản ứng
      press: async (key, ms = 60) => { await page.keyboard.press(key); await page.evaluate((v) => window.advanceTime(v), ms); },
      // đặt Linh ở (x, z), quay mặt theo heading, máy quay phía sau
      place: (x, z, heading = 0) => page.evaluate(([x, z, h]) => {
        const g = window.__GAME__; g.P.pos.set(x, g.heightAt(x, z), z); g.P.heading = h; g.P.moveTarget = null;
        g.P.mode = 'move'; g.cam.yaw = h + Math.PI; g.cam.target.set(x, g.P.pos.y + 1.35, z); window.advanceTime(50);
      }, [x, z, heading]),
      // hết hồi chiêu để test từng chiêu độc lập
      clearCooldowns: () => page.evaluate(() => window.__GAME__.combat.resetCooldowns()),
    };
    await use(api);
  },
});

export { expect };
