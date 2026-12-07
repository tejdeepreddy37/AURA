import { spawn } from 'child_process';
import fs from 'fs';
import path from 'path';

const ARTIFACTS_DIR = '/Users/ptejdeepreddy/.gemini/antigravity/brain/aa330ca1-ecc7-4429-9d5c-90b178a34d68';
const CHROME_BIN = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const ADMIN_TOKEN = process.env.AURA_ADMIN_TOKEN || '';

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
  console.log('Launching headless Chrome with CDP...');
  const tmpDir = path.join('/tmp', `aura-chrome-${Date.now()}`);
  fs.mkdirSync(tmpDir, { recursive: true });

  const chromeProc = spawn(CHROME_BIN, [
    '--headless=new',
    '--remote-debugging-port=9222',
    `--user-data-dir=${tmpDir}`,
    '--disable-gpu',
    '--no-sandbox',
    '--window-size=1440,900',
  ], { stdio: 'ignore' });

  // Wait for remote debugging to open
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

  // Create new target/tab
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

  // Navigate to app
  console.log('Navigating to http://127.0.0.1:5173...');
  await sendTab('Page.navigate', { url: 'http://127.0.0.1:5173/' });
  await sleep(2000);

  // Perform authentic form login
  console.log('Submitting login credentials via DOM form...');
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
        return 'FORM_NOT_FOUND';
      })()
    `
  });

  // Wait for authenticated workspace to load
  await sleep(4000);

  // 1. Capture Overview Landing Dashboard
  console.log('Capturing transformed Overview Landing View...');
  const screen1 = await sendTab('Page.captureScreenshot', { format: 'png' });
  const path1 = path.join(ARTIFACTS_DIR, 'overview_landing_transformed.png');
  fs.writeFileSync(path1, Buffer.from(screen1.data, 'base64'));
  console.log('✓ Saved:', path1);

  // 2. Navigate to Power BI Canvas
  console.log('Navigating to Power BI Canvas view...');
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

  console.log('Capturing Power BI Canvas View...');
  const screen2 = await sendTab('Page.captureScreenshot', { format: 'png' });
  const path2 = path.join(ARTIFACTS_DIR, 'canvas_semantic_defaults_anomaly.png');
  fs.writeFileSync(path2, Buffer.from(screen2.data, 'base64'));
  console.log('✓ Saved:', path2);

  // 3. Navigate to Investigation Studio
  console.log('Navigating to Investigation Studio view...');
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

  // Submit autonomous investigation to demonstrate full execution flow
  console.log('Executing autonomous investigation...');
  await sendTab('Runtime.evaluate', {
    expression: `
      (() => {
        const textarea = document.querySelector('textarea');
        if (textarea) {
          const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
          setter.call(textarea, 'Investigate customer tenure distribution, evaluate group differences across contract types, test plausible explanations, and recommend what should be investigated next.');
          textarea.dispatchEvent(new Event('input', { bubbles: true }));
          textarea.dispatchEvent(new Event('change', { bubbles: true }));
        }
        const submitBtn = Array.from(document.querySelectorAll('button')).find(b => b.textContent && b.textContent.includes('Begin Autonomous Investigation'));
        if (submitBtn) {
          submitBtn.click();
          return 'INVESTIGATION_SUBMITTED';
        }
        return 'SUBMIT_BTN_NOT_FOUND';
      })()
    `
  });

  // Wait for 5 canonical agents & adaptive follow-up to complete
  await sleep(5000);

  console.log('Capturing Investigation Studio View with completed adaptive flow...');
  const screen3 = await sendTab('Page.captureScreenshot', { format: 'png' });
  const path3 = path.join(ARTIFACTS_DIR, 'investigation_adaptive_flow.png');
  fs.writeFileSync(path3, Buffer.from(screen3.data, 'base64'));
  console.log('✓ Saved:', path3);

  // Clean up
  client.close();
  chromeProc.kill();
  console.log('All screenshots captured successfully.');
}

main().catch(err => {
  console.error('Error during screenshot capture:', err);
  process.exit(1);
});
