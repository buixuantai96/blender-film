// Bộ test tự động (theo skill .claude/skills/game-qa): chạy bằng Chrome cài sẵn trên máy, không tải trình duyệt riêng.
//   npm test            chạy toàn bộ (headless)
//   npm run test:headed mở cửa sổ Chrome để xem
// Game luôn tắt tiếng khi test (--mute-audio) và không bao giờ bấm nút "Bắt đầu" (nhạc chỉ phát sau nút đó).
import { defineConfig } from '@playwright/test';

const PORT = 5179;   // cổng riêng, không đụng server dev 5173 đang mở

export default defineConfig({
  testDir: './tests/e2e',
  timeout: 120_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,                     // WebGL nặng: chạy tuần tự cho ổn định
  retries: 0,
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'tests/report' }]],
  outputDir: 'tests/results',
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    channel: 'chrome',
    viewport: { width: 1280, height: 720 },
    screenshot: 'only-on-failure',
    launchOptions: { args: ['--mute-audio', '--ignore-gpu-blocklist', '--enable-gpu', '--use-angle=d3d11', '--enable-unsafe-swiftshader'] },
  },
  webServer: {
    command: `npx vite --host 127.0.0.1 --port ${PORT} --strictPort`,
    url: `http://127.0.0.1:${PORT}`,
    reuseExistingServer: true,
    timeout: 60_000,
  },
});
