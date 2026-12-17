import React, { useState, useEffect, useRef, Suspense } from 'react';
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import { AuraApi, getStoredToken, clearStoredToken, setStoredToken } from './services/api';
import { Sidebar } from './components/Sidebar';
import { Header } from './components/Header';
import { LoginView } from './views/LoginView';
import { RegisterView } from './views/RegisterView';
import { PublicLandingView } from './views/PublicLandingView';
import { LegalSupportView } from './views/LegalSupportView';
import { AccountConfirmationView } from './views/AccountConfirmationView';
import { ForgotPasswordView } from './views/ForgotPasswordView';
import { CheckEmailView } from './views/CheckEmailView';
import { VerifyOtpView } from './views/VerifyOtpView';
import { ResetPasswordView } from './views/ResetPasswordView';
import { ResetSuccessView } from './views/ResetSuccessView';

function lazyWithRetry<T extends React.ComponentType<any>>(
  importer: () => Promise<{ default: T }>
): React.LazyExoticComponent<T> {
  return React.lazy(async () => {
    const storageKey = 'aura_chunk_reload_attempted';
    try {
      const mod = await importer();
      if (typeof window !== 'undefined') {
        sessionStorage.removeItem(storageKey);
      }
      return mod;
    } catch (error) {
      if (typeof window !== 'undefined' && !sessionStorage.getItem(storageKey)) {
        sessionStorage.setItem(storageKey, '1');
        window.location.reload();
        return new Promise<{ default: T }>(() => {});
      }
      throw error;
    }
  });
}

// Route-level code splitting for authenticated & preview views to minimize initial JS transfer
const LightVioletPreviewView = lazyWithRetry(() => import('./views/LightVioletPreviewView').then((m) => ({ default: m.LightVioletPreviewView })));
const DashboardView = lazyWithRetry(() => import('./views/DashboardView').then((m) => ({ default: m.DashboardView })));
const DatasetsView = lazyWithRetry(() => import('./views/DatasetsView').then((m) => ({ default: m.DatasetsView })));
const MissionCoordinatorView = lazyWithRetry(() => import('./views/MissionCoordinatorView').then((m) => ({ default: m.MissionCoordinatorView })));
const EvidenceAgentView = lazyWithRetry(() => import('./views/EvidenceAgentView').then((m) => ({ default: m.EvidenceAgentView })));
const ProvenanceAgentView = lazyWithRetry(() => import('./views/ProvenanceAgentView').then((m) => ({ default: m.ProvenanceAgentView })));
const ResponsePlannerView = lazyWithRetry(() => import('./views/ResponsePlannerView').then((m) => ({ default: m.ResponsePlannerView })));
const InvestigationsView = lazyWithRetry(() => import('./views/InvestigationsView').then((m) => ({ default: m.InvestigationsView })));
const RecoveryTasksView = lazyWithRetry(() => import('./views/RecoveryTasksView').then((m) => ({ default: m.RecoveryTasksView })));
const ReportsView = lazyWithRetry(() => import('./views/ReportsView').then((m) => ({ default: m.ReportsView })));
const IncidentsView = lazyWithRetry(() => import('./views/IncidentsView').then((m) => ({ default: m.IncidentsView })));
const IncidentDetailView = lazyWithRetry(() => import('./views/IncidentDetailView').then((m) => ({ default: m.IncidentDetailView })));
const IntegrationsView = lazyWithRetry(() => import('./views/IntegrationsView').then((m) => ({ default: m.IntegrationsView })));
const ResponseApprovalsView = lazyWithRetry(() => import('./views/ResponseApprovalsView').then((m) => ({ default: m.ResponseApprovalsView })));
const RecoveryVerificationView = lazyWithRetry(() => import('./views/RecoveryVerificationView').then((m) => ({ default: m.RecoveryVerificationView })));
const SimulationLabView = lazyWithRetry(() => import('./views/SimulationLabView').then((m) => ({ default: m.SimulationLabView })));
const LiveIncidentDemoView = lazyWithRetry(() => import('./views/LiveIncidentDemoView').then((m) => ({ default: m.LiveIncidentDemoView })));
const InvestigationStudioView = lazyWithRetry(() => import('./views/InvestigationStudioView').then((m) => ({ default: m.InvestigationStudioView })));
const OverviewLandingView = lazyWithRetry(() => import('./views/OverviewLandingView').then((m) => ({ default: m.OverviewLandingView })));
const GovernanceView = lazyWithRetry(() => import('./views/GovernanceView').then((m) => ({ default: m.GovernanceView })));

import type { RegistrationConfirmation, AuthTokenResponse, UserProfile, DashboardNavigationParams } from './types';

import { RefreshCw, AlertTriangle, ShieldAlert } from 'lucide-react';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 5,
      retry: 1
    }
  }
});

interface ErrorBoundaryProps {
  children: React.ReactNode;
}
interface ErrorBoundaryState {
  hasError: boolean;
  error: Error | null;
}
class ViewErrorBoundary extends React.Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, error: null };
  }
  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, error };
  }
  componentDidCatch(error: Error, errorInfo: React.ErrorInfo) {
    console.error("View error caught by boundary:", error, errorInfo);
  }
  render() {
    if (this.state.hasError) {
      return (
        <div className="p-8 max-w-xl mx-auto my-8 bg-rose-50 border border-rose-200 rounded-2xl text-center space-y-3">
          <AlertTriangle className="w-10 h-10 text-rose-500 mx-auto" />
          <h3 className="text-sm font-bold text-rose-900">View Rendering Error</h3>
          <p className="text-xs text-rose-700">{this.state.error?.message || 'An unexpected error occurred in this view.'}</p>
          <button
            onClick={() => this.setState({ hasError: false, error: null })}
            className="px-4 py-2 bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold rounded-xl"
          >
            Retry View
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

type AuthViewMode = 
  | 'landing'
  | 'theme_preview'
  | 'login' 
  | 'register' 
  | 'privacy'
  | 'terms'
  | 'contact'
  | 'confirmation' 
  | 'forgot_password' 
  | 'check_email' 
  | 'verify_otp' 
  | 'reset_password' 
  | 'reset_success';

const PROTECTED_ROUTE_TO_VIEW: Record<string, string> = {
  '/overview': 'overview',
  '/data': 'datasets',
  '/investigations': 'investigation',
  '/reports': 'reports',
  '/governance': 'governance',
  '/dashboard': 'dashboard',
};

const VIEW_TO_PROTECTED_ROUTE: Record<string, string> = {
  overview: '/overview',
  datasets: '/data',
  investigation: '/investigations',
  reports: '/reports',
  governance: '/governance',
  dashboard: '/dashboard',
};

function AuraApp() {
  const [activeView, setActiveView] = useState<string>(() => {
    if (typeof window !== 'undefined') {
      return PROTECTED_ROUTE_TO_VIEW[window.location.pathname] || 'overview';
    }
    return 'overview';
  });
  const [canvasNavParams, setCanvasNavParams] = useState<DashboardNavigationParams | null>(null);
  const [investigationNavParams, setInvestigationNavParams] = useState<{ objective?: string; investigationId?: string } | null>(null);
  const [sessionExpiredNotice, setSessionExpiredNotice] = useState<string | null>(null);
  const [forbiddenNotice, setForbiddenNotice] = useState<string | null>(null);
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState<boolean>(false);

  // Authentication State
  const [token, setToken] = useState<string | null>(() => getStoredToken());
  const [currentUser, setCurrentUser] = useState<UserProfile | null>(null);
  const [isUserLoading, setIsUserLoading] = useState<boolean>(() => !!getStoredToken());
  const isAuthenticatedRef = useRef<boolean>(false);
  const [authView, setAuthView] = useState<AuthViewMode>('landing');
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(() => {
    if (typeof window !== 'undefined') {
      return sessionStorage.getItem('aura_active_incident_id') || null;
    }
    return null;
  });
  const [confirmationData, setConfirmationData] = useState<RegistrationConfirmation | null>(null);
  const [recoveryEmail, setRecoveryEmail] = useState<string>(() => {
    if (typeof window !== 'undefined') {
      return sessionStorage.getItem('aura_recovery_email') || '';
    }
    return '';
  });
  const [maskedEmail, setMaskedEmail] = useState<string>(() => {
    if (typeof window !== 'undefined') {
      return sessionStorage.getItem('aura_masked_email') || '';
    }
    return '';
  });
  const [recoveryNotice, setRecoveryNotice] = useState<string | null>(null);

  const navigateAuth = (path: string, mode: AuthViewMode) => {
    if (typeof window !== 'undefined') {
      window.history.pushState(null, '', path);
    }
    setAuthView(mode);
  };

  // Sync URL pathname and parameters with auth view
  useEffect(() => {
    if (typeof window === 'undefined') return;

    const handleLocationChange = () => {
      const path = window.location.pathname;
      const params = new URLSearchParams(window.location.search);
      const actionParam = params.get('action');

      if (actionParam === 'reset_password' || path === '/reset-password') {
        const hasTokenParam = params.has('token');
        const hasOtpVerified = sessionStorage.getItem('aura_otp_verified') === 'true';
        if (!hasTokenParam && !hasOtpVerified) {
          // Guard: Direct access to /reset-password without recovery context or token
          window.history.replaceState(null, '', '/forgot-password');
          setRecoveryNotice('Please verify your email with a recovery code before setting a new password.');
          setAuthView('forgot_password');
          return;
        }
        // Sanitize URL: strip sensitive 'token' and 'action' query parameters while preserving unrelated parameters
        if (params.has('token') || params.has('action')) {
          params.delete('token');
          params.delete('action');
          const remainingQuery = params.toString();
          const cleanUrl = remainingQuery ? `/reset-password?${remainingQuery}` : '/reset-password';
          window.history.replaceState(null, '', cleanUrl);
        }
        setAuthView('reset_password');
      } else if (path === '/forgot-password') {
        setAuthView('forgot_password');
      } else if (path === '/check-email') {
        const storedEmail = sessionStorage.getItem('aura_recovery_email') || recoveryEmail;
        if (!storedEmail) {
          // Guard: Missing recovery context. Redirect to /forgot-password
          window.history.replaceState(null, '', '/forgot-password');
          setRecoveryNotice('Please enter your email or username to start the recovery process.');
          setAuthView('forgot_password');
        } else {
          if (!recoveryEmail) setRecoveryEmail(storedEmail);
          setAuthView('check_email');
        }
      } else if (path === '/verify-otp') {
        const storedEmail = sessionStorage.getItem('aura_recovery_email') || recoveryEmail;
        if (!storedEmail) {
          // Guard: Missing recovery context. Redirect to /forgot-password
          window.history.replaceState(null, '', '/forgot-password');
          setRecoveryNotice('Please enter your email or username to start the recovery process.');
          setAuthView('forgot_password');
        } else {
          if (!recoveryEmail) setRecoveryEmail(storedEmail);
          setAuthView('verify_otp');
        }
      } else if (path === '/reset-success') {
        setAuthView('reset_success');
      } else if (path === '/register') {
        setAuthView('register');
      } else if (path === '/privacy') {
        setAuthView('privacy');
      } else if (path === '/terms') {
        setAuthView('terms');
      } else if (path === '/contact') {
        setAuthView('contact');
      } else if (import.meta.env.DEV && path === '/theme-preview') {
        setAuthView('theme_preview');
      } else if (path === '/login') {
        setAuthView('login');
      } else if (PROTECTED_ROUTE_TO_VIEW[path]) {
        if (!token) {
          sessionStorage.setItem('aura_intended_route', path);
          window.history.replaceState(null, '', '/login');
          setAuthView('login');
        } else {
          setActiveView(PROTECTED_ROUTE_TO_VIEW[path]);
        }
      } else {
        setAuthView('landing');
      }
    };

    handleLocationChange();
    window.addEventListener('popstate', handleLocationChange);
    return () => {
      window.removeEventListener('popstate', handleLocationChange);
    };
  }, [recoveryEmail, token]);

  // Fetch current authenticated user if token exists
  useEffect(() => {
    let isMounted = true;
    if (token) {
      setIsUserLoading(true);
      AuraApi.getCurrentUser()
        .then((user) => {
          if (isMounted) {
            isAuthenticatedRef.current = true;
            setCurrentUser(user);
            setIsUserLoading(false);
            const path = window.location.pathname;
            if (PROTECTED_ROUTE_TO_VIEW[path]) {
              setActiveView(PROTECTED_ROUTE_TO_VIEW[path]);
            } else if (path === '/login' || path === '/register' || path === '/') {
              window.history.replaceState(null, '', '/overview');
              setActiveView('overview');
            }
          }
        })
        .catch(() => {
          if (isMounted) {
            isAuthenticatedRef.current = false;
            clearStoredToken();
            sessionStorage.removeItem('aura_active_incident_id');
            queryClient.clear();
            setToken(null);
            setCurrentUser(null);
            setSessionExpiredNotice(null);
            setIsUserLoading(false);
            const path = window.location.pathname;
            if (PROTECTED_ROUTE_TO_VIEW[path]) {
              sessionStorage.setItem('aura_intended_route', path);
              window.history.replaceState(null, '', '/login');
              setAuthView('login');
            } else if (path === '/login') {
              setAuthView('login');
            } else {
              window.history.replaceState(null, '', '/');
              setAuthView('landing');
            }
          }
        });
    } else {
      isAuthenticatedRef.current = false;
      setCurrentUser(null);
      setIsUserLoading(false);
    }
    return () => {
      isMounted = false;
    };
  }, [token]);

  // Session Expired & Forbidden listeners
  useEffect(() => {
    const handleSessionExpired = (event: any) => {
      const wasAuthenticated = isAuthenticatedRef.current;
      isAuthenticatedRef.current = false;
      clearStoredToken();
      sessionStorage.removeItem('aura_active_incident_id');
      setToken(null);
      setCurrentUser(null);
      setIsUserLoading(false);
      queryClient.clear();
      if (wasAuthenticated) {
        const msg = event.detail?.message || 'Your session has expired. Please sign in again to continue.';
        setSessionExpiredNotice(msg);
        window.history.replaceState(null, '', '/login');
        setAuthView('login');
      } else {
        setSessionExpiredNotice(null);
      }
    };

    const handleForbidden = (event: any) => {
      setForbiddenNotice(event.detail?.message || 'You do not have permission for this action.');
      setTimeout(() => setForbiddenNotice(null), 6000);
    };

    window.addEventListener('aura:session-expired', handleSessionExpired);
    window.addEventListener('aura:forbidden', handleForbidden);
    return () => {
      window.removeEventListener('aura:session-expired', handleSessionExpired);
      window.removeEventListener('aura:forbidden', handleForbidden);
    };
  }, []);

  // Clear transient toasts upon active view navigation
  useEffect(() => {
    setForbiddenNotice(null);
  }, [activeView]);

  // Session Query — only runs after token is validated via /auth/me
  const { data: session, isLoading: isSessionLoading } = useQuery({
    queryKey: ['session'],
    queryFn: () => AuraApi.getOrCreateSession(),
    enabled: !!token && !!currentUser,
  });

  const navigateWorkspace = (nextView: string) => {
    setActiveView(nextView);
    if (typeof window !== 'undefined' && VIEW_TO_PROTECTED_ROUTE[nextView]) {
      const targetPath = VIEW_TO_PROTECTED_ROUTE[nextView];
      if (window.location.pathname !== targetPath) {
        window.history.pushState(null, '', targetPath);
      }
    }
    if (token) {
      AuraApi.getCurrentUser()
        .then((freshUser) => {
          setCurrentUser(freshUser);
        })
        .catch(() => {
          // 401 responses dispatch aura:session-expired via fetchWithAuth
        });
    }
  };

  const handleLoginSuccess = (authData: AuthTokenResponse) => {
    isAuthenticatedRef.current = true;
    setStoredToken(authData.access_token);
    setToken(authData.access_token);
    const userProfile: UserProfile = {
      id: authData.user_id,
      username: authData.username,
      email: authData.email,
      full_name: authData.full_name,
      is_active: true,
      roles: authData.roles,
      primary_role: authData.primary_role,
      permissions: authData.permissions,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
    setCurrentUser(userProfile);
    setSessionExpiredNotice(null);

    const intendedRoute = typeof window !== 'undefined' ? sessionStorage.getItem('aura_intended_route') : null;
    if (typeof window !== 'undefined') {
      sessionStorage.removeItem('aura_intended_route');
    }

    if (intendedRoute && PROTECTED_ROUTE_TO_VIEW[intendedRoute]) {
      const targetView = PROTECTED_ROUTE_TO_VIEW[intendedRoute];
      setActiveView(targetView);
      window.history.pushState(null, '', intendedRoute);
      return;
    }

    // If an incident was previously selected in this browser session, restore to that incident workspace
    const storedInc = typeof window !== 'undefined' ? sessionStorage.getItem('aura_active_incident_id') : null;
    if (storedInc) {
      setSelectedIncidentId(storedInc);
      setActiveView('incident_detail');
      window.history.pushState(null, '', '/overview');
    } else {
      setActiveView('overview');
      window.history.pushState(null, '', '/overview');
    }
  };

  const handleRegistrationSuccess = (confirmation: RegistrationConfirmation) => {
    setConfirmationData(confirmation);
    setAuthView('confirmation');
  };

  const handleLogout = async () => {
    try {
      await AuraApi.logout();
    } catch {
      // Ignore network errors during logout
    } finally {
      isAuthenticatedRef.current = false;
      clearStoredToken();
      if (typeof window !== 'undefined') {
        sessionStorage.removeItem('aura_intended_route');
        window.history.pushState(null, '', '/login');
      }
      setToken(null);
      setCurrentUser(null);
      setSessionExpiredNotice(null);
      setAuthView('login');
      queryClient.clear();
    }
  };

  // -------------------------------------------------------------
  // Unauthenticated Views Routing
  // -------------------------------------------------------------
  if (!token || (!isUserLoading && !currentUser)) {
    if (import.meta.env.DEV && authView === 'theme_preview') {
      return (
        <Suspense fallback={<div className="min-h-screen flex items-center justify-center bg-[#F6F3FF] text-xs font-semibold text-[#62577C]">Loading preview...</div>}>
          <LightVioletPreviewView onNavigateHome={() => navigateAuth('/', 'landing')} />
        </Suspense>
      );
    }
    if (authView === 'privacy' || authView === 'terms' || authView === 'contact') {
      return (
        <LegalSupportView
          mode={authView}
          onChangeMode={(nextMode) => navigateAuth(`/${nextMode}`, nextMode)}
          onNavigateHome={() => navigateAuth('/', 'landing')}
          onNavigateLogin={() => navigateAuth('/login', 'login')}
          onNavigateRegister={() => navigateAuth('/register', 'register')}
        />
      );
    }
    if (authView === 'register') {
      return (
        <RegisterView
          onSuccess={handleRegistrationSuccess}
          onNavigateLogin={() => navigateAuth('/login', 'login')}
          onNavigateHome={() => navigateAuth('/', 'landing')}
          onNavigatePrivacy={() => navigateAuth('/privacy', 'privacy')}
          onNavigateTerms={() => navigateAuth('/terms', 'terms')}
          onNavigateContact={() => navigateAuth('/contact', 'contact')}
        />
      );
    }
    if (authView === 'confirmation' && confirmationData) {
      return (
        <AccountConfirmationView
          confirmation={confirmationData}
          onNavigateLogin={() => navigateAuth('/login', 'login')}
        />
      );
    }
    if (authView === 'forgot_password') {
      return (
        <ForgotPasswordView
          initialNotice={recoveryNotice}
          onNavigateLogin={() => {
            setRecoveryNotice(null);
            navigateAuth('/login', 'login');
          }}
          onSubmitSuccess={(email) => {
            setRecoveryNotice(null);
            setRecoveryEmail(email);
            sessionStorage.setItem('aura_recovery_email', email);
            navigateAuth('/check-email', 'check_email');
          }}
          onNavigatePrivacy={() => navigateAuth('/privacy', 'privacy')}
          onNavigateTerms={() => navigateAuth('/terms', 'terms')}
          onNavigateContact={() => navigateAuth('/contact', 'contact')}
        />
      );
    }
    if (authView === 'check_email') {
      return (
        <CheckEmailView
          email={recoveryEmail}
          onNavigateVerifyOtp={() => navigateAuth('/verify-otp', 'verify_otp')}
          onNavigateLogin={() => navigateAuth('/login', 'login')}
        />
      );
    }
    if (authView === 'verify_otp') {
      return (
        <VerifyOtpView
          email={recoveryEmail}
          maskedEmail={maskedEmail}
          onVerificationSuccess={(mEmail) => {
            sessionStorage.setItem('aura_otp_verified', 'true');
            if (mEmail) {
              setMaskedEmail(mEmail);
              sessionStorage.setItem('aura_masked_email', mEmail);
            }
            navigateAuth('/reset-password', 'reset_password');
          }}
          onNavigateLogin={() => navigateAuth('/login', 'login')}
        />
      );
    }
    if (authView === 'reset_password') {
      return (
        <ResetPasswordView
          onResetSuccess={() => {
            sessionStorage.removeItem('aura_recovery_email');
            sessionStorage.removeItem('aura_masked_email');
            sessionStorage.removeItem('aura_otp_verified');
            navigateAuth('/reset-success', 'reset_success');
          }}
          onRestartRecovery={() => {
            sessionStorage.removeItem('aura_otp_verified');
            setRecoveryNotice(null);
            navigateAuth('/forgot-password', 'forgot_password');
          }}
          onNavigateLogin={() => {
            sessionStorage.removeItem('aura_otp_verified');
            navigateAuth('/login', 'login');
          }}
        />
      );
    }
    if (authView === 'reset_success') {
      return (
        <ResetSuccessView
          onNavigateLogin={() => navigateAuth('/login', 'login')}
        />
      );
    }
    if (authView === 'login') {
      return (
        <LoginView
          onSuccess={handleLoginSuccess}
          onNavigateRegister={() => navigateAuth('/register', 'register')}
          onNavigateForgotPassword={() => {
            setRecoveryNotice(null);
            navigateAuth('/forgot-password', 'forgot_password');
          }}
          onNavigateHome={() => navigateAuth('/', 'landing')}
          onNavigatePrivacy={() => navigateAuth('/privacy', 'privacy')}
          onNavigateTerms={() => navigateAuth('/terms', 'terms')}
          onNavigateContact={() => navigateAuth('/contact', 'contact')}
          initialNotice={sessionExpiredNotice}
        />
      );
    }
    return (
      <PublicLandingView
        onNavigateLogin={() => navigateAuth('/login', 'login')}
        onNavigateRegister={() => navigateAuth('/register', 'register')}
        onNavigatePrivacy={() => navigateAuth('/privacy', 'privacy')}
        onNavigateTerms={() => navigateAuth('/terms', 'terms')}
        onNavigateContact={() => navigateAuth('/contact', 'contact')}
      />
    );
  }

  const handleSelectIncident = (incId: string) => {
    setSelectedIncidentId(incId);
    if (typeof window !== 'undefined') {
      if (incId) {
        sessionStorage.setItem('aura_active_incident_id', incId);
      } else {
        sessionStorage.removeItem('aura_active_incident_id');
      }
    }
  };

  // -------------------------------------------------------------
  // Authenticated State Loading
  // -------------------------------------------------------------
  if (isUserLoading) {
    return (
      <div className="flex items-center justify-center h-screen bg-slate-900 text-slate-300 gap-3">
        <RefreshCw className="w-5 h-5 animate-spin text-indigo-500" />
        <span className="text-sm font-semibold">Authenticating user session...</span>
      </div>
    );
  }

  if (isSessionLoading || !currentUser) {
    return (
      <div className="flex items-center justify-center h-screen bg-slate-50 text-slate-600 gap-3">
        <RefreshCw className="w-5 h-5 animate-spin text-indigo-600" />
        <span className="text-sm font-semibold">Initializing AURA AI Session...</span>
      </div>
    );
  }

  // -------------------------------------------------------------
  // Authenticated Main Workspace
  // -------------------------------------------------------------
  return (
    <div className="flex h-screen bg-[#F6F3FF] text-[#24213A] overflow-hidden font-sans">
      <Sidebar
        session={session || null}
        currentUser={currentUser}
        activeView={activeView}
        setActiveView={navigateWorkspace}
        mobileOpen={mobileSidebarOpen}
        onCloseMobile={() => setMobileSidebarOpen(false)}
      />

      <div className="flex-1 flex flex-col h-screen overflow-hidden min-w-0">
        <Header
          session={session || null}
          currentUser={currentUser}
          activeView={activeView}
          onNavigateSettings={() => navigateWorkspace('settings')}
          onLogout={handleLogout}
          onOpenMobileMenu={() => setMobileSidebarOpen(true)}
        />

        <main className="flex-1 overflow-y-auto bg-[#F6F3FF] p-6 md:p-8">
          <ViewErrorBoundary key={activeView}>
            <Suspense fallback={<div className="p-8 text-center text-xs font-semibold text-slate-500">Loading workspace...</div>}>
          {activeView === 'overview' && (
            <OverviewLandingView
              onNavigateToInvestigation={(params) => {
                if (params) setInvestigationNavParams(params);
                navigateWorkspace('investigation');
              }}
              onNavigateToCanvas={(params) => {
                if (params) setCanvasNavParams(params);
                navigateWorkspace('dashboard');
              }}
              onNavigate={(view) => navigateWorkspace(view)}
            />
          )}

          {(activeView === 'investigation' || activeView === 'agents') && (
            <InvestigationStudioView
              onNavigateToCanvas={(params) => {
                setCanvasNavParams(params);
                setActiveView('dashboard');
              }}
              onNavigate={(view) => setActiveView(view)}
              initialObjective={investigationNavParams?.objective}
              initialInvestigationId={investigationNavParams?.investigationId}
              onClearNavigationParams={() => setInvestigationNavParams(null)}
            />
          )}

          {(activeView === 'dashboard' || activeView === 'models') && (
            <DashboardView
              onNavigate={(view) => setActiveView(view)}
              navigationParams={canvasNavParams}
              onClearNavigationParams={() => setCanvasNavParams(null)}
              initialTab={activeView === 'models' ? 'predictive' : undefined}
            />
          )}

          {(activeView === 'datasets' || activeView === 'cleaning') && (
            <DatasetsView
              onNavigate={(view) => setActiveView(view)}
              initialTab={activeView === 'cleaning' ? 'cleaning' : undefined}
            />
          )}

          {(activeView === 'governance' || activeView === 'audit' || activeView === 'benchmarks' || activeView === 'settings' || activeView === 'user_management' || activeView === 'users' || activeView === 'audit_logs') && (
            <GovernanceView
              currentUser={currentUser}
              onLogout={handleLogout}
              initialTab={
                activeView === 'benchmarks' ? 'benchmarks' :
                activeView === 'settings' ? 'settings' :
                (activeView === 'user_management' || activeView === 'users') ? 'users' :
                'audit'
              }
            />
          )}

          {activeView === 'live_demo' && (
            <LiveIncidentDemoView
              currentUser={currentUser}
              onNavigateToReports={(incId) => {
                if (incId) handleSelectIncident(incId);
                setActiveView('reports');
              }}
              onNavigateToWorkspace={(incId) => {
                handleSelectIncident(incId);
                setActiveView('incident_detail');
              }}
            />
          )}

          {activeView === 'incidents' && (
            <IncidentsView
              onSelectIncident={(incId) => {
                handleSelectIncident(incId);
                setActiveView('incident_detail');
              }}
              onNavigateToLiveDemo={() => setActiveView('live_demo')}
            />
          )}

          {activeView === 'incident_detail' && (
            <IncidentDetailView
              incidentId={selectedIncidentId || ''}
              onBack={() => setActiveView('incidents')}
              onNavigateToReports={() => setActiveView('reports')}
            />
          )}

          {activeView === 'integrations' && (
            <IntegrationsView />
          )}

          {activeView === 'response_approvals' && (
            <ResponseApprovalsView
              selectedIncidentId={selectedIncidentId}
              onNavigateToIncident={(incId) => {
                handleSelectIncident(incId);
                setActiveView('incident_detail');
              }}
            />
          )}

          {activeView === 'recovery_verification' && (
            <RecoveryVerificationView
              selectedIncidentId={selectedIncidentId}
              onNavigateToIncident={(incId) => {
                handleSelectIncident(incId);
                setActiveView('incident_detail');
              }}
            />
          )}

          {activeView === 'simulation_lab' && (
            <SimulationLabView
              currentUser={currentUser}
              onNavigateView={(view, incId) => {
                if (incId) handleSelectIncident(incId);
                setActiveView(view);
              }}
            />
          )}

          {activeView === 'investigations' && (
            <div className="max-w-7xl mx-auto">
              <InvestigationsView currentUser={currentUser} />
            </div>
          )}

          {activeView === 'recovery_tasks' && (
            <div className="max-w-7xl mx-auto">
              <RecoveryTasksView currentUser={currentUser} />
            </div>
          )}

          {activeView === 'reports' && (
            <div className="max-w-7xl mx-auto">
              <ReportsView
                currentUser={currentUser}
                onNavigate={(view) => setActiveView(view)}
                selectedIncidentId={selectedIncidentId}
                onNavigateToIncident={(incId) => {
                  handleSelectIncident(incId);
                  setActiveView('incident_detail');
                }}
              />
            </div>
          )}

          {activeView === 'agent_mission' && (
            <div className="max-w-7xl mx-auto">
              <MissionCoordinatorView currentUser={currentUser} />
            </div>
          )}

          {activeView === 'agent_evidence' && (
            <div className="max-w-7xl mx-auto">
              <EvidenceAgentView currentUser={currentUser} />
            </div>
          )}

          {activeView === 'agent_provenance' && (
            <div className="max-w-7xl mx-auto">
              <ProvenanceAgentView currentUser={currentUser} />
            </div>
          )}

          {activeView === 'agent_planner' && (
            <div className="max-w-7xl mx-auto">
              <ResponsePlannerView currentUser={currentUser} />
            </div>
          )}

            </Suspense>
          </ViewErrorBoundary>
        </main>

      </div>

      {forbiddenNotice && (
        <div className="fixed bottom-6 right-6 z-50 bg-amber-500/90 text-white px-4 py-3 rounded-xl shadow-xl flex items-center gap-3 backdrop-blur-sm border border-amber-400">
          <ShieldAlert className="w-5 h-5 flex-shrink-0" />
          <span className="text-xs font-semibold">{forbiddenNotice}</span>
          <button onClick={() => setForbiddenNotice(null)} className="text-white/80 hover:text-white text-xs ml-2 cursor-pointer font-bold">✕</button>
        </div>
      )}

      {sessionExpiredNotice && (
        <div className="fixed inset-0 z-50 bg-slate-900/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl p-6 max-w-md w-full shadow-2xl border border-slate-200 text-center">
            <div className="w-12 h-12 rounded-full bg-rose-50 text-rose-600 flex items-center justify-center mx-auto mb-4">
              <AlertTriangle className="w-6 h-6" />
            </div>
            <h3 className="text-base font-bold text-slate-900 mb-2">Session Expired</h3>
            <p className="text-xs text-slate-600 mb-6">{sessionExpiredNotice}</p>
            <button
              onClick={() => {
                clearStoredToken();
                setToken(null);
                setCurrentUser(null);
                queryClient.clear();
                setAuthView('login');
              }}
              className="w-full py-2.5 rounded-xl bg-indigo-600 text-white font-semibold text-xs hover:bg-indigo-700 transition cursor-pointer"
            >
              Sign in again
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuraApp />
    </QueryClientProvider>
  );
}
