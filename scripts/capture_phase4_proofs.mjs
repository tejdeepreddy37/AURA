import { spawn } from 'child_process';
import fs from 'fs';
import path from 'path';

const ARTIFACTS_DIR = '/Users/ptejdeepreddy/.gemini/antigravity/brain/aa330ca1-ecc7-4429-9d5c-90b178a34d68';
const REVIEW_EVIDENCE_DIR = '/Users/ptejdeepreddy/.gemini/antigravity/scratch/aura-ai/aura_review_evidence';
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
  console.log('Launching headless Chrome with CDP for Phase 4 proof capture...');
  const tmpDir = path.join(process.cwd(), '.chrome_tmp_phase4');
  fs.mkdirSync(tmpDir, { recursive: true });

  const chromeProc = spawn(CHROME_BIN, [
    '--headless=new',
    '--remote-debugging-port=9223',
    `--user-data-dir=${tmpDir}`,
    '--disable-gpu',
    '--no-sandbox',
    '--window-size=1440,1050',
  ], { stdio: 'ignore' });

  let wsUrl = null;
  for (let i = 0; i < 25; i++) {
    await sleep(300);
    try {
      const res = await fetch('http://127.0.0.1:9223/json/version');
      if (res.ok) {
        const data = await res.json();
        wsUrl = data.webSocketDebuggerUrl;
        break;
      }
    } catch {}
  }

  if (!wsUrl) {
    chromeProc.kill();
    throw new Error('Failed to connect to Chrome debugging port 9223');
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
    height: 1050,
    deviceScaleFactor: 1,
    mobile: false,
  });

  async function evaluate(expr) {
    const res = await sendTab('Runtime.evaluate', { expression: expr, returnByValue: true });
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

    // Also copy to review evidence directory
    fs.mkdirSync(REVIEW_EVIDENCE_DIR, { recursive: true });
    const reviewPath = path.join(REVIEW_EVIDENCE_DIR, filename);
    fs.writeFileSync(reviewPath, buffer);

    console.log(`  ✓ Saved screenshot: ${filename} (${buffer.length} bytes)`);
  }

  try {
    console.log('Navigating to http://127.0.0.1:5173...');
    await sendTab('Page.navigate', { url: 'http://127.0.0.1:5173/' });
    await sleep(2500);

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
          setReactInputValue(pwInput, 'AuraAdmin2026!');
          submitBtn.click();
          return 'LOGGING_IN';
        }
        return 'ALREADY_LOGGED_IN';
      })()
    `);
    console.log('Login result:', loginResult);
    await sleep(3500);

    // Navigate to Investigation Workspace
    console.log('Navigating to Investigation Workspace...');
    await evaluate(`
      (() => {
        const navBtns = Array.from(document.querySelectorAll('aside button, nav button, button'));
        const target = navBtns.find(b => b.textContent && b.textContent.includes('Investigation Workspace'));
        if (target) target.click();
      })()
    `);
    await sleep(2000);

    // Open composer if not already open
    console.log('Opening Investigation Composer...');
    await evaluate(`
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const newBtn = btns.find(b => b.textContent && b.textContent.includes('New Investigation'));
        if (newBtn) newBtn.click();
      })()
    `);
    await sleep(800);

    // Set Objective for SaaS Churn Investigation
    console.log('Setting SaaS churn objective...');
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
          setReactTextarea(textarea, 'Investigate what distinguishes high-churn customers, identify primary drivers, test competing explanations, and recommend actions.');
        }
      })()
    `);
    await sleep(500);

    // Click Begin Autonomous Investigation
    console.log('Clicking Begin Autonomous Investigation...');
    await evaluate(`
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const startBtn = btns.find(b => b.textContent && b.textContent.includes('Begin Autonomous Investigation'));
        if (startBtn) startBtn.click();
      })()
    `);

    console.log('Waiting for investigation execution (Orchestrator, Data Intelligence, ML, Reasoning, Evidence)...');
    await sleep(5000);

    // 1. Screenshot 1: Decision Brief with Competing Hypotheses & Executive Conclusion
    console.log('\n--- Capturing Screenshot: 08_phase4_investigation_brief.png ---');
    await evaluate(`
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const briefBtn = btns.find(b => b.textContent && b.textContent.includes('Decision Brief'));
        if (briefBtn) briefBtn.click();
      })()
    `);
    await sleep(1000);
    await takeScreenshot('08_phase4_investigation_brief.png');

    // 2. Screenshot 2: Execution Timeline with 5-Agent Swarm and Adaptive Evidence Branch
    console.log('\n--- Capturing Screenshot: 09_phase4_adaptive_timeline.png ---');
    await evaluate(`
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const timelineBtn = btns.find(b => b.textContent && b.textContent.includes('Execution Timeline'));
        if (timelineBtn) timelineBtn.click();
      })()
    `);
    await sleep(1000);
    await evaluate(`
      (() => {
        const allSpans = Array.from(document.querySelectorAll('span'));
        const adaptiveBadge = allSpans.find(s => s.textContent && s.textContent.includes('ADAPTIVE EVIDENCE-DRIVEN BRANCH'));
        if (adaptiveBadge) {
          adaptiveBadge.scrollIntoView({ behavior: 'instant', block: 'center' });
        } else {
          window.scrollTo({ top: 360, behavior: 'instant' });
        }
      })()
    `);
    await sleep(800);
    await takeScreenshot('09_phase4_adaptive_timeline.png');

    // 3. Screenshot 3: Evidence Workspace with Cryptographic SHA-256 Seals
    console.log('\n--- Capturing Screenshot: 10_phase4_evidence_workspace.png ---');
    await evaluate(`
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const evidenceBtn = btns.find(b => b.textContent && b.textContent.includes('Evidence Workspace'));
        if (evidenceBtn) {
          evidenceBtn.click();
          evidenceBtn.scrollIntoView({ behavior: 'instant', block: 'start' });
        }
      })()
    `);
    await sleep(1200);
    await takeScreenshot('10_phase4_evidence_workspace.png');

    // 4. Screenshot 4: Out-of-Domain Boundary Rejection (Tokyo weather forecast)
    console.log('\n--- Testing & Capturing Out-of-Domain Rejection ---');
    await evaluate(`
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const newBtn = btns.find(b => b.textContent && b.textContent.includes('New Investigation'));
        if (newBtn) newBtn.click();
      })()
    `);
    await sleep(800);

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
    `);
    await sleep(500);

    await evaluate(`
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const startBtn = btns.find(b => b.textContent && b.textContent.includes('Begin Autonomous Investigation'));
        if (startBtn) startBtn.click();
      })()
    `);
    await sleep(2500);
    await takeScreenshot('11_phase4_tokyo_weather_rejection.png');

    console.log('\n================================================================');
    console.log('  ALL 4 PHASE 4 SCREENSHOTS CAPTURED AND ARCHIVED SUCCESSFULLY');
    console.log('================================================================');

  } catch (err) {
    console.error('Error during proof capture:', err);
  } finally {
    client.close();
    chromeProc.kill();
  }
}

main();
