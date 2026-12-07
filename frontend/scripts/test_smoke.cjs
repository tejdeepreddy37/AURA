const { chromium } = require('playwright');
const path = require('path');

const ARTIFACTS_DIR = '/Users/ptejdeepreddy/.gemini/antigravity/brain/aa330ca1-ecc7-4429-9d5c-90b178a34d68';

(async () => {
  console.log('Launching Chromium...');
  const browser = await chromium.launch({
    headless: true,
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--single-process', '--disable-gpu']
  });

  try {
    const page = await browser.newPage();
    const consoleErrors = [];
    page.on('console', msg => {
      if (msg.type() === 'error') {
        consoleErrors.push(msg.text());
      }
    });
    page.on('pageerror', err => {
      consoleErrors.push(err.toString());
    });

    console.log('Navigating to http://127.0.0.1:5173...');
    const startTime = Date.now();
    const resp = await page.goto('http://127.0.0.1:5173', { waitUntil: 'networkidle' });
    const loadTime = Date.now() - startTime;
    console.log(`Page loaded in ${loadTime}ms with HTTP status ${resp ? resp.status() : 'null'}`);

    const title = await page.title();
    console.log(`Page title: "${title}"`);

    const screenshotPath = path.join(ARTIFACTS_DIR, 'chk01_login_smoke.png');
    await page.screenshot({ path: screenshotPath, fullPage: true });
    console.log(`Saved screenshot to ${screenshotPath}`);

    console.log(`Console errors count: ${consoleErrors.length}`);
    if (consoleErrors.length > 0) {
      console.log('Errors:', consoleErrors);
    }
  } catch (err) {
    console.error('Smoke test error:', err);
    process.exitCode = 1;
  } finally {
    await browser.close();
    console.log('Browser closed cleanly.');
  }
})();
