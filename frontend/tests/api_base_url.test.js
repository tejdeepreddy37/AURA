import test from 'node:test';
import assert from 'node:assert/strict';

// Pure mirror of resolveApiBase in src/services/api.ts (Node test runner without Vite bundler)
function resolveApiBase(rawBase) {
  const trimmed = (rawBase || '').trim().replace(/\/+$/, '');
  if (!trimmed) return '/api/v1';
  if (/^https?:\/\//i.test(trimmed) && !/\/api\/v\d+$/i.test(trimmed)) {
    return `${trimmed}/api/v1`;
  }
  return trimmed;
}

test('resolveApiBase falls back to /api/v1 when VITE_API_BASE_URL is unset', () => {
  assert.equal(resolveApiBase(undefined), '/api/v1');
  assert.equal(resolveApiBase('   '), '/api/v1');
});

test('resolveApiBase preserves exact Render /api/v1 URL and strips trailing slashes', () => {
  assert.equal(
    resolveApiBase('https://aura-ai-api-wk0p.onrender.com/api/v1'),
    'https://aura-ai-api-wk0p.onrender.com/api/v1'
  );
  assert.equal(
    resolveApiBase('https://aura-ai-api-wk0p.onrender.com/api/v1/'),
    'https://aura-ai-api-wk0p.onrender.com/api/v1'
  );
  assert.equal(
    `${resolveApiBase('https://aura-ai-api-wk0p.onrender.com/api/v1/')}/auth/login`,
    'https://aura-ai-api-wk0p.onrender.com/api/v1/auth/login'
  );
});

test('resolveApiBase appends /api/v1 when bare Render origin is supplied', () => {
  assert.equal(
    resolveApiBase('https://aura-ai-api-wk0p.onrender.com'),
    'https://aura-ai-api-wk0p.onrender.com/api/v1'
  );
});

// Pure mirror of shouldDispatchSessionExpired in src/services/api.ts
const PUBLIC_AUTH_PATHS = [
  '/auth/login',
  '/auth/register',
  '/auth/forgot-password',
  '/auth/verify-otp',
  '/auth/reset-password',
  '/auth/verify-email',
];
function shouldDispatchSessionExpired(url, status) {
  if (status !== 401) return false;
  const normalized = (url || '').split('?')[0].toLowerCase();
  return !PUBLIC_AUTH_PATHS.some((path) => normalized.endsWith(path));
}

test('shouldDispatchSessionExpired does not fire on public auth 401 failures', () => {
  assert.equal(shouldDispatchSessionExpired('https://aura-ai-api-wk0p.onrender.com/api/v1/auth/login', 401), false);
  assert.equal(shouldDispatchSessionExpired('/api/v1/auth/register', 401), false);
  assert.equal(shouldDispatchSessionExpired('/api/v1/auth/verify-otp', 401), false);
});

test('shouldDispatchSessionExpired fires on authenticated endpoint 401 failures', () => {
  assert.equal(shouldDispatchSessionExpired('https://aura-ai-api-wk0p.onrender.com/api/v1/auth/me', 401), true);
  assert.equal(shouldDispatchSessionExpired('https://aura-ai-api-wk0p.onrender.com/api/v1/analytics/datasets', 401), true);
  assert.equal(shouldDispatchSessionExpired('https://aura-ai-api-wk0p.onrender.com/api/v1/auth/me', 403), false);
});
