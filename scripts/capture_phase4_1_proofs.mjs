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
  console.log('Launching headless Chrome with CDP for Phase 4.1 proof capture...');
  const tmpDir = path.join(process.cwd(), '.chrome_tmp_phase4_1');
  fs.mkdirSync(tmpDir, { recursive: true });

  const chromeProc = spawn(CHROME_BIN, [
    '--headless=new',
    '--remote-debugging-port=9223',
    `--user-data-dir=${tmpDir}`,
    '--disable-gpu',
    '--no-sandbox',
    '--window-size=1440,1100',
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

    // Also copy to review evidence directory
    fs.mkdirSync(REVIEW_EVIDENCE_DIR, { recursive: true });
    const reviewPath = path.join(REVIEW_EVIDENCE_DIR, filename);
    fs.writeFileSync(reviewPath, buffer);

    console.log(`  ✓ Saved screenshot: ${filename} (${buffer.length} bytes)`);
  }

  async function selectInvestigation(invId) {
    console.log(`Selecting investigation: ${invId}...`);
    for (let i = 0; i < 20; i++) {
      const res = await evaluate(`
        (async () => {
          if (typeof window.__loadInvestigation === 'function') {
            const result = await window.__loadInvestigation('${invId}');
            return result ? 'LOADED' : 'FAILED_API';
          }
          return 'WAITING_FOR_FN';
        })()
      `, true);
      console.log(`  Attempt ${i+1}: ${res}`);
      if (res === 'LOADED') {
        console.log(`  ✓ Successfully loaded ${invId} via window.__loadInvestigation`);
        await sleep(2500);
        return true;
      }
      await sleep(500);
    }
    console.warn(`  Warning: Could not load ${invId}`);
    return false;
  }

  try {
    console.log('Navigating to http://127.0.0.1:5173...');
    await sendTab('Page.navigate', { url: 'http://127.0.0.1:5173/' });
    await sleep(2500);

    // Authenticate as Admin
    console.log('Authenticating as admin...');
    const adminPassword = process.env.AURA_ADMIN_PASSWORD || process.env.AURA_SUPERADMIN_PASSWORD || "AuraAdmin2026!";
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
        if (idInput && pwInput) {
          setReactInputValue(idInput, 'admin');
          setReactInputValue(pwInput, ${JSON.stringify(adminPassword)});
          return 'INPUTS_SET';
        }
        return 'ALREADY_LOGGED_IN';
      })()
    `, false);
    console.log('Login inputs set result:', loginResult);
    if (loginResult === 'INPUTS_SET') {
      await sleep(600);
      const submitRes = await evaluate(`
        (() => {
          const submitBtn = document.querySelector('button[type="submit"]');
          if (submitBtn) {
            submitBtn.click();
            return 'SUBMIT_CLICKED';
          }
          return 'BUTTON_NOT_FOUND';
        })()
      `, false);
      console.log('Submit button clicked:', submitRes);
      await sleep(3500);
    }

    // Navigate to Investigation Workspace
    console.log('Navigating to Investigation Workspace...');
    const navResult = await evaluate(`
      (() => {
        const navBtns = Array.from(document.querySelectorAll('aside button, nav button, button'));
        const target = navBtns.find(b => b.textContent && b.textContent.includes('Investigation Workspace'));
        if (target) {
          target.click();
          return 'CLICKED_NAV';
        }
        return 'NAV_NOT_FOUND: ' + navBtns.map(b => b.textContent.trim()).slice(0, 10).join(' | ');
      })()
    `, false);
    console.log('Nav result:', navResult);
    await sleep(2500);

    // -------------------------------------------------------------
    // Part 1: Select Investigation 1 (inv_2cb1db735328)
    // -------------------------------------------------------------
    const loaded1 = await selectInvestigation('inv_2cb1db735328');
    if (!loaded1) {
      throw new Error('Failed to load inv_2cb1db735328');
    }

    // 1. Screenshot 12: Decision Brief with Statistical Metrics & Hypotheses
    console.log('\n--- Capturing Screenshot: 12_phase4_1_decision_brief_statistical.png ---');
    await evaluate(`
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const briefBtn = btns.find(b => b.textContent && b.textContent.includes('Decision Brief'));
        if (briefBtn) briefBtn.click();
        window.scrollTo({ top: 0, behavior: 'instant' });
      })()
    `, false);
    await sleep(1500);
    await takeScreenshot('12_phase4_1_decision_brief_statistical.png');

    // 2. Screenshot 13: Execution Timeline with 5 Adaptive Iterations
    console.log('\n--- Capturing Screenshot: 13_phase4_1_adaptive_timeline_5steps.png ---');
    await evaluate(`
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const timelineBtn = btns.find(b => b.textContent && b.textContent.includes('Execution Timeline'));
        if (timelineBtn) timelineBtn.click();
      })()
    `, false);
    await sleep(1000);
    await evaluate(`
      (() => {
        const allSpans = Array.from(document.querySelectorAll('span'));
        const adaptiveBadge = allSpans.find(s => s.textContent && s.textContent.includes('ADAPTIVE EVIDENCE-DRIVEN BRANCH'));
        if (adaptiveBadge) {
          adaptiveBadge.scrollIntoView({ behavior: 'instant', block: 'center' });
        } else {
          window.scrollTo({ top: 380, behavior: 'instant' });
        }
      })()
    `, false);
    await sleep(1000);
    await takeScreenshot('13_phase4_1_adaptive_timeline_5steps.png');

    // 3. Screenshot 14: Evidence Workspace with Provenance & Statistical Badges
    console.log('\n--- Capturing Screenshot: 14_phase4_1_evidence_provenance.png ---');
    await evaluate(`
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const evidenceBtn = btns.find(b => b.textContent && b.textContent.includes('Evidence Workspace'));
        if (evidenceBtn) {
          evidenceBtn.click();
          evidenceBtn.scrollIntoView({ behavior: 'instant', block: 'start' });
        }
      })()
    `, false);
    await sleep(1500);
    await takeScreenshot('14_phase4_1_evidence_provenance.png');

    // -------------------------------------------------------------
    // Part 2: Select Investigation 3 (inv_a1bb718fc7bc)
    // -------------------------------------------------------------
    const loaded3 = await selectInvestigation('inv_a1bb718fc7bc');
    if (!loaded3) {
      throw new Error('Failed to load inv_a1bb718fc7bc');
    }

    // 4. Screenshot 15: Outlier Sensitivity Analysis showing CUST-10000 (tenure_months=999.0)
    console.log('\n--- Capturing Screenshot: 15_phase4_1_outlier_sensitivity_cust10000.png ---');
    await evaluate(`
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const evidenceBtn = btns.find(b => b.textContent && b.textContent.includes('Evidence Workspace'));
        if (evidenceBtn) {
          evidenceBtn.click();
        }
      })()
    `, false);
    await sleep(1000);
    await evaluate(`
      (() => {
        // Find card or section mentioning CUST-10000 or Outlier Sensitivity
        const allText = Array.from(document.querySelectorAll('*'));
        const target = allText.find(el => el.textContent && (el.textContent.includes('CUST-10000') || el.textContent.includes('OUTLIER_SENSITIVITY_ANALYSIS')));
        if (target) {
          target.scrollIntoView({ behavior: 'instant', block: 'center' });
        }
      })()
    `, false);
    await sleep(1200);
    await takeScreenshot('15_phase4_1_outlier_sensitivity_cust10000.png');

    // 5. Screenshot 16: Phase 4.2 Five Canonical Agents Execution Integrity
    console.log('\n--- Capturing Screenshot: 16_phase4_2_five_agents_execution_integrity.png ---');
    await evaluate(`
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const timelineBtn = btns.find(b => b.textContent && b.textContent.includes('Execution Timeline'));
        if (timelineBtn) timelineBtn.click();
        window.scrollTo({ top: 0, behavior: 'instant' });
      })()
    `, false);
    await sleep(1500);
    await takeScreenshot('16_phase4_2_five_agents_execution_integrity.png');

    console.log('\n================================================================');
    console.log('  ALL PHASE 4.1 & 4.2 SCREENSHOTS CAPTURED AND ARCHIVED SUCCESSFULLY');
    console.log('================================================================');

  } catch (err) {
    console.error('Error during proof capture:', err);
  } finally {
    client.close();
    chromeProc.kill();
  }
}

main();
