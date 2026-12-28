import { defineConfig } from '@playwright/test';
// The sizes are what is left of each screen once the browser's own bars are showing, which is the worst case for the layout.
const phone = (width, height, engine = 'chromium') => ({ browserName: engine, viewport: { width, height }, hasTouch: true, ...(engine === 'firefox' ? {} : { isMobile: true }) });
const safari = process.env.NO_WEBKIT ? 'chromium' : 'webkit';
export default defineConfig({
  testDir: 'tests', fullyParallel: true, reporter: 'list', retries: process.env.CI ? 1 : 0,
  use: { baseURL: 'http://127.0.0.1:4173', launchOptions: process.env.CHROME ? { executablePath: process.env.CHROME } : {} },
  webServer: { command: 'python3 -m http.server 4173 --bind 127.0.0.1 --directory site', url: 'http://127.0.0.1:4173', reuseExistingServer: true },
  projects: [
    { name: 'iPhone SE', use: phone(375, 553, safari) }, { name: 'iPhone 16', use: phone(390, 664, safari) }, { name: 'iPhone Pro Max', use: phone(430, 739, safari) },
    { name: 'Galaxy S', use: phone(360, 648) }, { name: 'Pixel', use: phone(412, 785) }, { name: 'small Android', use: phone(320, 548) },
    { name: 'phone sideways', use: phone(844, 390, safari) }, { name: 'tablet', use: phone(768, 1000, safari) }, { name: 'laptop', use: { viewport: { width: 1280, height: 720 } } },
  ],
});
