import React from 'react';
import { ArrowLeft, Shield, FileText, Mail, Info } from 'lucide-react';

export type LegalSupportMode = 'privacy' | 'terms' | 'contact';

interface LegalSupportViewProps {
  mode: LegalSupportMode;
  onChangeMode: (mode: LegalSupportMode) => void;
  onNavigateHome: () => void;
  onNavigateLogin: () => void;
  onNavigateRegister: () => void;
}

export const LegalSupportView: React.FC<LegalSupportViewProps> = ({
  mode,
  onChangeMode,
  onNavigateHome,
  onNavigateLogin,
  onNavigateRegister,
}) => {
  return (
    <div className="min-h-screen bg-gradient-to-br from-[#f6f3ff] via-[#ffffff] to-[#eef2ff] text-slate-900 flex flex-col">
      {/* Header */}
      <header className="border-b border-purple-100 bg-white/90 backdrop-blur-md">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <button
            type="button"
            onClick={onNavigateHome}
            className="inline-flex items-center gap-2 text-xs sm:text-sm font-bold text-purple-700 hover:text-purple-900 transition-colors cursor-pointer"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>Back to AURA Home</span>
          </button>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onNavigateLogin}
              className="px-3.5 py-1.5 rounded-xl text-xs font-bold text-slate-700 hover:bg-purple-50 transition-colors cursor-pointer"
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={onNavigateRegister}
              className="px-3.5 py-1.5 rounded-xl text-xs font-bold text-white bg-[#6d28d9] hover:bg-[#5b21b6] transition-colors cursor-pointer"
            >
              Create Account
            </button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-4xl mx-auto w-full px-4 sm:px-6 py-8 sm:py-10 space-y-6">
        {/* Section Tabs */}
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => onChangeMode('privacy')}
            className={`px-4 py-2 rounded-xl text-xs font-bold inline-flex items-center gap-1.5 transition-all cursor-pointer ${
              mode === 'privacy'
                ? 'bg-[#6d28d9] text-white shadow-xs'
                : 'bg-white text-slate-600 border border-purple-100 hover:bg-purple-50'
            }`}
          >
            <Shield className="w-3.5 h-3.5" />
            <span>Privacy Policy</span>
          </button>
          <button
            type="button"
            onClick={() => onChangeMode('terms')}
            className={`px-4 py-2 rounded-xl text-xs font-bold inline-flex items-center gap-1.5 transition-all cursor-pointer ${
              mode === 'terms'
                ? 'bg-[#6d28d9] text-white shadow-xs'
                : 'bg-white text-slate-600 border border-purple-100 hover:bg-purple-50'
            }`}
          >
            <FileText className="w-3.5 h-3.5" />
            <span>Terms of Service</span>
          </button>
          <button
            type="button"
            onClick={() => onChangeMode('contact')}
            className={`px-4 py-2 rounded-xl text-xs font-bold inline-flex items-center gap-1.5 transition-all cursor-pointer ${
              mode === 'contact'
                ? 'bg-[#6d28d9] text-white shadow-xs'
                : 'bg-white text-slate-600 border border-purple-100 hover:bg-purple-50'
            }`}
          >
            <Mail className="w-3.5 h-3.5" />
            <span>Contact &amp; Support</span>
          </button>
        </div>

        {/* Document Card */}
        <article className="bg-white rounded-3xl border border-purple-100 shadow-sm p-6 sm:p-8 space-y-5 text-xs sm:text-sm text-slate-700 leading-relaxed">
          {mode === 'privacy' && (
            <>
              <div>
                <h1 className="text-2xl font-black text-slate-900">
                  AURA AI — Privacy Policy
                </h1>
                <p className="text-xs text-slate-500 mt-1">
                  Applies to the AURA (Agentic Unified Reasoning Assistance) web application.
                </p>
              </div>

              <section className="space-y-1.5">
                <h2 className="text-sm font-bold text-slate-900">1. Information Collected</h2>
                <p>
                  When you register or are provisioned for an AURA workspace account, the platform
                  collects your <strong>Full Name</strong>, <strong>Username</strong>,{' '}
                  <strong>Email Address</strong>, and a user-chosen <strong>Password</strong>.
                  During operation, AURA also records your assigned workspace role (such as{' '}
                  <code>ANALYST</code>), session/authentication metadata, and request IP address
                  for registration and recovery rate-limiting.
                </p>
              </section>

              <section className="space-y-1.5">
                <h2 className="text-sm font-bold text-slate-900">2. Purpose of Collection</h2>
                <p>
                  Account information is used to create and authenticate your AURA workspace
                  account, enforce Role-Based Access Control (RBAC), deliver password-recovery
                  verification codes when requested, and maintain platform security audit logs.
                </p>
              </section>

              <section className="space-y-1.5">
                <h2 className="text-sm font-bold text-slate-900">
                  3. Password Storage &amp; Authentication Processing
                </h2>
                <p>
                  AURA never stores plaintext passwords. Passwords are hashed using{' '}
                  <code>PBKDF2-HMAC-SHA256</code> with 100,000 iterations and a random 16-byte salt.
                  Authenticated sessions use signed HS256 JWT bearer tokens stored in browser
                  storage (<code>localStorage</code> when &ldquo;Remember this device&rdquo; is
                  checked, or <code>sessionStorage</code> otherwise).
                </p>
              </section>

              <section className="space-y-1.5">
                <h2 className="text-sm font-bold text-slate-900">
                  4. Password Recovery &amp; Email Processing
                </h2>
                <p>
                  If you initiate password recovery, AURA generates a six-digit one-time
                  verification code stored as an HMAC hash (expiring after 10 minutes by default)
                  and delivers it via the configured SMTP email service. After OTP verification, a
                  short-lived <code>HttpOnly</code> reset authorization cookie with a 15-minute
                  window authorizes the password update.
                </p>
              </section>

              <section className="space-y-1.5">
                <h2 className="text-sm font-bold text-slate-900">
                  5. Storage, Audit Metadata &amp; Retention Limitations
                </h2>
                <p>
                  Account records, datasets, investigations, and audit logs are stored in the
                  application&apos;s configured relational database. Authentication and governance
                  actions produce audit records without logging plaintext passwords or secret tokens.
                  Automated self-service account deletion and fixed data-retention schedules are not
                  currently implemented in the platform.
                </p>
              </section>
            </>
          )}

          {mode === 'terms' && (
            <>
              <div>
                <h1 className="text-2xl font-black text-slate-900">
                  AURA AI — Terms of Service
                </h1>
                <p className="text-xs text-slate-500 mt-1">
                  Governing access to the AURA (Agentic Unified Reasoning Assistance) workspace.
                </p>
              </div>

              <section className="space-y-1.5">
                <h2 className="text-sm font-bold text-slate-900">1. Workspace Accounts &amp; Roles</h2>
                <p>
                  Access to AURA datasets, analytics, and investigations requires an authenticated
                  account. Public self-registration automatically assigns the{' '}
                  <code>ANALYST</code> role. Privileged administrative roles are managed separately
                  through Platform Governance.
                </p>
              </section>

              <section className="space-y-1.5">
                <h2 className="text-sm font-bold text-slate-900">2. Acceptable Use</h2>
                <p>
                  You agree to use AURA only for authorized analytical and research workflows, to
                  keep your account credentials confidential, and not to attempt unauthorized access,
                  rate-limit circumvention, or privilege escalation.
                </p>
              </section>

              <section className="space-y-1.5">
                <h2 className="text-sm font-bold text-slate-900">3. Analytical Outputs</h2>
                <p>
                  AURA provides data profiling, statistical analysis, and evidence synthesis to
                  assist human decision-making. Users remain responsible for independently
                  validating analytical conclusions before taking operational action.
                </p>
              </section>
            </>
          )}

          {mode === 'contact' && (
            <>
              <div>
                <h1 className="text-2xl font-black text-slate-900">
                  AURA AI — Contact &amp; Support
                </h1>
                <p className="text-xs text-slate-500 mt-1">
                  Account assistance and workspace access guidance for AURA users.
                </p>
              </div>

              <section className="space-y-2">
                <h2 className="text-sm font-bold text-slate-900">Self-Service Account Recovery</h2>
                <p>
                  If you already have an AURA workspace account and need to reset your password,
                  use the{' '}
                  <button
                    type="button"
                    onClick={onNavigateLogin}
                    className="font-bold text-purple-700 underline cursor-pointer"
                  >
                    Sign In / Forgot Password
                  </button>{' '}
                  workflow to receive a one-time verification code at your registered email address.
                </p>
              </section>

              <section className="p-4 rounded-2xl bg-slate-50 border border-slate-200/80 text-xs sm:text-sm text-slate-700 flex items-start gap-2.5">
                <Info className="w-4 h-4 text-purple-700 shrink-0 mt-0.5" />
                <div>
                  <span className="font-bold text-slate-900 block">
                    Public Support Contact Availability
                  </span>
                  <span>
                    AURA does not currently publish a public support email address or external
                    helpdesk channel. For role changes or workspace provisioning, please contact
                    your AURA workspace administrator directly.
                  </span>
                </div>
              </section>
            </>
          )}
        </article>
      </main>
    </div>
  );
};
