import { spawn } from 'child_process';
import fs from 'fs';
import path from 'path';

const ARTIFACTS_DIR = '/Users/ptejdeepreddy/.gemini/antigravity/brain/aa330ca1-ecc7-4429-9d5c-90b178a34d68';
const CHROME_BIN = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';

async function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

class CDPClient {
  constructor(wsUrl) {
    this.wsUrl = wsUrl;
    this.ws = null;
    this.id = 0;
    this.pending = new Map();
  }

  async connect() {
    return new Promise((resolve, reject) => {
      this.ws = new WebSocket(this.wsUrl);
      this.ws.onopen = () => resolve();
      this.ws.onerror = (err) => reject(err);
      this.ws.onmessage = (msg) => {
        const data = JSON.parse(msg.data);
        if (data.id && this.pending.has(data.id)) {
          const { resolve, reject } = this.pending.get(data.id);
          this.pending.delete(data.id);
          if (data.error) reject(data.error);
          else resolve(data.result);
        }
      };
    });
  }

  async send(method, params = {}) {
    const id = ++this.id;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }

  close() {
    if (this.ws) this.ws.close();
  }
}

async function main() {
  console.log('Launching headless Chrome with CDP for UX Consolidation proofs...');
  const tmpDir = path.join(process.cwd(), '.chrome_tmp_phase3');
  fs.mkdirSync(tmpDir, { recursive: true });

  const chromeProc = spawn(CHROME_BIN, [
    '--headless=new',
    '--remote-debugging-port=9222',
    `--user-data-dir=${tmpDir}`,
    '--disable-gpu',
    '--no-sandbox',
    '--window-size=1440,900',
  ], { stdio: 'ignore' });

  let wsUrl = null;
  for (let i = 0; i < 25; i++) {
    await sleep(300);
    try {
      const res = await fetch('http://127.0.0.1:9222/json/version');
      if (res.ok) {
        const data = await res.json();
        wsUrl = data.webSocketDebuggerUrl;
        break;
      }
    } catch {}
  }

  if (!wsUrl) {
    chromeProc.kill();
    throw new Error('Failed to connect to Chrome debugging port 9222');
  }

  console.log('Connected to Chrome CDP:', wsUrl);
  const client = new CDPClient(wsUrl);
  await client.connect();

  const { targetId } = await client.send('Target.createTarget', { url: 'about:blank' });
  const { sessionId } = await client.send('Target.attachToTarget', { targetId, flatten: true });

  async function sendTab(method, params = {}) {
    const id = ++client.id;
    return new Promise((resolve, reject) => {
      client.pending.set(id, { resolve, reject });
      client.ws.send(JSON.stringify({ id, method, params, sessionId }));
    });
  }

  await sendTab('Page.enable');
  await sendTab('Runtime.enable');
  await sendTab('Emulation.setDeviceMetricsOverride', {
    width: 1440,
    height: 900,
    deviceScaleFactor: 1,
    mobile: false
  });

  console.log('Navigating to http://127.0.0.1:5173...');
  await sendTab('Page.navigate', { url: 'http://127.0.0.1:5173/' });
  await sleep(2500);

  // Authenticate as Admin
  console.log('Logging in as admin...');
  await sendTab('Runtime.evaluate', {
    expression: `
      (() => {
        function setReactInputValue(input, value) {
          const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
          setter.call(input, value);
          input.dispatchEvent(new Event('input', { bubbles: true }));
          input.dispatchEvent(new Event('change', { bubbles: true }));
        }

        const idInput = document.querySelector('input#identifier');
        const pwInput = document.querySelector('input#password');
        const submitBtn = document.querySelector('button[type="submit"]');
        if (idInput && pwInput && submitBtn) {
          setReactInputValue(idInput, 'admin');
          setReactInputValue(pwInput, 'AuraAdmin2026!');
          submitBtn.click();
          return 'SUBMITTED';
        }
        return 'ALREADY_LOGGED_IN';
      })()
    `
  });
  await sleep(3500);

  // Helper function to click sidebar items
  async function clickSidebar(label) {
    return await sendTab('Runtime.evaluate', {
      expression: `
        (() => {
          const navBtns = Array.from(document.querySelectorAll('aside button, nav button, button'));
          const target = navBtns.find(b => b.textContent && b.textContent.includes('${label}'));
          if (target) {
            target.click();
            return 'CLICKED: ' + '${label}';
          }
          return 'NOT_FOUND: ' + '${label}';
        })()
      `
    });
  }

  // 1. Overview Landing
  console.log('1. Capturing Destination 1: Overview...');
  await clickSidebar('Overview');
  await sleep(2000);
  const screen1 = await sendTab('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(ARTIFACTS_DIR, '01_overview_landing.png'), Buffer.from(screen1.data, 'base64'));
  console.log('✓ Saved: 01_overview_landing.png');

  // 2. Investigation Workspace (Primary)
  console.log('2. Capturing Destination 2: Investigation Workspace...');
  await clickSidebar('Investigation Workspace');
  await sleep(2500);
  const screen2 = await sendTab('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(ARTIFACTS_DIR, '02_investigation_workspace.png'), Buffer.from(screen2.data, 'base64'));
  console.log('✓ Saved: 02_investigation_workspace.png');

  // 3. Data Workspace
  console.log('3. Capturing Destination 3: Data Workspace...');
  await clickSidebar('Data Workspace');
  await sleep(2000);
  const screen3 = await sendTab('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(ARTIFACTS_DIR, '03_data_workspace.png'), Buffer.from(screen3.data, 'base64'));
  console.log('✓ Saved: 03_data_workspace.png');

  // Switch to Cleaning Recipes tab in Data Workspace
  console.log('Clicking Cleaning & Recipes tab in Data Workspace...');
  await sendTab('Runtime.evaluate', {
    expression: `
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const cleanTab = btns.find(b => b.textContent && b.textContent.includes('Cleaning & Recipes'));
        if (cleanTab) cleanTab.click();
      })()
    `
  });
  await sleep(1500);
  const screen3b = await sendTab('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(ARTIFACTS_DIR, '03b_data_cleaning_recipes.png'), Buffer.from(screen3b.data, 'base64'));
  console.log('✓ Saved: 03b_data_cleaning_recipes.png');

  // 4. Analytics & Modelling
  console.log('4. Capturing Destination 4: Analytics & Modelling (Power BI Canvas)...');
  await clickSidebar('Analytics & Modelling');
  await sleep(2500);
  const screen4 = await sendTab('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(ARTIFACTS_DIR, '04_analytics_canvas.png'), Buffer.from(screen4.data, 'base64'));
  console.log('✓ Saved: 04_analytics_canvas.png');

  // Switch to Predictive Studio tab in Analytics
  console.log('Clicking Predictive Studio tab in Analytics & Modelling...');
  await sendTab('Runtime.evaluate', {
    expression: `
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const predTab = btns.find(b => b.textContent && b.textContent.includes('Predictive Studio'));
        if (predTab) predTab.click();
      })()
    `
  });
  await sleep(2000);
  const screen4b = await sendTab('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(ARTIFACTS_DIR, '04b_predictive_studio.png'), Buffer.from(screen4b.data, 'base64'));
  console.log('✓ Saved: 04b_predictive_studio.png');

  // 5. Findings & Reports
  console.log('5. Capturing Destination 5: Findings & Reports...');
  await clickSidebar('Findings & Reports');
  await sleep(2500);
  const screen5 = await sendTab('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(ARTIFACTS_DIR, '05_findings_reports.png'), Buffer.from(screen5.data, 'base64'));
  console.log('✓ Saved: 05_findings_reports.png');

  // Switch to Executive Decision Briefs tab
  console.log('Clicking Executive Decision Briefs tab...');
  await sendTab('Runtime.evaluate', {
    expression: `
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const briefTab = btns.find(b => b.textContent && b.textContent.includes('Executive Decision Briefs'));
        if (briefTab) briefTab.click();
      })()
    `
  });
  await sleep(1500);
  const screen5b = await sendTab('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(ARTIFACTS_DIR, '05b_findings_decision_briefs.png'), Buffer.from(screen5b.data, 'base64'));
  console.log('✓ Saved: 05b_findings_decision_briefs.png');

  // 6. Governance
  console.log('6. Capturing Destination 6: Governance...');
  await clickSidebar('Governance');
  await sleep(2000);
  const screen6 = await sendTab('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(ARTIFACTS_DIR, '06_governance.png'), Buffer.from(screen6.data, 'base64'));
  console.log('✓ Saved: 06_governance.png');

  // Switch to Cryptography tab in Governance
  console.log('Clicking Cryptography tab in Governance...');
  await sendTab('Runtime.evaluate', {
    expression: `
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const cryptoTab = btns.find(b => b.textContent && b.textContent.includes('Cryptography'));
        if (cryptoTab) cryptoTab.click();
      })()
    `
  });
  await sleep(1500);
  const screen6b = await sendTab('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(ARTIFACTS_DIR, '06b_governance_cryptography.png'), Buffer.from(screen6b.data, 'base64'));
  console.log('✓ Saved: 06b_governance_cryptography.png');

  // 7. Test and capture Out-of-Domain / Unsupported Boundary Query
  console.log('7. Testing Out-of-Domain / Unsupported Boundary Query...');
  await clickSidebar('Investigation Workspace');
  await sleep(2000);

  await sendTab('Runtime.evaluate', {
    expression: `
      (() => {
        const textarea = document.querySelector('textarea');
        if (textarea) {
          const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
          setter.call(textarea, 'What is the tomorrow weather forecast and flight delay prediction for Tokyo?');
          textarea.dispatchEvent(new Event('input', { bubbles: true }));
          textarea.dispatchEvent(new Event('change', { bubbles: true }));
        }
        const submitBtn = Array.from(document.querySelectorAll('button')).find(b => b.textContent && b.textContent.includes('Begin Autonomous Investigation'));
        if (submitBtn) {
          submitBtn.click();
          return 'SUBMITTED_BOUNDARY';
        }
        return 'SUBMIT_NOT_FOUND';
      })()
    `
  });
  await sleep(5000);

  console.log('Capturing Unsupported Query Rejection...');
  const screen7 = await sendTab('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(ARTIFACTS_DIR, '07_unsupported_rejection.png'), Buffer.from(screen7.data, 'base64'));
  console.log('✓ Saved: 07_unsupported_rejection.png');

  client.close();
  chromeProc.kill();
  console.log('All 6 destinations and proofs captured successfully!');
}

main().catch(err => {
  console.error('Error during capture:', err);
  process.exit(1);
});
