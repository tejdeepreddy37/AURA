import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const frontendDir = path.resolve(import.meta.dirname, '..');
const readFrontend = (relPath) => fs.readFileSync(path.join(frontendDir, relPath), 'utf8');

test('index.html contains AURA identity metadata and Google Search Console verification tag', () => {
  const html = readFrontend('index.html');
  assert.match(html, /<title>AURA – Agentic Unified Reasoning Assistant<\/title>/);
  assert.match(html, /<meta name="google-site-verification" content="f3cyNHGQJQ9Hjjv4p1lngYev52zh4SZzy68j61OEnW0" \/>/);
});

test('PublicLandingView and LegalSupportView exist and expose Privacy, Terms, and Contact', () => {
  const landing = readFrontend('src/views/PublicLandingView.tsx');
  assert.match(landing, /Agentic Unified/);
  assert.match(landing, /Workspace Account Required/);
  assert.match(landing, /Privacy Policy/);
  assert.match(landing, /Terms of Service/);
  assert.match(landing, /Contact &amp; Support|Contact/);

  const legal = readFrontend('src/views/LegalSupportView.tsx');
  assert.match(legal, /PBKDF2-HMAC-SHA256/);
  assert.doesNotMatch(legal, /Pending Owner Confirmation/);
  assert.doesNotMatch(legal, /admin@aura\.local/);
  assert.match(legal, /does not currently publish a public support email address/);
});

test('LoginView and RegisterView remove banking lure wording and link to legal/support pages', () => {
  const login = readFrontend('src/views/LoginView.tsx');
  assert.doesNotMatch(login, /Transactions · Fraud/);
  assert.doesNotMatch(login, /BANKING → EDUCATION → HOSPITAL/);
  assert.match(login, /Dataset Intelligence/);
  assert.match(login, /Privacy Policy/);

  const register = readFrontend('src/views/RegisterView.tsx');
  assert.doesNotMatch(register, /BANKING \+ EDUCATION \+ HOSPITAL/);
  assert.match(register, /acceptedPolicies/);
  assert.match(register, /Privacy Policy/);
  assert.match(register, /Terms of Service/);
});

test('App.tsx routes root to landing and guards direct /reset-password access without token or verified OTP', () => {
  const app = readFrontend('src/App.tsx');
  assert.match(app, /useState<AuthViewMode>\('landing'\)/);
  assert.match(app, /sessionStorage\.getItem\('aura_otp_verified'\)/);
  assert.match(app, /if \(!hasTokenParam && !hasOtpVerified\)/);
  assert.match(app, /window\.history\.replaceState\(null, '', '\/forgot-password'\)/);
});
