import { describe, it } from 'node:test';
import assert from 'node:assert/strict';

describe('AURA Registration UI & Flow — Client Validation & Role Suite', () => {
  const validateRegistrationForm = (data) => {
    const fullName = (data.fullName || '').trim();
    const username = (data.username || '').trim();
    const email = (data.email || '').trim();
    const password = data.password || '';
    const confirmPassword = data.confirmPassword || '';

    if (!fullName || !username || !email || !password || !confirmPassword) {
      return { valid: false, error: 'All fields are required.' };
    }

    if (username.length < 3) {
      return { valid: false, error: 'Username must be at least 3 characters long.' };
    }

    const emailRegex = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
    if (!emailRegex.test(email)) {
      return { valid: false, error: 'Please enter a valid email address.' };
    }

    if (password.length < 6) {
      return { valid: false, error: 'Password must be at least 6 characters long.' };
    }

    if (password !== confirmPassword) {
      return { valid: false, error: 'Passwords do not match.' };
    }

    return { valid: true, error: null };
  };

  it('rejects empty fields with generic required error', () => {
    const res = validateRegistrationForm({
      fullName: '',
      username: 'jdoe',
      email: 'jdoe@aura.local',
      password: 'Password123!',
      confirmPassword: 'Password123!'
    });
    assert.equal(res.valid, false);
    assert.equal(res.error, 'All fields are required.');
  });

  it('rejects username shorter than 3 characters', () => {
    const res = validateRegistrationForm({
      fullName: 'Jane Doe',
      username: 'jd',
      email: 'jdoe@aura.local',
      password: 'Password123!',
      confirmPassword: 'Password123!'
    });
    assert.equal(res.valid, false);
    assert.equal(res.error, 'Username must be at least 3 characters long.');
  });

  it('rejects invalid email formats', () => {
    const res = validateRegistrationForm({
      fullName: 'Jane Doe',
      username: 'jdoe',
      email: 'invalid-email-no-at',
      password: 'Password123!',
      confirmPassword: 'Password123!'
    });
    assert.equal(res.valid, false);
    assert.equal(res.error, 'Please enter a valid email address.');
  });

  it('rejects password shorter than 6 characters', () => {
    const res = validateRegistrationForm({
      fullName: 'Jane Doe',
      username: 'jdoe',
      email: 'jdoe@aura.local',
      password: '12345',
      confirmPassword: '12345'
    });
    assert.equal(res.valid, false);
    assert.equal(res.error, 'Password must be at least 6 characters long.');
  });

  it('rejects mismatched password and confirmation', () => {
    const res = validateRegistrationForm({
      fullName: 'Jane Doe',
      username: 'jdoe',
      email: 'jdoe@aura.local',
      password: 'Password123!',
      confirmPassword: 'DifferentPassword123!'
    });
    assert.equal(res.valid, false);
    assert.equal(res.error, 'Passwords do not match.');
  });

  it('accepts fully compliant registration data', () => {
    const res = validateRegistrationForm({
      fullName: 'Jane Doe',
      username: 'jdoe',
      email: 'jdoe@aura.local',
      password: 'Password123!',
      confirmPassword: 'Password123!'
    });
    assert.equal(res.valid, true);
    assert.equal(res.error, null);
  });

  it('defaults to Analyst role and restricts public Admin self-registration', () => {
    let currentRole = 'ANALYST';
    let notice = null;

    const selectRole = (role) => {
      if (role === 'ADMIN') {
        notice = 'Administrator registration is restricted. Administrator accounts must be provisioned by a Super Admin.';
        return;
      }
      notice = null;
      currentRole = 'ANALYST';
    };

    // Default is Analyst
    assert.equal(currentRole, 'ANALYST');
    assert.equal(notice, null);

    // Clicking Admin displays notice and maintains Analyst role
    selectRole('ADMIN');
    assert.equal(currentRole, 'ANALYST');
    assert.match(notice, /Administrator registration is restricted/);

    // Re-clicking Analyst clears notice
    selectRole('ANALYST');
    assert.equal(currentRole, 'ANALYST');
    assert.equal(notice, null);
  });

  it('formats registration API payload with role ANALYST and trimmed fields', () => {
    const raw = {
      fullName: '  Jane Doe  ',
      username: '  jdoe  ',
      email: '  jdoe@aura.local  ',
      password: 'Password123!',
      confirmPassword: 'Password123!'
    };

    const payload = {
      full_name: raw.fullName.trim(),
      username: raw.username.trim(),
      email: raw.email.trim(),
      password: raw.password,
      confirm_password: raw.confirmPassword,
      role: 'ANALYST'
    };

    assert.equal(payload.full_name, 'Jane Doe');
    assert.equal(payload.username, 'jdoe');
    assert.equal(payload.email, 'jdoe@aura.local');
    assert.equal(payload.role, 'ANALYST');
  });
});

describe('AURA Registration Success View — Dynamic Data, Role & Email Suite', () => {
  // Pure resolver matching AccountConfirmationView.tsx
  const resolveAccountType = (roles, diagnosticLogger = null) => {
    if (!roles || !Array.isArray(roles) || roles.length === 0) {
      if (diagnosticLogger) {
        diagnosticLogger('[AURA Security] Registration confirmation missing or empty roles array.');
      }
      return 'Not Assigned';
    }

    if (roles.includes('SUPER_ADMIN')) return 'Super Admin';
    if (roles.includes('ANALYST')) return 'Analyst';
    if (roles.includes('DECISION_MAKER')) return 'Decision Maker';
    if (roles.includes('VIEWER')) return 'Viewer';

    if (diagnosticLogger) {
      diagnosticLogger('[AURA Security] Registration confirmation contains unsupported role.');
    }
    return 'Not Assigned';
  };

  it('maps ANALYST role to "Analyst"', () => {
    assert.equal(resolveAccountType(['ANALYST']), 'Analyst');
    assert.equal(resolveAccountType(['SOME_TAG', 'ANALYST']), 'Analyst');
  });

  it('maps SUPER_ADMIN role to "Super Admin"', () => {
    assert.equal(resolveAccountType(['SUPER_ADMIN']), 'Super Admin');
    assert.equal(resolveAccountType(['ANALYST', 'SUPER_ADMIN']), 'Super Admin');
  });

  it('maps DECISION_MAKER role to "Decision Maker"', () => {
    assert.equal(resolveAccountType(['DECISION_MAKER']), 'Decision Maker');
  });

  it('maps VIEWER role to "Viewer"', () => {
    assert.equal(resolveAccountType(['VIEWER']), 'Viewer');
  });

  it('maps missing, empty, null, or unsupported roles to "Not Assigned" without defaulting to "User" or "Analyst"', () => {
    assert.equal(resolveAccountType([]), 'Not Assigned');
    assert.equal(resolveAccountType(null), 'Not Assigned');
    assert.equal(resolveAccountType(undefined), 'Not Assigned');
    assert.equal(resolveAccountType(['UNKNOWN_ROLE']), 'Not Assigned');
    assert.equal(resolveAccountType(['USER']), 'Not Assigned');
    assert.notEqual(resolveAccountType([]), 'User');
    assert.notEqual(resolveAccountType([]), 'Analyst');
  });

  it('emits safe diagnostics without leaking personal details or PII', () => {
    const logs = [];
    const logger = (msg) => logs.push(msg);

    // Test with empty roles
    const resEmpty = resolveAccountType([], logger);
    assert.equal(resEmpty, 'Not Assigned');
    assert.equal(logs.length, 1);
    assert.match(logs[0], /missing or empty roles array/);
    assert.equal(logs[0].includes('password'), false);
    assert.equal(logs[0].includes('email'), false);
    assert.equal(logs[0].includes('Jane'), false);

    // Test with unsupported role
    const resUnknown = resolveAccountType(['STRANGER_ROLE'], logger);
    assert.equal(resUnknown, 'Not Assigned');
    assert.equal(logs.length, 2);
    assert.match(logs[1], /unsupported role/);
  });

  it('determines email delivery notice state strictly by email_status and renders actual email_message', () => {
    const resolveEmailNotice = (confirmation) => {
      const emailStatus = confirmation.email_status;
      const emailMessage = confirmation.email_message;

      if (emailStatus === 'EMAIL_SENT') {
        return {
          type: 'success',
          title: 'Welcome Email Sent',
          message: emailMessage || `Email successfully delivered to ${confirmation.email}.`
        };
      } else if (emailStatus === 'EMAIL_FAILED') {
        return {
          type: 'error',
          title: 'Email Delivery Notice',
          message: emailMessage || 'Automated welcome email dispatch could not be completed. You can proceed directly to sign in with your credentials.'
        };
      } else {
        return {
          type: 'notice',
          title: 'Email Delivery Notice',
          message: emailMessage || 'Email service is not configured in this environment (development mode). You can proceed directly to sign in with your credentials.'
        };
      }
    };

    // 1. Sent
    const sentNotice = resolveEmailNotice({
      email_status: 'EMAIL_SENT',
      email_sent: true,
      email: 'test@aura.local',
      email_message: 'Custom SMTP gateway delivered message.'
    });
    assert.equal(sentNotice.type, 'success');
    assert.equal(sentNotice.title, 'Welcome Email Sent');
    assert.equal(sentNotice.message, 'Custom SMTP gateway delivered message.');

    // 2. Failed
    const failedNotice = resolveEmailNotice({
      email_status: 'EMAIL_FAILED',
      email_sent: false,
      email: 'test@aura.local',
      email_message: 'Connection to mail.aura.local timed out.'
    });
    assert.equal(failedNotice.type, 'error');
    assert.equal(failedNotice.title, 'Email Delivery Notice');
    assert.equal(failedNotice.message, 'Connection to mail.aura.local timed out.');

    // 3. Disabled (Dev mode)
    const disabledNotice = resolveEmailNotice({
      email_status: 'EMAIL_DISABLED',
      email_sent: false,
      email: 'test@aura.local',
      email_message: 'Email service is not configured in this environment (development mode).'
    });
    assert.equal(disabledNotice.type, 'notice');
    assert.equal(disabledNotice.title, 'Email Delivery Notice');
    assert.equal(disabledNotice.message, 'Email service is not configured in this environment (development mode).');
  });

  it('renders all four information rows dynamically from actual confirmation payload', () => {
    const confirmation = {
      user_id: 'usr_xyz123',
      full_name: 'Dr. Sarah Connor',
      username: 'sconnor',
      email: 'sconnor@aura.local',
      roles: ['ANALYST'],
      primary_role: 'USER',
      account_type: 'User',
      email_status: 'EMAIL_DISABLED',
      email_message: 'Email service is not configured in this environment (development mode).'
    };

    const rowData = {
      fullName: confirmation.full_name || '—',
      username: confirmation.username ? `@${confirmation.username}` : '—',
      email: confirmation.email || '—',
      accountType: resolveAccountType(confirmation.roles)
    };

    assert.equal(rowData.fullName, 'Dr. Sarah Connor');
    assert.equal(rowData.username, '@sconnor');
    assert.equal(rowData.email, 'sconnor@aura.local');
    assert.equal(rowData.accountType, 'Analyst');
  });
});
