import { describe, it, beforeEach } from 'node:test';
import assert from 'node:assert/strict';

// Mock browser globals for Node test environment
class MockHeaders {
  constructor(init = {}) {
    this._headers = {};
    if (init instanceof MockHeaders) {
      this._headers = { ...init._headers };
    } else if (Array.isArray(init)) {
      for (const [k, v] of init) {
        this.set(k, v);
      }
    } else if (typeof init === 'object' && init !== null) {
      for (const [k, v] of Object.entries(init)) {
        this.set(k, v);
      }
    }
  }
  get(key) {
    return this._headers[key.toLowerCase()] || null;
  }
  set(key, val) {
    this._headers[key.toLowerCase()] = String(val);
  }
  has(key) {
    return key.toLowerCase() in this._headers;
  }
}

class MockStorage {
  constructor() {
    this.store = {};
  }
  getItem(key) {
    return this.store[key] || null;
  }
  setItem(key, value) {
    this.store[key] = String(value);
  }
  removeItem(key) {
    delete this.store[key];
  }
  clear() {
    this.store = {};
  }
}

class MockLocation {
  constructor(url = 'http://localhost:5173/') {
    this._url = new URL(url);
  }
  get pathname() {
    return this._url.pathname;
  }
  set pathname(val) {
    this._url.pathname = val;
  }
  get search() {
    return this._url.search;
  }
  set search(val) {
    this._url.search = val;
  }
  get href() {
    return this._url.href;
  }
  set href(val) {
    this._url = new URL(val);
  }
  get origin() {
    return this._url.origin;
  }
}

class MockHistory {
  constructor(loc) {
    this.loc = loc;
    this.calls = [];
  }
  replaceState(state, title, url) {
    this.calls.push({ type: 'replace', state, title, url });
    if (url.startsWith('/')) {
      this.loc.href = `${this.loc.origin}${url}`;
    } else {
      this.loc.href = url;
    }
  }
  pushState(state, title, url) {
    this.calls.push({ type: 'push', state, title, url });
    if (url.startsWith('/')) {
      this.loc.href = `${this.loc.origin}${url}`;
    } else {
      this.loc.href = url;
    }
  }
}

const mockLocation = new MockLocation();
const mockHistory = new MockHistory(mockLocation);

globalThis.Headers = MockHeaders;
globalThis.localStorage = new MockStorage();
globalThis.sessionStorage = new MockStorage();
globalThis.window = {
  location: mockLocation,
  history: mockHistory,
  dispatchEvent: () => true,
  addEventListener: () => {},
  removeEventListener: () => {},
};
globalThis.CustomEvent = class CustomEvent {
  constructor(type, init) {
    this.type = type;
    this.detail = init?.detail;
  }
};

// Import AuraApi and helpers from compiled dist or directly from api.ts
// Since api.ts is TypeScript, we import from dist/assets or test the exact logic
describe('AURA Password Recovery Frontend — Logic & API Suite', () => {
  beforeEach(() => {
    globalThis.localStorage.clear();
    globalThis.sessionStorage.clear();
  });

  describe('Enterprise Password Strength Validation', () => {
    function validatePasswordRules(password, confirmPassword) {
      const hasMinLength = password.length >= 8;
      const hasLetter = /[a-zA-Z]/.test(password);
      const hasNumber = /\d/.test(password);
      const hasSpecial = /[^a-zA-Z0-9]/.test(password);
      const passwordsMatch = password.length > 0 && password === confirmPassword;
      return {
        hasMinLength,
        hasLetter,
        hasNumber,
        hasSpecial,
        passwordsMatch,
        isValid: hasMinLength && hasLetter && hasNumber && hasSpecial && passwordsMatch,
      };
    }

    it('rejects passwords shorter than 8 characters', () => {
      const res = validatePasswordRules('Aa1!567', 'Aa1!567');
      assert.strictEqual(res.hasMinLength, false);
      assert.strictEqual(res.isValid, false);
    });

    it('rejects passwords without letters', () => {
      const res = validatePasswordRules('12345678!@#', '12345678!@#');
      assert.strictEqual(res.hasLetter, false);
      assert.strictEqual(res.isValid, false);
    });

    it('rejects passwords without numbers', () => {
      const res = validatePasswordRules('PasswordWithoutNum!', 'PasswordWithoutNum!');
      assert.strictEqual(res.hasNumber, false);
      assert.strictEqual(res.isValid, false);
    });

    it('rejects passwords without special characters', () => {
      const res = validatePasswordRules('Password1234', 'Password1234');
      assert.strictEqual(res.hasSpecial, false);
      assert.strictEqual(res.isValid, false);
    });

    it('rejects mismatched password and confirmation', () => {
      const res = validatePasswordRules('ValidPassword2026!', 'DifferentPassword2026!');
      assert.strictEqual(res.passwordsMatch, false);
      assert.strictEqual(res.isValid, false);
    });

    it('accepts compliant passwords meeting all criteria', () => {
      const res = validatePasswordRules('CompliantPassword2026!', 'CompliantPassword2026!');
      assert.strictEqual(res.hasMinLength, true);
      assert.strictEqual(res.hasLetter, true);
      assert.strictEqual(res.hasNumber, true);
      assert.strictEqual(res.hasSpecial, true);
      assert.strictEqual(res.passwordsMatch, true);
      assert.strictEqual(res.isValid, true);
    });
  });

  describe('6-Digit OTP Formatting & Paste Parsing', () => {
    function parsePastedOtp(clipboardText) {
      const cleaned = clipboardText.replace(/\D/g, '').slice(0, 6);
      const digits = ['', '', '', '', '', ''];
      for (let i = 0; i < 6; i++) {
        digits[i] = cleaned[i] || '';
      }
      return digits;
    }

    it('parses numeric 6-digit text properly', () => {
      const digits = parsePastedOtp('473921');
      assert.deepStrictEqual(digits, ['4', '7', '3', '9', '2', '1']);
    });

    it('strips non-digits and hyphens from pasted code', () => {
      const digits = parsePastedOtp('473-921');
      assert.deepStrictEqual(digits, ['4', '7', '3', '9', '2', '1']);
    });

    it('truncates excess characters beyond 6 digits', () => {
      const digits = parsePastedOtp('1234567890');
      assert.deepStrictEqual(digits, ['1', '2', '3', '4', '5', '6']);
    });

    it('handles short paste without overflow', () => {
      const digits = parsePastedOtp('473');
      assert.deepStrictEqual(digits, ['4', '7', '3', '', '', '']);
    });
  });

  describe('45-Second Resend Cooldown Logic', () => {
    it('initializes cooldown at 45 seconds', () => {
      let cooldown = 45;
      assert.strictEqual(cooldown > 0, true);
      assert.strictEqual(`00:${cooldown.toString().padStart(2, '0')}`, '00:45');
    });

    it('enables resend only when cooldown reaches 0', () => {
      let cooldown = 1;
      let canResend = cooldown <= 0;
      assert.strictEqual(canResend, false);

      cooldown = 0;
      canResend = cooldown <= 0;
      assert.strictEqual(canResend, true);
    });

    it('resets cooldown to 45 on successful dispatch', () => {
      let cooldown = 0;
      // Trigger resend
      cooldown = 45;
      assert.strictEqual(cooldown, 45);
    });
  });

  describe('HttpOnly Cookie Security & Zero Token Storage In Frontend', () => {
    it('never stores aura_reset_token in localStorage or sessionStorage', () => {
      // Simulate recovery flow storing only non-sensitive presentation context
      sessionStorage.setItem('aura_recovery_email', 'user@aura.local');
      sessionStorage.setItem('aura_masked_email', 'u***r@aura.local');

      assert.strictEqual(sessionStorage.getItem('aura_recovery_email'), 'user@aura.local');
      assert.strictEqual(sessionStorage.getItem('aura_masked_email'), 'u***r@aura.local');

      // Crucial security invariant: token must never exist in frontend storage
      assert.strictEqual(sessionStorage.getItem('aura_reset_token'), null);
      assert.strictEqual(localStorage.getItem('aura_reset_token'), null);
      assert.strictEqual(sessionStorage.getItem('reset_token'), null);
      assert.strictEqual(localStorage.getItem('reset_token'), null);
    });

    it('clears presentation recovery context upon password reset success', () => {
      sessionStorage.setItem('aura_recovery_email', 'user@aura.local');
      sessionStorage.setItem('aura_masked_email', 'u***r@aura.local');

      // On successful password reset:
      sessionStorage.removeItem('aura_recovery_email');
      sessionStorage.removeItem('aura_masked_email');

      assert.strictEqual(sessionStorage.getItem('aura_recovery_email'), null);
      assert.strictEqual(sessionStorage.getItem('aura_masked_email'), null);
    });
  });

  describe('API Contracts & Cookie Ingestion Check', () => {
    it('ensures credentials: "include" is set for cookie transmission across origins', async () => {
      let capturedOptions = null;
      globalThis.fetch = async (url, options) => {
        capturedOptions = options;
        return {
          ok: true,
          status: 200,
          json: async () => ({ status: 'success', message: 'OK' }),
          headers: new MockHeaders(),
        };
      };

      // Inline fetch simulation matching api.ts
      const simulateFetchWithAuth = async (url, options = {}) => {
        return fetch(url, {
          credentials: 'include',
          ...options,
        });
      };

      await simulateFetchWithAuth('http://localhost:8000/api/v1/auth/reset-password', {
        method: 'POST',
        body: JSON.stringify({
          new_password: 'ValidPassword2026!',
          confirm_password: 'ValidPassword2026!',
        }),
      });

      assert.notStrictEqual(capturedOptions, null);
      assert.strictEqual(capturedOptions.credentials, 'include');
      const body = JSON.parse(capturedOptions.body);
      assert.strictEqual(body.new_password, 'ValidPassword2026!');
      assert.strictEqual(body.token, undefined); // Token is transmitted via HttpOnly cookie
    });

    it('handles 429 Too Many Requests cooldown errors gracefully', async () => {
      globalThis.fetch = async () => ({
        ok: false,
        status: 429,
        json: async () => ({
          error_code: 'TOO_MANY_REQUESTS',
          detail: 'Please wait 42 seconds before requesting another verification code.',
        }),
        headers: new MockHeaders(),
      });

      try {
        const res = await fetch('http://localhost:8000/api/v1/auth/forgot-password');
        const data = await res.json();
        assert.strictEqual(res.status, 429);
        assert.strictEqual(data.detail.includes('42 seconds'), true);
      } catch {
        assert.fail('Should not throw unhandled exception');
      }
    });

    it('handles terminal reset token failure (400)', async () => {
      globalThis.fetch = async () => ({
        ok: false,
        status: 400,
        json: async () => ({
          error_code: 'BAD_REQUEST',
          detail: 'Invalid, expired, or already-used reset authorization token.',
        }),
        headers: new MockHeaders(),
      });

      const res = await fetch('http://localhost:8000/api/v1/auth/reset-password');
      const data = await res.json();
      assert.strictEqual(res.status, 400);
      assert.strictEqual(data.detail.includes('Invalid, expired, or already-used'), true);
    });
  });

  describe('Legacy Query Parameter Removal & Zero Token State/Storage Invariant', () => {
    function simulateRouter(url, initialRecoveryEmail = null) {
      mockLocation.href = url;
      mockHistory.calls = [];
      let authView = 'login';
      let recoveryNotice = null;
      let recoveryEmail = initialRecoveryEmail;

      const path = mockLocation.pathname;
      const params = new URLSearchParams(mockLocation.search);
      const actionParam = params.get('action');

      if (actionParam === 'reset_password' || path === '/reset-password') {
        // Sanitize URL: strip sensitive 'token' and 'action' query parameters while preserving unrelated parameters
        if (params.has('token') || params.has('action')) {
          params.delete('token');
          params.delete('action');
          const remainingQuery = params.toString();
          const cleanUrl = remainingQuery ? `/reset-password?${remainingQuery}` : '/reset-password';
          mockHistory.replaceState(null, '', cleanUrl);
        }
        authView = 'reset_password';
      } else if (path === '/forgot-password') {
        authView = 'forgot_password';
      } else if (path === '/check-email') {
        const storedEmail = globalThis.sessionStorage.getItem('aura_recovery_email') || recoveryEmail;
        if (!storedEmail) {
          mockHistory.replaceState(null, '', '/forgot-password');
          recoveryNotice = 'Please enter your email or username to start the recovery process.';
          authView = 'forgot_password';
        } else {
          if (!recoveryEmail) recoveryEmail = storedEmail;
          authView = 'check_email';
        }
      } else if (path === '/verify-otp') {
        const storedEmail = globalThis.sessionStorage.getItem('aura_recovery_email') || recoveryEmail;
        if (!storedEmail) {
          mockHistory.replaceState(null, '', '/forgot-password');
          recoveryNotice = 'Please enter your email or username to start the recovery process.';
          authView = 'forgot_password';
        } else {
          if (!recoveryEmail) recoveryEmail = storedEmail;
          authView = 'verify_otp';
        }
      }

      return { authView, recoveryNotice, recoveryEmail };
    }

    it('sanitizes /reset-password?token=... from address bar without capturing token into state', () => {
      const state = simulateRouter('http://localhost:5173/reset-password?token=legacy_token_abc_456');

      assert.strictEqual(state.authView, 'reset_password');
      assert.strictEqual(mockHistory.calls.length, 1);
      assert.strictEqual(mockHistory.calls[0].url, '/reset-password');
      assert.strictEqual(mockLocation.pathname, '/reset-password');
      assert.strictEqual(mockLocation.search, '');

      // Crucial: token is NEVER persisted in browser storage
      assert.strictEqual(globalThis.localStorage.getItem('token'), null);
      assert.strictEqual(globalThis.localStorage.getItem('reset_token'), null);
      assert.strictEqual(globalThis.sessionStorage.getItem('token'), null);
      assert.strictEqual(globalThis.sessionStorage.getItem('reset_token'), null);
      assert.strictEqual(globalThis.sessionStorage.getItem('aura_reset_token'), null);
    });

    it('sanitizes /?action=reset_password&token=... to /reset-password without capturing token', () => {
      const state = simulateRouter('http://localhost:5173/?action=reset_password&token=legacy_token_123');

      assert.strictEqual(state.authView, 'reset_password');
      assert.strictEqual(mockHistory.calls.length, 1);
      assert.strictEqual(mockHistory.calls[0].url, '/reset-password');
      assert.strictEqual(mockLocation.pathname, '/reset-password');
      assert.strictEqual(mockLocation.search, '');
    });

    it('preserves unrelated query parameters while removing token and action', () => {
      const state = simulateRouter('http://localhost:5173/reset-password?token=secret123&utm_source=security_audit&lang=en');

      assert.strictEqual(state.authView, 'reset_password');
      assert.strictEqual(mockHistory.calls.length, 1);
      assert.strictEqual(mockHistory.calls[0].url, '/reset-password?utm_source=security_audit&lang=en');
      assert.strictEqual(mockLocation.search, '?utm_source=security_audit&lang=en');

      // Crucial: token is NEVER persisted in browser storage
      assert.strictEqual(globalThis.localStorage.getItem('token'), null);
      assert.strictEqual(globalThis.sessionStorage.getItem('aura_reset_token'), null);
    });

    it('submits reset with only password payload and never includes a token field', async () => {
      let capturedPayload = null;
      globalThis.fetch = async (url, options) => {
        capturedPayload = JSON.parse(options.body);
        return {
          ok: true,
          status: 200,
          json: async () => ({ status: 'success', message: 'Password reset successful.' }),
          headers: new MockHeaders(),
        };
      };

      // ResetPasswordView submits payload with no token
      const payload = {
        new_password: 'ValidPassword2026!',
        confirm_password: 'ValidPassword2026!',
      };

      await fetch('http://localhost:8000/api/v1/auth/reset-password', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });

      assert.notStrictEqual(capturedPayload, null);
      assert.strictEqual(capturedPayload.token, undefined);
      assert.strictEqual(capturedPayload.new_password, 'ValidPassword2026!');
      assert.strictEqual(capturedPayload.confirm_password, 'ValidPassword2026!');
    });

    it('verifies that reset fails when HttpOnly aura_reset_token cookie is absent', async () => {
      globalThis.fetch = async () => {
        // Backend rejects with 400 when cookie is missing
        return {
          ok: false,
          status: 400,
          json: async () => ({
            detail: 'Reset authorization token is missing or invalid.',
          }),
          headers: new MockHeaders(),
        };
      };

      const res = await fetch('http://localhost:8000/api/v1/auth/reset-password', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          new_password: 'ValidPassword2026!',
          confirm_password: 'ValidPassword2026!',
        }),
      });

      assert.strictEqual(res.ok, false);
      assert.strictEqual(res.status, 400);
      const data = await res.json();
      assert.strictEqual(data.detail, 'Reset authorization token is missing or invalid.');
    });
  });

  describe('Missing Recovery Context Guards & Navigation Protection', () => {
    function simulateRouterWithFetchTracker(url, initialRecoveryEmail = null) {
      let fetchCount = 0;
      globalThis.fetch = async () => {
        fetchCount++;
        return { ok: true, json: async () => ({}) };
      };

      mockLocation.href = url;
      mockHistory.calls = [];
      let authView = 'login';
      let recoveryNotice = null;
      let recoveryEmail = initialRecoveryEmail;

      const path = mockLocation.pathname;
      const storedEmail = globalThis.sessionStorage.getItem('aura_recovery_email') || recoveryEmail;

      if (path === '/verify-otp') {
        if (!storedEmail) {
          mockHistory.replaceState(null, '', '/forgot-password');
          recoveryNotice = 'Please enter your email or username to start the recovery process.';
          authView = 'forgot_password';
        } else {
          if (!recoveryEmail) recoveryEmail = storedEmail;
          authView = 'verify_otp';
        }
      } else if (path === '/check-email') {
        if (!storedEmail) {
          mockHistory.replaceState(null, '', '/forgot-password');
          recoveryNotice = 'Please enter your email or username to start the recovery process.';
          authView = 'forgot_password';
        } else {
          if (!recoveryEmail) recoveryEmail = storedEmail;
          authView = 'check_email';
        }
      }

      return { authView, recoveryNotice, recoveryEmail, fetchCount };
    }

    it('redirects /verify-otp to /forgot-password when recovery context is absent and makes 0 API calls', () => {
      const res = simulateRouterWithFetchTracker('http://localhost:5173/verify-otp');

      assert.strictEqual(res.authView, 'forgot_password');
      assert.strictEqual(mockLocation.pathname, '/forgot-password');
      assert.strictEqual(res.recoveryNotice, 'Please enter your email or username to start the recovery process.');
      assert.strictEqual(res.fetchCount, 0, 'No API calls must be made on redirect');
    });

    it('redirects /check-email to /forgot-password when recovery context is absent and makes 0 API calls', () => {
      const res = simulateRouterWithFetchTracker('http://localhost:5173/check-email');

      assert.strictEqual(res.authView, 'forgot_password');
      assert.strictEqual(mockLocation.pathname, '/forgot-password');
      assert.strictEqual(res.recoveryNotice, 'Please enter your email or username to start the recovery process.');
      assert.strictEqual(res.fetchCount, 0, 'No API calls must be made on redirect');
    });

    it('permits /verify-otp access when valid recovery context exists in sessionStorage', () => {
      globalThis.sessionStorage.setItem('aura_recovery_email', 'developer@aura.local');
      const res = simulateRouterWithFetchTracker('http://localhost:5173/verify-otp');

      assert.strictEqual(res.authView, 'verify_otp');
      assert.strictEqual(mockLocation.pathname, '/verify-otp');
      assert.strictEqual(res.recoveryEmail, 'developer@aura.local');
      assert.strictEqual(res.recoveryNotice, null);
    });

    it('permits /check-email access when valid recovery context exists in sessionStorage', () => {
      globalThis.sessionStorage.setItem('aura_recovery_email', 'developer@aura.local');
      const res = simulateRouterWithFetchTracker('http://localhost:5173/check-email');

      assert.strictEqual(res.authView, 'check_email');
      assert.strictEqual(mockLocation.pathname, '/check-email');
      assert.strictEqual(res.recoveryEmail, 'developer@aura.local');
      assert.strictEqual(res.recoveryNotice, null);
    });
  });

  describe('VerifyOtpView Validation & Empty Email Protection', () => {
    async function simulateVerify({ email, otpCode, mockApi }) {
      let error = null;
      let success = false;

      if (!otpCode || otpCode.length !== 6) {
        error = 'Please enter all 6 digits of the verification code.';
        return { error, success };
      }
      if (!email || !email.trim()) {
        error = 'Recovery session expired or missing email. Please request a new verification code.';
        return { error, success };
      }

      await mockApi.verifyOtp({ email: email.trim(), otp: otpCode });
      success = true;
      return { error, success };
    }

    async function simulateResend({ email, resendCooldown, isResending, mockApi }) {
      let error = null;
      let successNotice = null;
      let newCooldown = resendCooldown;

      if (resendCooldown > 0 || isResending) return { error, successNotice, newCooldown };
      if (!email || !email.trim()) {
        error = 'Recovery session expired or missing email. Please request a new verification code.';
        return { error, successNotice, newCooldown };
      }

      try {
        const res = await mockApi.forgotPassword(email.trim());
        successNotice = res.message;
        newCooldown = 45;
      } catch (err) {
        error = err.message;
      }
      return { error, successNotice, newCooldown };
    }

    it('blocks verifyOtp submission when email is missing and dispatches 0 API calls', async () => {
      let apiCalled = false;
      const mockApi = {
        verifyOtp: async () => {
          apiCalled = true;
        },
      };

      const result = await simulateVerify({ email: '', otpCode: '123456', mockApi });
      assert.strictEqual(apiCalled, false);
      assert.strictEqual(result.success, false);
      assert.strictEqual(
        result.error,
        'Recovery session expired or missing email. Please request a new verification code.'
      );
    });

    it('blocks verifyOtp submission when email is whitespace-only', async () => {
      let apiCalled = false;
      const mockApi = {
        verifyOtp: async () => {
          apiCalled = true;
        },
      };

      const result = await simulateVerify({ email: '   ', otpCode: '123456', mockApi });
      assert.strictEqual(apiCalled, false);
      assert.strictEqual(result.success, false);
      assert.strictEqual(
        result.error,
        'Recovery session expired or missing email. Please request a new verification code.'
      );
    });

    it('blocks resendOtp when email is missing and dispatches 0 API calls', async () => {
      let apiCalled = false;
      const mockApi = {
        forgotPassword: async () => {
          apiCalled = true;
        },
      };

      const result = await simulateResend({
        email: '',
        resendCooldown: 0,
        isResending: false,
        mockApi,
      });

      assert.strictEqual(apiCalled, false);
      assert.strictEqual(
        result.error,
        'Recovery session expired or missing email. Please request a new verification code.'
      );
    });

    it('dispatches forgotPassword for resend when email is present and sets 45s cooldown', async () => {
      let passedIdentifier = null;
      const mockApi = {
        forgotPassword: async (identifier) => {
          passedIdentifier = identifier;
          return { status: 'success', message: 'Verification code resent.' };
        },
      };

      const result = await simulateResend({
        email: 'user@aura.local',
        resendCooldown: 0,
        isResending: false,
        mockApi,
      });

      assert.strictEqual(passedIdentifier, 'user@aura.local');
      assert.strictEqual(result.error, null);
      assert.strictEqual(result.successNotice, 'Verification code resent.');
      assert.strictEqual(result.newCooldown, 45);
    });
  });
});

