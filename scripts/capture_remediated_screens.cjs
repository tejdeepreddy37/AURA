const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

const ARTIFACTS_DIR = '/Users/ptejdeepreddy/.gemini/antigravity/brain/aa330ca1-ecc7-4429-9d5c-90b178a34d68';

(async () => {
  console.log('Capturing verified screenshots of affected views...');
  const browser = await chromium.launch({
    headless: true,
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--single-process', '--disable-gpu']
  });

  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 }
  });

  const page = await context.newPage();

  // 1. Login
  console.log('Navigating to http://127.0.0.1:5173...');
  await page.goto('http://127.0.0.1:5173', { waitUntil: 'networkidle', timeout: 15000 });

  await page.waitForSelector('input#identifier', { state: 'visible', timeout: 5000 });
  await page.fill('input#identifier', 'admin');
  await page.fill('input#password', 'AuraAdmin2026!');

  console.log('Submitting login credentials...');
  await Promise.all([
    page.waitForResponse(resp => resp.url().includes('/api/v1/auth/login') && resp.status() === 200, { timeout: 10000 }),
    page.click('button[type="submit"]')
  ]);

  // Wait for App shell to render
  await page.waitForSelector('text=Power BI Canvas', { state: 'visible', timeout: 10000 });
  console.log('App shell rendered.');

  // 2. Dashboard Screen (Canvas Aggregation)
  console.log('Capturing Dashboard View...');
  await page.click('button:has-text("Power BI Canvas")');
  await page.waitForSelector('text=Analytics & Decision Intelligence Canvas', { state: 'visible', timeout: 10000 });
  await page.waitForTimeout(2000);
  const dashboardPath = path.join(ARTIFACTS_DIR, 'remediated_canvas_dashboard.png');
  await page.screenshot({ path: dashboardPath, fullPage: false });
  console.log('Saved:', dashboardPath);

  // 3. Cleaning Screen (Outlier diagnostics & Health score)
  console.log('Capturing Cleaning View...');
  await page.click('button:has-text("Quality & Cleaning")');
  await page.waitForSelector('text=Data Profiling & Quality Cleaning Studio', { state: 'visible', timeout: 10000 });
  await page.waitForTimeout(2000);
  const cleaningPath = path.join(ARTIFACTS_DIR, 'remediated_cleaning_diagnostics.png');
  await page.screenshot({ path: cleaningPath, fullPage: false });
  console.log('Saved:', cleaningPath);

  // 4. Audit Logs Screen (Category segregation tabs)
  console.log('Capturing Audit Logs View...');
  await page.click('button:has-text("Audit Logs")');
  await page.waitForSelector('text=Operational & Security', { state: 'visible', timeout: 10000 });
  await page.waitForTimeout(2000);
  const auditPath = path.join(ARTIFACTS_DIR, 'remediated_audit_logs.png');
  await page.screenshot({ path: auditPath, fullPage: false });
  console.log('Saved:', auditPath);

  // 5. Agent Studio Screen (Dynamic suggestions)
  console.log('Capturing Agent Studio View...');
  await page.click('button:has-text("5-Agent Studio")');
  await page.waitForSelector('text=5-Agent Autonomous Swarm', { state: 'visible', timeout: 10000 });
  await page.waitForTimeout(2000);
  const studioPath = path.join(ARTIFACTS_DIR, 'remediated_agent_studio.png');
  await page.screenshot({ path: studioPath, fullPage: false });
  console.log('Saved:', studioPath);

  await browser.close();
  console.log('All remediated screens captured successfully!');
})();
