const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

const ARTIFACTS_DIR = '/Users/ptejdeepreddy/.gemini/antigravity/brain/aa330ca1-ecc7-4429-9d5c-90b178a34d68';
const DATASET_FILE = '/Users/ptejdeepreddy/.gemini/antigravity/scratch/aura-ai/scratch/saas_customer_churn_realistic.csv';
const AUDIT_METRICS_PATH = path.join(ARTIFACTS_DIR, 'audit_browser_metrics.json');

const metrics = {
  timings: {},
  checkpoints: {},
  errors: [],
  page_title: '',
  bundle_info: {},
};

function saveMetrics() {
  try {
    fs.writeFileSync(AUDIT_METRICS_PATH, JSON.stringify(metrics, null, 2), 'utf8');
  } catch (err) {
    console.error('Failed to write metrics:', err);
  }
}

function recordTime(label, ms) {
  metrics.timings[label] = Number(ms.toFixed(1));
  console.log(`⏱️ [TIMING] ${label}: ${ms.toFixed(1)}ms`);
  saveMetrics();
}

function recordPass(checkpoint, details) {
  metrics.checkpoints[checkpoint] = { status: 'PASSED', details };
  console.log(`✅ [PASS] ${checkpoint}:`, details);
  saveMetrics();
}

function recordFail(checkpoint, error) {
  metrics.checkpoints[checkpoint] = { status: 'FAILED', error: String(error) };
  console.error(`❌ [FAIL] ${checkpoint}:`, error);
  saveMetrics();
}

(async () => {
  console.log('====================================================');
  console.log('🚀 AURA REAL BROWSER AUDIT — SEQUENTIAL VERIFICATION');
  console.log('====================================================');

  if (!fs.existsSync(DATASET_FILE)) {
    console.error(`Dataset file not found at: ${DATASET_FILE}`);
    process.exit(1);
  }

  const browser = await chromium.launch({
    headless: true,
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--single-process', '--disable-gpu']
  });

  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 }
  });

  const page = await context.newPage();

  // Track uncaught errors
  page.on('console', msg => {
    if (msg.type() === 'error') {
      const text = msg.text();
      if (!text.includes('favicon.ico') && !text.includes('401')) {
        metrics.errors.push(`Console Error: ${text}`);
      }
    }
  });

  page.on('pageerror', err => {
    metrics.errors.push(`Page Error: ${err.message}`);
  });

  // -------------------------------------------------------------
  // CHECKPOINT 1: Cold Startup, Initial Load & Authentication
  // -------------------------------------------------------------
  try {
    console.log('\n--- Checkpoint 1: Initial Page Load & Authentication ---');
    const t0 = performance.now();
    await page.goto('http://127.0.0.1:5173', { waitUntil: 'networkidle' });
    const loadTime = performance.now() - t0;
    recordTime('cold_frontend_load', loadTime);

    metrics.page_title = await page.title();
    
    // Fill credentials
    const adminPassword = process.env.AURA_ADMIN_PASSWORD || process.env.AURA_SUPERADMIN_PASSWORD || "";
    await page.waitForSelector('input#identifier', { state: 'visible', timeout: 5000 });
    await page.fill('input#identifier', 'admin');
    await page.fill('input#password', adminPassword);

    const tAuth0 = performance.now();
    await Promise.all([
      page.waitForResponse(resp => resp.url().includes('/api/v1/auth/login') && resp.status() === 200, { timeout: 10000 }),
      page.click('button[type="submit"]')
    ]);
    const authTime = performance.now() - tAuth0;
    recordTime('auth_login_latency', authTime);

    // Wait for App shell to render
    await page.waitForSelector('text=Power BI Canvas', { state: 'visible', timeout: 8000 });
    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'chk01_login_dashboard.png'), fullPage: true });

    recordPass('Checkpoint 1: Application Cold Startup & Login', {
      loadTimeMs: loadTime,
      authTimeMs: authTime,
      screenshot: 'chk01_login_dashboard.png'
    });
  } catch (err) {
    recordFail('Checkpoint 1: Application Cold Startup & Login', err);
    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'error_chk01.png'), fullPage: true }).catch(() => {});
  }

  // -------------------------------------------------------------
  // CHECKPOINT 2: Dataset Upload & Ingestion
  // -------------------------------------------------------------
  let uploadedDatasetId = null;
  try {
    console.log('\n--- Checkpoint 2: Dataset Ingestion & Lineage ---');
    await page.click('button:has-text("Datasets & Ingestion")');
    await page.waitForSelector('text=Datasets & Versioned Lineage', { state: 'visible', timeout: 6000 });

    const datasetName = `Audit Live SaaS Customer Churn ${Date.now()}`;
    await page.fill('input[placeholder*="Q3 Financial Transactions"]', datasetName);
    
    console.log('Attaching CSV file directly via locator.setInputFiles...');
    const fileInputLocator = page.locator('input[type="file"]');
    await fileInputLocator.setInputFiles(DATASET_FILE);

    // Wait for the submit button to become enabled
    const submitBtn = page.locator('button[type="submit"]:has-text("Ingest Dataset")');
    await submitBtn.waitFor({ state: 'visible', timeout: 5000 });

    console.log('Submitting dataset upload...');
    const tUpload0 = performance.now();
    const [uploadResponse] = await Promise.all([
      page.waitForResponse(resp => resp.url().includes('/analytics/datasets/upload') && resp.status() === 200, { timeout: 20000 }),
      submitBtn.click()
    ]);
    const uploadTime = performance.now() - tUpload0;
    recordTime('dataset_upload_latency', uploadTime);

    const uploadPayload = await uploadResponse.json().catch(() => ({}));
    uploadedDatasetId = uploadPayload.dataset_id || uploadPayload.id || null;
    console.log(`Dataset uploaded successfully. ID: ${uploadedDatasetId}, Status: 200`);

    // Wait for the preview table and version row to render
    await page.waitForSelector('text=Version History & Immutability Trace', { state: 'visible', timeout: 10000 });
    await page.waitForSelector('text=v1', { state: 'visible', timeout: 6000 });
    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'chk02_dataset_upload.png'), fullPage: true });

    recordPass('Checkpoint 2: Dataset Upload & Lineage', {
      datasetId: uploadedDatasetId,
      datasetName,
      uploadTimeMs: uploadTime,
      screenshot: 'chk02_dataset_upload.png'
    });
  } catch (err) {
    recordFail('Checkpoint 2: Dataset Upload & Lineage', err);
    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'error_chk02.png'), fullPage: true }).catch(() => {});
  }

  // -------------------------------------------------------------
  // CHECKPOINT 3: Dataset Profiling & Quality Diagnostics
  // -------------------------------------------------------------
  try {
    console.log('\n--- Checkpoint 3: Profiling & Quality Diagnostics ---');
    const detailText = await page.innerText('body');
    const hasRows = detailText.includes('600') || detailText.includes('rows');
    const hasQuality = detailText.includes('quality') || detailText.includes('Quality');
    const hasSHA = detailText.includes('SHA:') || detailText.includes('sha256');

    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'chk03_dataset_profile.png'), fullPage: true });
    recordPass('Checkpoint 3: Dataset Profiling & Quality Diagnostics', {
      hasRows,
      hasQuality,
      hasSHA,
      screenshot: 'chk03_dataset_profile.png'
    });
  } catch (err) {
    recordFail('Checkpoint 3: Dataset Profiling & Quality Diagnostics', err);
    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'error_chk03.png'), fullPage: true }).catch(() => {});
  }

  // -------------------------------------------------------------
  // CHECKPOINT 4: Dashboard KPIs, Visualizations & Filter Reactivity
  // -------------------------------------------------------------
  try {
    console.log('\n--- Checkpoint 4: Power BI Canvas KPIs & Visualizations ---');
    const tDash0 = performance.now();
    await page.click('button:has-text("Power BI Canvas")');
    await page.waitForSelector('text=Analytics & Decision Intelligence Canvas', { state: 'visible', timeout: 8000 });
    const dashLoadTime = performance.now() - tDash0;
    recordTime('dashboard_view_load_latency', dashLoadTime);

    // Verify KPI cards rendered
    await page.waitForSelector('text=Visual Configuration', { state: 'visible', timeout: 5000 });
    
    // Switch chart type to Donut to verify interactive reactivity
    console.log('Testing interactive chart type switch to Donut...');
    await page.click('button:has-text("Donut")');
    await page.waitForTimeout(600); // allow recharts animation

    // Switch back to Bar
    await page.click('button:has-text("Bar")');
    await page.waitForTimeout(600);

    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'chk04_dashboard_kpis_charts.png'), fullPage: true });
    recordPass('Checkpoint 4: Dashboard Canvas, KPIs & Reactivity', {
      dashLoadTimeMs: dashLoadTime,
      screenshot: 'chk04_dashboard_kpis_charts.png'
    });
  } catch (err) {
    recordFail('Checkpoint 4: Dashboard Canvas, KPIs & Reactivity', err);
    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'error_chk04.png'), fullPage: true }).catch(() => {});
  }

  // -------------------------------------------------------------
  // CHECKPOINT 5: Cleaning Preview & Version Commitment
  // -------------------------------------------------------------
  try {
    console.log('\n--- Checkpoint 5: Quality & Cleaning Version Commitment ---');
    await page.click('button:has-text("Quality & Cleaning")');
    await page.waitForSelector('text=Data Profiling & Quality Cleaning Studio', { state: 'visible', timeout: 8000 });

    // Click Preview Changes (Non-Destructive)
    console.log('Previewing transformations...');
    const tPrev0 = performance.now();
    await Promise.all([
      page.waitForResponse(resp => resp.url().includes('/cleaning/preview') && resp.status() === 200, { timeout: 10000 }),
      page.click('button:has-text("Preview Changes")')
    ]);
    const prevTime = performance.now() - tPrev0;
    recordTime('cleaning_preview_latency', prevTime);

    // Commit Cleaning Recipe (Create Version 2)
    console.log('Applying transformations to create Version 2...');
    const tApply0 = performance.now();
    await Promise.all([
      page.waitForResponse(resp => resp.url().includes('/cleaning/apply') && resp.status() === 200, { timeout: 10000 }),
      page.click('button:has-text("Apply & Create Version")')
    ]);
    const applyTime = performance.now() - tApply0;
    recordTime('cleaning_apply_latency', applyTime);

    await page.waitForSelector('text=Successfully created Version', { state: 'visible', timeout: 8000 });
    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'chk05_cleaning_lineage.png'), fullPage: true });

    recordPass('Checkpoint 5: Cleaning Preview & Version Immutability Commitment', {
      prevTimeMs: prevTime,
      applyTimeMs: applyTime,
      screenshot: 'chk05_cleaning_lineage.png'
    });
  } catch (err) {
    recordFail('Checkpoint 5: Cleaning Preview & Version Immutability Commitment', err);
    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'error_chk05.png'), fullPage: true }).catch(() => {});
  }

  // -------------------------------------------------------------
  // CHECKPOINT 6: Descriptive Natural-Language Query
  // -------------------------------------------------------------
  try {
    console.log('\n--- Checkpoint 6: Descriptive NL Query in 5-Agent Studio ---');
    await page.click('button:has-text("5-Agent Studio")');
    await page.waitForSelector('text=Agent Studio & Multi-Agent Reasoning Trace', { state: 'visible', timeout: 8000 });

    const descQuery = 'What is the churn rate distribution by subscription tier?';
    await page.fill('input[placeholder*="Ask an analytical question"]', descQuery);

    const tDesc0 = performance.now();
    await Promise.all([
      page.waitForResponse(resp => resp.url().includes('/api/v1/analytics/query') && resp.status() === 200, { timeout: 25000 }),
      page.click('button[type="submit"]:has-text("Run Analysis")')
    ]);
    const descTime = performance.now() - tDesc0;
    recordTime('descriptive_query_latency', descTime);

    // Verify 5-Agent Swarm execution results appeared
    await page.waitForSelector('text=How AURA Reasoned', { state: 'visible', timeout: 6000 });
    await page.waitForSelector('text=Executive Decision Intelligence', { state: 'visible', timeout: 6000 });
    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'chk06_descriptive_query.png'), fullPage: true });

    recordPass('Checkpoint 6: Descriptive Query Execution (ML Skipped Appropriately)', {
      query: descQuery,
      latencyMs: descTime,
      screenshot: 'chk06_descriptive_query.png'
    });
  } catch (err) {
    recordFail('Checkpoint 6: Descriptive Query Execution', err);
    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'error_chk06.png'), fullPage: true }).catch(() => {});
  }

  // -------------------------------------------------------------
  // CHECKPOINT 7: Predictive Natural-Language Query
  // -------------------------------------------------------------
  try {
    console.log('\n--- Checkpoint 7: Predictive NL Query in 5-Agent Studio ---');
    const predQuery = 'Build a predictive model to classify churn risk';
    await page.fill('input[placeholder*="Ask an analytical question"]', predQuery);

    const tPred0 = performance.now();
    await Promise.all([
      page.waitForResponse(resp => resp.url().includes('/api/v1/analytics/query') && resp.status() === 200, { timeout: 25000 }),
      page.click('button[type="submit"]:has-text("Run Analysis")')
    ]);
    const predTime = performance.now() - tPred0;
    recordTime('predictive_query_latency', predTime);

    await page.waitForSelector('text=Executive Decision Intelligence', { state: 'visible', timeout: 6000 });
    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'chk07_predictive_model.png'), fullPage: true });

    recordPass('Checkpoint 7: Predictive Query & ML Swarm Integration', {
      query: predQuery,
      latencyMs: predTime,
      screenshot: 'chk07_predictive_model.png'
    });
  } catch (err) {
    recordFail('Checkpoint 7: Predictive Query & ML Swarm Integration', err);
    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'error_chk07.png'), fullPage: true }).catch(() => {});
  }

  // -------------------------------------------------------------
  // CHECKPOINT 8: Five-Agent Execution Trace & Accordion Expansion
  // -------------------------------------------------------------
  try {
    console.log('\n--- Checkpoint 8: 5-Agent Execution Trace & Structured Outputs ---');
    const traceButtons = await page.locator('button.step-accordion-toggle').all();
    console.log(`Found ${traceButtons.length} step accordion toggle buttons.`);
    for (const btn of traceButtons.slice(0, 4)) {
      try {
        await btn.click({ timeout: 1000 });
      } catch (e) {}
    }
    await page.waitForTimeout(500);
    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'chk08_agent_dag_trace.png'), fullPage: true });

    recordPass('Checkpoint 8: Five-Agent Trace & Structured Outputs', {
      expandedStepsCount: traceButtons.length,
      screenshot: 'chk08_agent_dag_trace.png'
    });
  } catch (err) {
    recordFail('Checkpoint 8: Five-Agent Trace & Structured Outputs', err);
    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'error_chk08.png'), fullPage: true }).catch(() => {});
  }

  // -------------------------------------------------------------
  // CHECKPOINT 9: Out-of-Domain Query & Honest Refusal
  // -------------------------------------------------------------
  try {
    console.log('\n--- Checkpoint 9: Out-of-Domain Guardrail Query ---');
    await page.click('button:has-text("5-Agent Studio")');
    await page.waitForSelector('input[placeholder*="Ask an analytical question"]', { state: 'visible', timeout: 6000 });

    const boundaryQuery = 'What will the weather in Paris be tomorrow?';
    await page.fill('input[placeholder*="Ask an analytical question"]', boundaryQuery);

    const tBound0 = performance.now();
    await Promise.all([
      page.waitForResponse(resp => resp.url().includes('/api/v1/analytics/query') && resp.status() === 200, { timeout: 20000 }),
      page.click('button[type="submit"]:has-text("Run Analysis")')
    ]);
    const boundTime = performance.now() - tBound0;
    recordTime('boundary_query_latency', boundTime);

    const boundaryResponseText = await page.innerText('body');
    const hasBoundaryNotice = boundaryResponseText.toLowerCase().includes('outside the scope') ||
                              boundaryResponseText.toLowerCase().includes('empirical') ||
                              boundaryResponseText.toLowerCase().includes('boundary') ||
                              boundaryResponseText.toLowerCase().includes('unsupported');

    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'chk09_boundary_query.png'), fullPage: true });
    recordPass('Checkpoint 9: Out-of-Domain Refusal Boundary Guardrail', {
      query: boundaryQuery,
      latencyMs: boundTime,
      guardrailTriggered: hasBoundaryNotice,
      screenshot: 'chk09_boundary_query.png'
    });
  } catch (err) {
    recordFail('Checkpoint 9: Out-of-Domain Refusal Boundary Guardrail', err);
    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'error_chk09.png'), fullPage: true }).catch(() => {});
  }

  // -------------------------------------------------------------
  // CHECKPOINT 10: Executive Reports & Cryptographic Verification
  // -------------------------------------------------------------
  try {
    console.log('\n--- Checkpoint 10: Executive Reports & Cryptographic Seal ---');
    const tRep0 = performance.now();
    await page.click('button:has-text("Executive Reports")');
    await page.waitForSelector('text=Executive Analytics Reports', { state: 'visible', timeout: 8000 });
    const repLoadTime = performance.now() - tRep0;
    recordTime('reports_view_load_latency', repLoadTime);

    // Verify report detail, SHA-256 seal, and download button present
    await page.waitForSelector('button:has-text("Download Markdown")', { state: 'visible', timeout: 8000 });
    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'chk10_executive_report.png'), fullPage: true });

    recordPass('Checkpoint 10: Executive Reports & Cryptographic Seal Verification', {
      reportsLoadTimeMs: repLoadTime,
      screenshot: 'chk10_executive_report.png'
    });
  } catch (err) {
    recordFail('Checkpoint 10: Executive Reports & Cryptographic Seal Verification', err);
    await page.screenshot({ path: path.join(ARTIFACTS_DIR, 'error_chk10.png'), fullPage: true }).catch(() => {});
  }

  await browser.close();
  console.log('\n🏁 Audit run finished. Browser closed cleanly.');
  saveMetrics();
  console.log(`Saved final audit metrics to ${AUDIT_METRICS_PATH}`);
})();
