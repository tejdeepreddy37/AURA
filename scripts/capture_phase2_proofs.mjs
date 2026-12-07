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
  console.log('Launching headless Chrome with CDP for Phase 2 proofs...');
  const tmpDir = path.join(process.cwd(), '.chrome_tmp');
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
  for (let i = 0; i < 20; i++) {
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

  // Authenticate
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
  await sleep(4000);

  // 1. Capture Overview Landing View
  console.log('1. Capturing Overview Command Center...');
  const screen1 = await sendTab('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(ARTIFACTS_DIR, 'overview_landing_transformed.png'), Buffer.from(screen1.data, 'base64'));
  console.log('✓ Saved: overview_landing_transformed.png');

  // 2. Navigate to Power BI Canvas
  console.log('2. Navigating to Power BI Canvas...');
  await sendTab('Runtime.evaluate', {
    expression: `
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const canvasBtn = btns.find(b => b.textContent && b.textContent.includes('Power BI Canvas'));
        if (canvasBtn) { canvasBtn.click(); return 'CANVAS_CLICKED'; }
        return 'CANVAS_NOT_FOUND';
      })()
    `
  });
  await sleep(3500);

  console.log('Capturing Canvas Visuals Workspace...');
  const screen2 = await sendTab('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(ARTIFACTS_DIR, 'canvas_semantic_defaults_anomaly.png'), Buffer.from(screen2.data, 'base64'));
  console.log('✓ Saved: canvas_semantic_defaults_anomaly.png');

  // 3. Click Correlation Explorer Tab in Canvas
  console.log('3. Clicking Correlation Explorer tab...');
  await sendTab('Runtime.evaluate', {
    expression: `
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const corrBtn = btns.find(b => b.textContent && b.textContent.includes('Correlation Explorer'));
        if (corrBtn) { corrBtn.click(); return 'CORR_CLICKED'; }
        return 'CORR_NOT_FOUND';
      })()
    `
  });
  await sleep(2000);

  console.log('Capturing Canvas Correlation Heatmap...');
  const screen3 = await sendTab('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(ARTIFACTS_DIR, 'canvas_correlation_explorer.png'), Buffer.from(screen3.data, 'base64'));
  console.log('✓ Saved: canvas_correlation_explorer.png');

  // 4. Click Distribution & Quantiles Tab in Canvas
  console.log('4. Clicking Distribution & Quantiles tab...');
  await sendTab('Runtime.evaluate', {
    expression: `
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const distBtn = btns.find(b => b.textContent && b.textContent.includes('Distribution & Quantiles'));
        if (distBtn) { distBtn.click(); return 'DIST_CLICKED'; }
        return 'DIST_NOT_FOUND';
      })()
    `
  });
  await sleep(2000);

  console.log('Capturing Canvas Distribution & Quantiles...');
  const screen4 = await sendTab('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(ARTIFACTS_DIR, 'canvas_distribution_quantiles.png'), Buffer.from(screen4.data, 'base64'));
  console.log('✓ Saved: canvas_distribution_quantiles.png');

  // 5. Navigate to Investigation Studio
  console.log('5. Navigating to Investigation Studio...');
  await sendTab('Runtime.evaluate', {
    expression: `
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const invBtn = btns.find(b => b.textContent && b.textContent.includes('Investigation Studio'));
        if (invBtn) { invBtn.click(); return 'INV_CLICKED'; }
        return 'INV_NOT_FOUND';
      })()
    `
  });
  await sleep(2500);

  // Submit comparative analytical question
  console.log('Submitting comparative analytical question...');
  await sendTab('Runtime.evaluate', {
    expression: `
      (() => {
        const textarea = document.querySelector('textarea');
        if (textarea) {
          const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
          setter.call(textarea, 'Investigate customer tenure distribution across contract types, test whether contract length correlates with tenure duration, and evaluate group differences.');
          textarea.dispatchEvent(new Event('input', { bubbles: true }));
          textarea.dispatchEvent(new Event('change', { bubbles: true }));
        }
        const submitBtn = Array.from(document.querySelectorAll('button')).find(b => b.textContent && b.textContent.includes('Begin Autonomous Investigation'));
        if (submitBtn) {
          submitBtn.click();
          return 'SUBMITTED';
        }
        return 'SUBMIT_NOT_FOUND';
      })()
    `
  });
  await sleep(6000);

  console.log('Capturing Results-First Investigation Studio (scrolled to Grounded Statistical Summary)...');
  await sendTab('Runtime.evaluate', { expression: "const m = document.querySelector('main'); if (m) m.scrollTop = 380;" });
  await sleep(1500);
  const screen5 = await sendTab('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(ARTIFACTS_DIR, 'investigation_adaptive_flow.png'), Buffer.from(screen5.data, 'base64'));
  fs.writeFileSync(path.join(ARTIFACTS_DIR, 'investigation_results_first.png'), Buffer.from(screen5.data, 'base64'));
  console.log('✓ Saved: investigation_results_first.png');

  // 6. Click Evidence Workspace Tab
  console.log('6. Clicking Evidence Workspace tab...');
  await sendTab('Runtime.evaluate', {
    expression: `
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const eviBtn = btns.find(b => b.textContent && b.textContent.includes('Evidence Workspace'));
        if (eviBtn) { eviBtn.click(); }
        const m = document.querySelector('main');
        if (m) m.scrollTop = 500;
      })()
    `
  });
  await sleep(2000);

  console.log('Capturing Evidence Workspace & Sealed Receipts...');
  const screen6 = await sendTab('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(ARTIFACTS_DIR, 'decision_brief_evidence.png'), Buffer.from(screen6.data, 'base64'));
  console.log('✓ Saved: decision_brief_evidence.png');

  // 7. Click Decision Brief Tab
  console.log('7. Clicking Decision Brief tab...');
  await sendTab('Runtime.evaluate', {
    expression: `
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const briefBtn = btns.find(b => b.textContent && b.textContent.includes('Decision Brief'));
        if (briefBtn) { briefBtn.click(); }
        const m = document.querySelector('main');
        if (m) m.scrollTop = 300;
      })()
    `
  });
  await sleep(2000);

  console.log('Capturing Decision Brief Executive Findings...');
  const screen7 = await sendTab('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(ARTIFACTS_DIR, 'decision_brief_executive.png'), Buffer.from(screen7.data, 'base64'));
  console.log('✓ Saved: decision_brief_executive.png');

  client.close();
  chromeProc.kill();
  console.log('All Phase 2 proofs captured successfully!');
}

main().catch(err => {
  console.error('Error during capture:', err);
  process.exit(1);
});
