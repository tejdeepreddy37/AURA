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
          if (data.error) {
            console.error('CDP Error for ID', data.id, data.error);
            reject(data.error);
          } else resolve(data.result);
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
    if (this.ws) {
      this.ws.close();
    }
  }
}

async function main() {
  console.log('Launching headless Chrome with CDP for Phase 4.2 proof capture...');
  const chromeProc = spawn(CHROME_BIN, [
    '--headless=new',
    '--remote-debugging-port=9224',
    '--window-size=1440,960',
    '--disable-gpu',
    '--no-sandbox',
    '--disable-dev-shm-usage',
    'about:blank'
  ]);

  await sleep(2500);

  let versionData = null;
  for (let i = 0; i < 10; i++) {
    try {
      const res = await fetch('http://127.0.0.1:9224/json/version');
      versionData = await res.json();
      break;
    } catch {
      await sleep(500);
    }
  }

  if (!versionData || !versionData.webSocketDebuggerUrl) {
    chromeProc.kill();
    throw new Error('Failed to connect to Chrome debugging port 9224');
  }

  const client = new CDPClient(versionData.webSocketDebuggerUrl);
  await client.connect();

  const { targetId } = await client.send('Target.createTarget', { url: 'about:blank' });
  const { sessionId } = await client.send('Target.attachToTarget', { targetId, flatten: true });

  const sendTab = (method, params = {}) => {
    return client.send('Target.sendMessageToTarget', {
      sessionId,
      message: JSON.stringify({ id: ++client.id, method, params })
    }).then(() => {
      return new Promise((resolve) => {
        const handler = (msg) => {
          const parsed = JSON.parse(msg.data);
          if (parsed.params && parsed.params.sessionId === sessionId) {
            const inner = JSON.parse(parsed.params.message);
            if (inner.id === client.id) {
              client.ws.removeEventListener('message', handler);
              resolve(inner.result);
            }
          }
        };
        client.ws.addEventListener('message', handler);
      });
    });
  };

  await sendTab('Page.enable');
  await sendTab('Runtime.enable');
  await sendTab('Emulation.setDeviceMetricsOverride', {
    width: 1440,
    height: 960,
    deviceScaleFactor: 2,
    mobile: false
  });

  const evaluate = async (expression, awaitPromise = false) => {
    const res = await sendTab('Runtime.evaluate', {
      expression,
      returnByValue: true,
      awaitPromise
    });
    return res && res.result ? res.result.value : null;
  };

  const takeScreenshot = async (filename) => {
    const res = await sendTab('Page.captureScreenshot', { format: 'png', quality: 100 });
    const buffer = Buffer.from(res.data, 'base64');
    
    // Save to brain artifacts directory
    const artifactPath = path.join(ARTIFACTS_DIR, filename);
    fs.writeFileSync(artifactPath, buffer);
    console.log(`  ✓ Saved artifact: ${filename} (${buffer.length} bytes)`);

    // Also mirror to scratch/aura-ai/aura_review_evidence directory
    const reviewPath = path.join(REVIEW_EVIDENCE_DIR, filename);
    fs.writeFileSync(reviewPath, buffer);
  };

  const selectInvestigation = async (invId) => {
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
      if (res === 'LOADED') {
        console.log(`  ✓ Successfully loaded ${invId}`);
        await sleep(2500);
        return true;
      }
      await sleep(500);
    }
    return false;
  };

  try {
    console.log('Navigating to http://127.0.0.1:5173...');
    await sendTab('Page.navigate', { url: 'http://127.0.0.1:5173/' });
    await sleep(2500);

    // Authenticate
    const adminPassword = process.env.AURA_ADMIN_PASSWORD || process.env.AURA_SUPERADMIN_PASSWORD || "AuraAdmin2026!";
    await evaluate(`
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
    await sleep(600);
    await evaluate(`
      (() => {
        const submitBtn = document.querySelector('button[type="submit"]');
        if (submitBtn) submitBtn.click();
      })()
    `, false);
    await sleep(3000);

    // Navigate to Investigation Workspace
    await evaluate(`
      (() => {
        const navBtns = Array.from(document.querySelectorAll('aside button, nav button, button'));
        const target = navBtns.find(b => b.textContent && b.textContent.includes('Investigation Workspace'));
        if (target) target.click();
      })()
    `, false);
    await sleep(2000);

    // Load inv_2cb1db735328
    await selectInvestigation('inv_2cb1db735328');

    // 16_phase4_2_five_agents_execution_integrity.png: Full Timeline showing all 5 agents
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

    console.log('\nPhase 4.2 proof captured successfully!');
  } catch (err) {
    console.error('Error during proof capture:', err);
  } finally {
    client.close();
    chromeProc.kill();
  }
}

main();
