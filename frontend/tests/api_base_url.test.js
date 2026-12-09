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
