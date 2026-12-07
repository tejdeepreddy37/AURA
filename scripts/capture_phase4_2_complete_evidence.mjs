import { spawn } from 'child_process';
import fs from 'fs';
import path from 'path';

const ARTIFACTS_DIR = '/Users/ptejdeepreddy/.gemini/antigravity/brain/aa330ca1-ecc7-4429-9d5c-90b178a34d68';
const REVIEW_FINAL_DIR = '/Users/ptejdeepreddy/.gemini/antigravity/scratch/aura-ai/aura_review_evidence_phase4_2_final';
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
  console.log('Launching headless Chrome with CDP for complete Phase 4.2 evidence capture...');
  const tmpDir = path.join(process.cwd(), '.chrome_tmp_phase4_2_final');
  fs.mkdirSync(tmpDir, { recursive: true });
  fs.mkdirSync(REVIEW_FINAL_DIR, { recursive: true });

  const chromeProc = spawn(CHROME_BIN, [
    '--headless=new',
    '--remote-debugging-port=9225',
    `--user-data-dir=${tmpDir}`,
    '--disable-gpu',
    '--no-sandbox',
    '--window-size=1440,1100',
  ], { stdio: 'ignore' });

  let wsUrl = null;
  for (let i = 0; i < 25; i++) {
    await sleep(300);
    try {
      const res = await fetch('http://127.0.0.1:9225/json/version');
      if (res.ok) {
        const data = await res.json();
        wsUrl = data.webSocketDebuggerUrl;
        break;
      }
    } catch {}
  }

  if (!wsUrl) {
    chromeProc.kill();
    throw new Error('Failed to connect to Chrome debugging port 9225');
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
    height: 1100,
    deviceScaleFactor: 1,
    mobile: false,
  });

  async function evaluate(expr, awaitPromise = true) {
    const res = await sendTab('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise });
    if (res.exceptionDetails) {
      console.error('Eval error:', res.exceptionDetails);
    }
    return res.result?.value;
  }

  async function takeScreenshot(filename) {
    const res = await sendTab('Page.captureScreenshot', { format: 'png' });
    const buffer = Buffer.from(res.data, 'base64');
    
    // Save to artifacts directory
    const artifactPath = path.join(ARTIFACTS_DIR, filename);
    fs.writeFileSync(artifactPath, buffer);

    // Save to final review evidence directory
    const reviewPath = path.join(REVIEW_FINAL_DIR, filename);
    fs.writeFileSync(reviewPath, buffer);

    console.log(`  ✓ Saved screenshot: ${filename} (${buffer.length} bytes)`);
  }

  async function clickNav(text) {
    console.log(`Navigating to: ${text}...`);
    await evaluate(`
      (() => {
        const navBtns = Array.from(document.querySelectorAll('aside button, nav button, button'));
        const target = navBtns.find(b => b.textContent && b.textContent.toLowerCase().includes('${text.toLowerCase()}'));
        if (target) {
          target.click();
          return true;
        }
        return false;
      })()
    `, false);
    await sleep(2500);
  }

  try {
    console.log('Navigating to http://127.0.0.1:5173...');
    await sendTab('Page.navigate', { url: 'http://127.0.0.1:5173/' });
    await sleep(2500);

    // Read admin password dynamically
    let adminPassword = process.env.AURA_ADMIN_PASSWORD || process.env.AURA_SUPERADMIN_PASSWORD;
    if (!adminPassword && fs.existsSync('vault/.dev_superadmin_secret')) {
      adminPassword = fs.readFileSync('vault/.dev_superadmin_secret', 'utf8').trim();
    }
    console.log('Admin password resolved (length):', adminPassword ? adminPassword.length : 0);

    // Authenticate as Admin
    console.log('Authenticating as admin...');
    const loginResult = await evaluate(`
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
          setReactInputValue(pwInput, ${JSON.stringify(adminPassword)});
          submitBtn.click();
          return 'LOGGING_IN';
        }
        return 'ALREADY_LOGGED_IN';
      })()
    `, false);
    console.log('Login result:', loginResult);
    await sleep(3500);

    // 1. Overview Workspace
    console.log('\n--- Capturing 01_overview.png ---');
    await clickNav('Overview');
    await takeScreenshot('01_overview.png');

    // 2. Investigation Workspace
    console.log('\n--- Capturing 02_investigation_workspace.png ---');
    await clickNav('Investigation Workspace');
    await takeScreenshot('02_investigation_workspace.png');

    // 3. Data Workspace
    console.log('\n--- Capturing 03_data_workspace.png ---');
    await clickNav('Data Workspace');
    await takeScreenshot('03_data_workspace.png');

    // 4. Analytics & Modelling
    console.log('\n--- Capturing 04_analytics_modelling.png ---');
    await clickNav('Analytics');
    await takeScreenshot('04_analytics_modelling.png');

    // 5. Findings & Reports
    console.log('\n--- Capturing 05_findings_reports.png ---');
    await clickNav('Findings');
    await takeScreenshot('05_findings_reports.png');

    // 6. Governance & Audit
    console.log('\n--- Capturing 06_governance.png ---');
    await clickNav('Governance');
    await takeScreenshot('06_governance.png');

    // 7. Tokyo weather out-of-domain rejection
    console.log('\n--- Capturing 11_phase4_tokyo_weather_rejection.png ---');
    await clickNav('Investigation Workspace');
    await evaluate(`
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const newBtn = btns.find(b => b.textContent && b.textContent.includes('New Investigation'));
        if (newBtn) newBtn.click();
      })()
    `, false);
    await sleep(1000);

    await evaluate(`
      (() => {
        function setReactTextarea(textarea, value) {
          const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
          setter.call(textarea, value);
          textarea.dispatchEvent(new Event('input', { bubbles: true }));
          textarea.dispatchEvent(new Event('change', { bubbles: true }));
        }

        const textarea = document.querySelector('textarea');
        if (textarea) {
          setReactTextarea(textarea, 'Tokyo weather forecast next weekend');
        }
      })()
    `, false);
    await sleep(600);

    await evaluate(`
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const startBtn = btns.find(b => b.textContent && b.textContent.includes('Begin Autonomous Investigation'));
        if (startBtn) startBtn.click();
      })()
    `, false);
    await sleep(3000);
    await takeScreenshot('11_phase4_tokyo_weather_rejection.png');

    // 8. Five canonical agents execution integrity timeline
    console.log('\n--- Capturing 16_phase4_2_five_agents_execution_integrity.png ---');
    // Load inv_2cb1db735328
    for (let i = 0; i < 20; i++) {
      const res = await evaluate(`
        (async () => {
          if (typeof window.__loadInvestigation === 'function') {
            const result = await window.__loadInvestigation('inv_2cb1db735328');
            return result ? 'LOADED' : 'FAILED_API';
          }
          return 'WAITING_FOR_FN';
        })()
      `, true);
      if (res === 'LOADED') {
        console.log('  ✓ Loaded inv_2cb1db735328');
        break;
      }
      await sleep(500);
    }
    await sleep(2500);

    await evaluate(`
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const timelineBtn = btns.find(b => b.textContent && b.textContent.includes('Execution Timeline'));
        if (timelineBtn) timelineBtn.click();
        window.scrollTo({ top: 0, behavior: 'instant' });
      })()
    `, false);
    await sleep(2000);
    await takeScreenshot('16_phase4_2_five_agents_execution_integrity.png');

    console.log('\n================================================================');
    console.log('  ALL 8 SCREENSHOTS CAPTURED AND ARCHIVED SUCCESSFULLY');
    console.log('================================================================');

  } catch (err) {
    console.error('Error during proof capture:', err);
  } finally {
    client.close();
    chromeProc.kill();
  }
}

main();
