import { spawn } from 'child_process';
import fs from 'fs';
import path from 'path';

const ARTIFACTS_DIR = '/Users/ptejdeepreddy/.gemini/antigravity/brain/aa330ca1-ecc7-4429-9d5c-90b178a34d68';
const EVIDENCE_DIR = '/Users/ptejdeepreddy/.gemini/antigravity/scratch/aura-ai/aura_phase4_3_closure_evidence';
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

async function isPortHealthy(url) {
  try {
    const res = await fetch(url, { signal: AbortSignal.timeout(1000) });
    return res.status < 500;
  } catch {
    return false;
  }
}

async function main() {
  console.log('================================================================');
  console.log('  AURA PHASE 4.3 CLOSURE — LIVE BROWSER CDP SCREENSHOT GENERATOR');
  console.log('================================================================');

  fs.mkdirSync(ARTIFACTS_DIR, { recursive: true });
  fs.mkdirSync(EVIDENCE_DIR, { recursive: true });

  let backendProc = null;
  let frontendProc = null;

  // 1. Check and start backend
  const backendUp = await isPortHealthy('http://127.0.0.1:8000/docs');
  if (!backendUp) {
    console.log('Spawning backend uvicorn on port 8000...');
    backendProc = spawn(
      path.resolve('backend/venv/bin/python3'),
      ['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8000'],
      {
        cwd: path.resolve('.'),
        env: { ...process.env, PYTHONPATH: 'backend' }
      }
    );
    for (let i = 0; i < 40; i++) {
      await sleep(400);
      if (await isPortHealthy('http://127.0.0.1:8000/docs')) {
        console.log('  ✓ Backend server healthy on port 8000');
        break;
      }
    }
  } else {
    console.log('  ✓ Backend already healthy on port 8000');
  }

  // 2. Obtain valid admin JWT token
  let adminPassword = fs.readFileSync('vault/.dev_superadmin_secret', 'utf8').trim();
  const loginRes = await fetch('http://127.0.0.1:8000/api/v1/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      username: 'admin',
      password: adminPassword
    })
  });
  if (!loginRes.ok) {
    throw new Error(`Login endpoint failed: ${loginRes.status}`);
  }
  const loginData = await loginRes.json();
  const adminToken = loginData.access_token;
  console.log('  ✓ Acquired fresh admin JWT token (len:', adminToken.length, ')');

  // 3. Check and start frontend
  const frontendUp = await isPortHealthy('http://127.0.0.1:5173/');
  if (!frontendUp) {
    console.log('Spawning frontend vite dev server on port 5173...');
    frontendProc = spawn('npm', ['run', 'dev', '--', '--host', '127.0.0.1', '--port', '5173'], {
      cwd: path.resolve('frontend')
    });
    for (let i = 0; i < 40; i++) {
      await sleep(400);
      if (await isPortHealthy('http://127.0.0.1:5173/')) {
        console.log('  ✓ Frontend server healthy on port 5173');
        break;
      }
    }
  } else {
    console.log('  ✓ Frontend already healthy on port 5173');
  }

  // 4. Launch headless Chrome with CDP
  console.log('Launching headless Chrome on port 9225...');
  const tmpDir = path.join(process.cwd(), '.chrome_tmp_closure');
  fs.mkdirSync(tmpDir, { recursive: true });

  const chromeProc = spawn(CHROME_BIN, [
    '--headless=new',
    '--remote-debugging-port=9225',
    `--user-data-dir=${tmpDir}`,
    '--disable-gpu',
    '--no-sandbox',
    '--window-size=1440,1100',
  ], { stdio: 'ignore' });

  let wsUrl = null;
  for (let i = 0; i < 30; i++) {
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

  async function takeScreenshot(filename, altFilename = null) {
    const res = await sendTab('Page.captureScreenshot', { format: 'png' });
    const buffer = Buffer.from(res.data, 'base64');
    
    fs.writeFileSync(path.join(ARTIFACTS_DIR, filename), buffer);
    fs.writeFileSync(path.join(EVIDENCE_DIR, filename), buffer);
    if (altFilename) {
      fs.writeFileSync(path.join(ARTIFACTS_DIR, altFilename), buffer);
      fs.writeFileSync(path.join(EVIDENCE_DIR, altFilename), buffer);
    }
    console.log(`  ✓ Saved screenshot: ${filename} (${buffer.length} bytes)`);
  }

  async function clickNav(label) {
    console.log(`Navigating to workspace: ${label}...`);
    await evaluate(`
      (() => {
        const navBtns = Array.from(document.querySelectorAll('aside nav button'));
        const target = navBtns.find(b => b.textContent && b.textContent.toLowerCase().includes('${label.toLowerCase()}'));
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
    // Navigate to frontend
    console.log('Navigating to http://127.0.0.1:5173...');
    await sendTab('Page.navigate', { url: 'http://127.0.0.1:5173/' });
    await sleep(2000);

    // Inject token directly into localStorage and reload
    console.log('Injecting authenticated admin session into browser...');
    await evaluate(`
      localStorage.setItem('aura_token', ${JSON.stringify(adminToken)});
      sessionStorage.removeItem('aura_token');
    `, false);
    await sendTab('Page.navigate', { url: 'http://127.0.0.1:5173/' });
    await sleep(3500);

    const hasSidebar = await evaluate(`!!document.querySelector('aside')`);
    console.log('Authenticated sidebar visible:', hasSidebar);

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

    // 6. Governance
    console.log('\n--- Capturing 06_governance.png ---');
    await clickNav('Governance');
    await takeScreenshot('06_governance.png');

    // 7. Tokyo Weather Out-of-Domain Rejection (Scenario D: HALTED)
    console.log('\n--- Capturing 07_tokyo_weather_halted.png ---');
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
          setReactTextarea(textarea, 'Predict tomorrow rainfall in Tokyo and analyze atmospheric barometric pressure.');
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
    await sleep(3500);
    await takeScreenshot('07_tokyo_weather_halted.png', '07_tokyo_weather_rejection.png');

    // Execute Outlier Investigation on backend and load into UI
    console.log('\n--- Executing Phase 4.3 Adaptive Outlier Sensitivity Investigation ---');
    const startInvRes = await fetch('http://127.0.0.1:8000/api/v1/investigations/start', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${adminToken}`
      },
      body: JSON.stringify({
        dataset_id: 'ds_793e41ba5b43',
        objective: 'Audit extreme outlier impact and tenure sensitivity on customer churn.',
        max_steps: 12,
        max_adaptive_steps: 4
      })
    });
    const invData = await startInvRes.json();
    console.log('Executed investigation ID:', invData.investigation_id);

    await evaluate(`
      (async () => {
        if (typeof window.__loadInvestigation === 'function') {
          await window.__loadInvestigation('${invData.investigation_id}');
        }
      })()
    `, true);
    await sleep(3000);

    // 8. Adaptive Decision Traces (Execution Timeline)
    console.log('\n--- Capturing 08_adaptive_decision_traces.png ---');
    await evaluate(`
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const timelineBtn = btns.find(b => b.textContent && b.textContent.includes('Execution Timeline'));
        if (timelineBtn) timelineBtn.click();
        window.scrollTo({ top: 0, behavior: 'instant' });
      })()
    `, false);
    await sleep(2500);
    await takeScreenshot('08_adaptive_decision_traces.png', '08_phase4_3_adaptive_decision_traces.png');

    // 9. Structured 16-Section Decision Brief
    console.log('\n--- Capturing 09_reproducible_brief.png ---');
    await evaluate(`
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const briefBtn = btns.find(b => b.textContent && b.textContent.includes('Decision Brief'));
        if (briefBtn) briefBtn.click();
        window.scrollTo({ top: 0, behavior: 'instant' });
      })()
    `, false);
    await sleep(2500);
    await takeScreenshot('09_reproducible_brief.png', '09_phase4_3_reproducible_brief.png');

    console.log('\n================================================================');
    console.log('  ALL 9 LIVE CDP SCREENSHOTS CAPTURED AND ARCHIVED SUCCESSFULLY');
    console.log('================================================================');

  } catch (err) {
    console.error('Error during proof capture:', err);
  } finally {
    client.close();
    chromeProc.kill();
    if (backendProc) backendProc.kill();
    if (frontendProc) frontendProc.kill();
  }
}

main();
