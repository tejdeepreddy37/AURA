import React, { useState, useEffect, useRef } from 'react';
import {
  Activity,
  ShieldAlert,
  ShieldCheck,
  CheckCircle2,
  AlertTriangle,
  Lock,
  Key,
  DollarSign,
  CreditCard,
  Database,
  RefreshCw,
  Play,
  Search,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Ban,
  Check,
  Zap,
  Eye,
  FileText,
  GitBranch,
  Crosshair,
  UserX,
} from 'lucide-react';
import { AuraApi } from '../services/api';
import type {
  UserProfile,
  IncidentDetailResponse,
  RecoveryVerificationSchema,
  IncidentEvidenceSchema,
} from '../types';

interface LiveIncidentDemoViewProps {
  currentUser: UserProfile | null;
  onNavigateToReports?: (incidentId?: string) => void;
  onNavigateToWorkspace?: (incidentId: string) => void;
}

interface ScenarioOption {
  id: string;
  name: string;
  badge: string;
  description: string;
}

const AVAILABLE_SCENARIOS: ScenarioOption[] = [
  {
    id: 'PHISHING_UNAUTHORIZED_TRANSFER',
    name: 'Financial Phishing & Unauthorized Transfer',
    badge: 'FLAGSHIP CYBER BREACH',
    description: 'Spear phishing against USR-1042 compromises credentials, initiating a rogue session and fraudulent ₹50,000 debit from ACC-10428.',
  },
  {
    id: 'FAKE_OTP_ACCOUNT_COMPROMISE',
    name: 'Fake OTP Interception & Account Takeover',
    badge: 'OTP HARVEST',
    description: 'Simulates intercepted OTP codes leading to synthetic account transfer attempts on protected banking endpoints.',
  },
  {
    id: 'ACCOUNT_TAKEOVER_RAPID_TRANSFERS',
    name: 'Credential Stuffing & Velocity Breach',
    badge: 'VELOCITY ATO',
    description: 'Simulates credential stuffing and high-velocity outbound transfer attempts triggering velocity anomalies and policy containment.',
  },
];

export const LiveIncidentDemoView: React.FC<LiveIncidentDemoViewProps> = ({
  currentUser,
  onNavigateToReports,
  onNavigateToWorkspace,
}) => {
  const [selectedScenarioId, setSelectedScenarioId] = useState<string>('PHISHING_UNAUTHORIZED_TRANSFER');
  const [activeIncidentId, setActiveIncidentId] = useState<string>(() => {
    return sessionStorage.getItem('aura_active_incident_id') || '';
  });
  const [activeInstanceId, setActiveInstanceId] = useState<string>(() => {
    return sessionStorage.getItem('aura_active_instance_id') || '';
  });

  const [incidentDetail, setIncidentDetail] = useState<IncidentDetailResponse | null>(null);
  const [loadingIncident, setLoadingIncident] = useState<boolean>(false);
  const [startingDemo, setStartingDemo] = useState<boolean>(false);
  const [demoError, setDemoError] = useState<string | null>(null);
  const [demoSuccessMsg, setDemoSuccessMsg] = useState<string | null>(null);

  // Timeline & Filters
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [selectedSeverityFilter, setSelectedSeverityFilter] = useState<'ALL' | 'CRITICAL' | 'HIGH' | 'LOW'>('ALL');
  const [expandedEventId, setExpandedEventId] = useState<string | null>(null);
  const [highlightedReferenceId, setHighlightedReferenceId] = useState<string | null>(null);
  const [referenceFeedback, setReferenceFeedback] = useState<string | null>(null);

  // Right-Rail Tab State
  const [activeRightTab, setActiveRightTab] = useState<'agents' | 'relationships' | 'governance' | 'ledger'>('governance');
  const [agentSpecialistTab, setAgentSpecialistTab] = useState<'bea' | 'cpa' | 'mrc' | 'planner'>('bea');

  // Governance & Action State
  const [proposingAction, setProposingAction] = useState<boolean>(false);
  const [approvingExecutionId, setApprovingExecutionId] = useState<string | null>(null);
  const [executingActionId, setExecutingActionId] = useState<string | null>(null);
  const [verifyingRecovery, setVerifyingRecovery] = useState<boolean>(false);
  const [verificationResult, setVerificationResult] = useState<RecoveryVerificationSchema | null>(null);

  const pollingRef = useRef<any>(null);

  // Derived state
  const latestExecution = incidentDetail?.executions?.[incidentDetail.executions.length - 1];
  const primaryOption = incidentDetail?.planner_result?.options?.find(
    (o) => o.action_type === 'FULL_REMEDIATION'
  ) || incidentDetail?.planner_result?.options?.[0];
  const isApproved = latestExecution?.status === 'APPROVED' || latestExecution?.status === 'EXECUTED';
  const isExecuted = latestExecution?.status === 'EXECUTED';
  const isRecovered =
    incidentDetail?.incident?.lifecycle_state === 'RESOLVED' ||
    verificationResult?.verification_outcome === 'RECOVERED';

  // 1. Fetch incident detail from backend
  const fetchIncidentDetail = async (incId: string, showLoading: boolean = false) => {
    if (!incId) return;
    if (showLoading) setLoadingIncident(true);
    try {
      const detail = await AuraApi.getIncidentDetail(incId);
      setIncidentDetail(detail);

      const inst = detail.incident?.simulator_instance_id || detail.incident?.instance_id;
      if (inst) {
        setActiveInstanceId(inst);
        sessionStorage.setItem('aura_active_instance_id', inst);
      }

      if (detail.verifications && detail.verifications.length > 0) {
        setVerificationResult(detail.verifications[detail.verifications.length - 1]);
      }
    } catch (err: any) {
      if (showLoading) {
        setDemoError(err.message || 'Failed to load incident detail.');
      }
    } finally {
      if (showLoading) setLoadingIncident(false);
    }
  };

  // Controlled backend polling every 3.5s
  useEffect(() => {
    if (activeIncidentId) {
      fetchIncidentDetail(activeIncidentId, !incidentDetail);
      pollingRef.current = setInterval(() => {
        fetchIncidentDetail(activeIncidentId, false);
      }, 3500);
    }
    return () => {
      if (pollingRef.current) clearInterval(pollingRef.current);
    };
  }, [activeIncidentId]);

  // Launch Fresh Investigation
  const handleLaunchFreshInvestigation = async () => {
    setStartingDemo(true);
    setDemoError(null);
    setDemoSuccessMsg(null);
    setIncidentDetail(null);
    setVerificationResult(null);

    try {
      const res = await AuraApi.launchIncident({
        scenario_id: selectedScenarioId,
        total_steps: 5,
      });

      const freshInc = res.incident;
      setActiveIncidentId(freshInc.id);
      sessionStorage.setItem('aura_active_incident_id', freshInc.id);

      const instId = freshInc.simulator_instance_id || freshInc.instance_id || '';
      if (instId) {
        setActiveInstanceId(instId);
        sessionStorage.setItem('aura_active_instance_id', instId);
      }

      setDemoSuccessMsg(
        `Active cyber investigation initiated: ${freshInc.incident_number}. Grounded evidence ingested from banking gateway.`
      );

      await fetchIncidentDetail(freshInc.id, true);
    } catch (err: any) {
      setDemoError(err.message || 'Failed to start investigation.');
    } finally {
      setStartingDemo(false);
    }
  };

  // Submit Action Proposal
  const handleProposeRemediation = async () => {
    if (!incidentDetail?.incident || !primaryOption) return;
    setProposingAction(true);
    setDemoError(null);
    try {
      await AuraApi.proposeAction({
        proposal_id: `prop-${Date.now()}`,
        instance_id: activeInstanceId || incidentDetail.incident.id,
        incident_id: incidentDetail.incident.id,
        proposing_agent: 'RESPONSE_PLANNER',
        proposed_action: primaryOption.action_type || 'FULL_REMEDIATION',
        target_resource: primaryOption.target_resource || 'BANKING_LEDGER:ACC-10428',
        evidence_references: primaryOption.evidence_references || [],
        risk_level: primaryOption.risk_assessment?.risk_level || 'HIGH',
        reversibility: primaryOption.risk_assessment?.reversibility ?? true,
      });

      setDemoSuccessMsg('Containment proposal submitted to GovernanceGate policy enforcement.');
      await fetchIncidentDetail(incidentDetail.incident.id, false);
      setActiveRightTab('governance');
    } catch (err: any) {
      setDemoError(err.message || 'Failed to submit proposal.');
    } finally {
      setProposingAction(false);
    }
  };

  // Human Operator Approval
  const handleApproveProposal = async (executionId: string) => {
    setApprovingExecutionId(executionId);
    setDemoError(null);
    try {
      await AuraApi.approveAction({ execution_id: executionId });
      setDemoSuccessMsg('GovernanceGate check passed. Operator authorization logged. Single-use execution token issued.');
      if (activeIncidentId) await fetchIncidentDetail(activeIncidentId, false);
    } catch (err: any) {
      setDemoError(err.message || 'Failed to approve action.');
    } finally {
      setApprovingExecutionId(null);
    }
  };

  // Execute Containment Action
  const handleExecuteAction = async (executionId: string, token: string) => {
    setExecutingActionId(executionId);
    setDemoError(null);
    try {
      await AuraApi.executeAction({
        execution_id: executionId,
        single_use_token: token,
      });
      setDemoSuccessMsg('Containment executed on gateway. Account ACC-10428 isolated. Subsequent attacker retry blocked.');
      if (activeIncidentId) await fetchIncidentDetail(activeIncidentId, false);
      setActiveRightTab('ledger');
    } catch (err: any) {
      setDemoError(err.message || 'Failed to execute action.');
    } finally {
      setExecutingActionId(null);
    }
  };

  // Independent Recovery Verification
  const handleVerifyRecovery = async () => {
    if (!activeInstanceId && !activeIncidentId) return;
    setVerifyingRecovery(true);
    setDemoError(null);
    try {
      const res = await AuraApi.verifyRecovery({
        instance_id: activeInstanceId || activeIncidentId,
      });
      setVerificationResult(res);
      setDemoSuccessMsg('Independent recovery verification complete! Balance reconciled and threat neutralized.');
      if (activeIncidentId) await fetchIncidentDetail(activeIncidentId, false);
    } catch (err: any) {
      setDemoError(err.message || 'Independent verification check failed.');
    } finally {
      setVerifyingRecovery(false);
    }
  };

  // Financial Metrics from Source of Truth
  const ledger = incidentDetail?.sandbox_ledger;
  const initialBal = ledger?.initial_balance ?? 125000.0;
  const currentBal =
    ledger?.current_balance ?? (isRecovered ? 125000.0 : isExecuted ? 75000.0 : 75000.0);
  const confirmedLoss = incidentDetail?.incident?.confirmed_loss ?? 50000.0;
  const preventedLoss = isExecuted ? 25000.0 : (incidentDetail?.incident?.prevented_loss ?? 0.0);
  const recoveredAmount = isRecovered ? 50000.0 : (incidentDetail?.incident?.recovered_amount ?? 0.0);
  const attemptedExposure = confirmedLoss + preventedLoss;
  const outstandingLoss = Math.max(0.0, confirmedLoss - recoveredAmount);

  // Raw Timeline Evidence
  const rawTimeline = incidentDetail?.evidence_timeline || [];

  // Filtered Evidence Timeline
  const filteredEvidence = rawTimeline.filter((ev) => {
    if (selectedSeverityFilter === 'CRITICAL') {
      const isCrit =
        ev.audit_payload_json?.event?.includes('UNAUTHORIZED') ||
        ev.metrics_json?.unauthorized_transfer_inr ||
        ev.audit_payload_json?.event?.includes('SUSPICIOUS_LOGIN');
      if (!isCrit) return false;
    }
    if (selectedSeverityFilter === 'HIGH') {
      const isHigh =
        ev.audit_payload_json?.event?.includes('CREDENTIAL') ||
        ev.audit_payload_json?.event?.includes('RETRY');
      if (!isHigh) return false;
    }
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      const match =
        ev.evidence_type.toLowerCase().includes(q) ||
        (ev.target_gateway_id || '').toLowerCase().includes(q) ||
        (ev.notes || '').toLowerCase().includes(q) ||
        JSON.stringify(ev.audit_payload_json || {}).toLowerCase().includes(q);
      if (!match) return false;
    }
    return true;
  });

  // Evidence Reference Navigation & Cross-Referencing (Requirement F & Requirement 4)
  const handleReferenceClick = (refId: string) => {
    if (!refId) return;
    setReferenceFeedback(null);
    const cleanRef = refId.trim();

    const matchedEv = rawTimeline.find(
      (ev) =>
        ev.id === cleanRef ||
        ev.audit_payload_json?.transaction_id === cleanRef ||
        ev.audit_payload_json?.session_id === cleanRef ||
        ev.audit_payload_json?.event === cleanRef ||
        ev.metrics_json?.observation_id === cleanRef ||
        (cleanRef.startsWith('obs_') && ev.notes?.includes(cleanRef))
    );

    if (matchedEv) {
      const isVisibleInStream = filteredEvidence.some((e) => e.id === matchedEv.id);
      if (!isVisibleInStream) {
        setReferenceFeedback(
          `Reference "${cleanRef}" (Event ${matchedEv.id.slice(0, 8)}...) is recorded in this incident, but is currently hidden by active severity filters or search.`
        );
        setTimeout(() => setReferenceFeedback(null), 5000);
        return;
      }

      setHighlightedReferenceId(matchedEv.id);
      setExpandedEventId(matchedEv.id);
      setTimeout(() => {
        const el = document.getElementById(`evidence-card-${matchedEv.id}`);
        if (el) {
          el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
      }, 50);
    } else {
      setReferenceFeedback(
        `Authoritative reference "${cleanRef}" is not present in the current incident activity stream.`
      );
      setTimeout(() => setReferenceFeedback(null), 5000);
    }
  };

  const criticalCount = rawTimeline.filter(
    (e) =>
      e.audit_payload_json?.event?.includes('UNAUTHORIZED') ||
      e.metrics_json?.unauthorized_transfer_inr ||
      e.audit_payload_json?.event?.includes('SUSPICIOUS')
  ).length;

  const getEventVisuals = (ev: IncidentEvidenceSchema) => {
    const eventName = ev.audit_payload_json?.event || ev.evidence_type;
    if (eventName.includes('CREDENTIAL')) {
      return {
        icon: Key,
        title: 'Credential Harvest Detected',
        severity: 'CRITICAL',
        color: 'border-rose-500/40 text-rose-400 bg-rose-500/10',
        badgeColor: 'border-rose-500/30 text-rose-400 bg-rose-950/40',
      };
    }
    if (eventName.includes('LOGIN') || eventName.includes('ROGUE')) {
      return {
        icon: UserX,
        title: 'Rogue Authentication Session',
        severity: 'CRITICAL',
        color: 'border-rose-500/40 text-rose-400 bg-rose-500/10',
        badgeColor: 'border-rose-500/30 text-rose-400 bg-rose-950/40',
      };
    }
    if (eventName.includes('UNAUTHORIZED') || eventName.includes('TRANSACTION')) {
      return {
        icon: CreditCard,
        title: 'Unauthorized Wire Transfer (TXN-92881)',
        severity: 'CRITICAL',
        color: 'border-rose-500/40 text-rose-400 bg-rose-500/10',
        badgeColor: 'border-rose-500/30 text-rose-400 bg-rose-950/40',
      };
    }
    if (eventName.includes('LEDGER_IMPACT')) {
      return {
        icon: DollarSign,
        title: 'Ledger Balance Discrepancy',
        severity: 'HIGH',
        color: 'border-amber-500/40 text-amber-400 bg-amber-500/10',
        badgeColor: 'border-amber-500/30 text-amber-400 bg-amber-950/40',
      };
    }
    if (eventName.includes('RETRY_BLOCKED') || eventName.includes('BLOCKED')) {
      return {
        icon: Ban,
        title: 'Attacker Retry Intercepted & Blocked',
        severity: 'BLOCKED',
        color: 'border-teal-500/40 text-teal-300 bg-teal-500/10',
        badgeColor: 'border-teal-500/30 text-teal-300 bg-teal-950/40',
      };
    }
    if (eventName.includes('RECOVERY') || eventName.includes('RECONCILED')) {
      return {
        icon: CheckCircle2,
        title: 'Controlled Ledger Reconciliation (REC-92881)',
        severity: 'RECOVERED',
        color: 'border-emerald-500/40 text-emerald-300 bg-emerald-500/10',
        badgeColor: 'border-emerald-500/30 text-emerald-300 bg-emerald-950/40',
      };
    }
    return {
      icon: Activity,
      title: 'Baseline Banking Telemetry Observation',
      severity: 'LOW',
      color: 'border-cyan-500/40 text-cyan-300 bg-cyan-500/10',
      badgeColor: 'border-cyan-500/30 text-cyan-300 bg-cyan-950/40',
    };
  };

  const selectedScenarioMeta =
    AVAILABLE_SCENARIOS.find((s) => s.id === selectedScenarioId) || AVAILABLE_SCENARIOS[0];

  return (
    <div className="min-h-screen bg-[#070d1e] text-slate-100 p-4 sm:p-6 lg:p-8 space-y-6 font-sans">
      {/* 1. TOP HEADER & CONTROLS (Base44 Pattern) */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-2 border-b border-slate-800/80">
        <div className="space-y-1">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-cyan-500 to-teal-600 flex items-center justify-center text-white shadow-lg shadow-cyan-500/20">
              <Activity className="w-5 h-5 text-white animate-pulse" />
            </div>
            <div>
              <div className="flex items-center gap-2.5">
                <h1 className="text-xl font-bold tracking-tight text-white">
                  Honeypot Monitor & Cyber Incident Investigation
                </h1>
                <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wider bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping" /> LIVE
                </span>
              </div>
              <p className="text-xs text-slate-400">
                {selectedScenarioMeta.description}
              </p>
            </div>
          </div>
        </div>

        {/* Action Controls Bar */}
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative">
            <select
              value={selectedScenarioId}
              onChange={(e) => setSelectedScenarioId(e.target.value)}
              disabled={startingDemo}
              aria-label="Select Attack Scenario"
              className="bg-[#0c1427] border border-slate-700/80 text-slate-200 text-xs rounded-xl px-3 py-2 font-medium focus:outline-none focus:border-cyan-500 pr-8 cursor-pointer"
            >
              {AVAILABLE_SCENARIOS.map((sc) => (
                <option key={sc.id} value={sc.id} className="bg-slate-900 text-white">
                  {sc.name}
                </option>
              ))}
            </select>
          </div>

          <button
            onClick={handleLaunchFreshInvestigation}
            disabled={startingDemo}
            className="px-4 py-2 rounded-xl bg-gradient-to-r from-teal-500 to-cyan-600 hover:from-teal-600 hover:to-cyan-700 text-white text-xs font-bold flex items-center gap-2 shadow-lg shadow-teal-500/20 transition cursor-pointer disabled:opacity-50"
          >
            {startingDemo ? (
              <>
                <RefreshCw className="w-3.5 h-3.5 animate-spin" /> Ingesting Trap...
              </>
            ) : (
              <>
                <Play className="w-3.5 h-3.5 fill-white" /> Launch Scenario
              </>
            )}
          </button>

          {onNavigateToWorkspace && incidentDetail?.incident && (
            <button
              onClick={() => onNavigateToWorkspace(incidentDetail.incident.id)}
              className="p-2 rounded-xl bg-[#0c1427] border border-slate-700/80 hover:bg-slate-800 text-slate-300 text-xs font-bold transition cursor-pointer flex items-center gap-1.5"
              title="Open Incident Workspace"
            >
              <ExternalLink className="w-3.5 h-3.5 text-cyan-400" />
              <span className="hidden sm:inline">Workspace</span>
            </button>
          )}

          <button
            onClick={() => activeIncidentId && fetchIncidentDetail(activeIncidentId, true)}
            disabled={loadingIncident || !activeIncidentId}
            className="p-2 rounded-xl bg-[#0c1427] border border-slate-700/80 hover:bg-slate-800 text-slate-300 text-xs font-bold transition cursor-pointer flex items-center gap-1.5"
            title="Refresh Evidence"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loadingIncident ? 'animate-spin text-cyan-400' : ''}`} />
            <span className="hidden sm:inline">Refresh</span>
          </button>
        </div>
      </div>

      {/* Notifications */}
      {demoError && (
        <div className="p-3.5 rounded-xl bg-rose-950/60 border border-rose-800/80 text-rose-200 text-xs flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0" />
            <span>{demoError}</span>
          </div>
          <button onClick={() => setDemoError(null)} className="text-rose-400 hover:text-white cursor-pointer">✕</button>
        </div>
      )}

      {demoSuccessMsg && (
        <div className="p-3.5 rounded-xl bg-teal-950/60 border border-teal-800/80 text-teal-200 text-xs flex items-center justify-between">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-teal-400 shrink-0" />
            <span>{demoSuccessMsg}</span>
          </div>
          <button onClick={() => setDemoSuccessMsg(null)} className="text-teal-400 hover:text-white cursor-pointer">✕</button>
        </div>
      )}

      {/* 2. TOP METRIC CARDS (Exact Base44 Honey Pot Pattern) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Card 1: TOTAL TRAP / EVIDENCE EVENTS */}
        <div className="bg-[#0c1427]/90 rounded-2xl p-5 border border-slate-800/90 shadow-md backdrop-blur-md flex items-center justify-between">
          <div>
            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block mb-1">
              Total Evidence Events
            </span>
            <div className="text-3xl font-extrabold text-white tracking-tight">
              {rawTimeline.length}
            </div>
            <span className="text-[10px] text-cyan-400 font-medium">
              {incidentDetail?.incident?.incident_number || 'Awaiting Incident'}
            </span>
          </div>
          <div className="w-12 h-12 rounded-xl bg-cyan-950/40 border border-cyan-500/30 flex items-center justify-center text-cyan-400 shadow-inner">
            <Crosshair className="w-5 h-5 text-cyan-400" />
          </div>
        </div>

        {/* Card 2: CRITICAL THREATS */}
        <div className="bg-[#0c1427]/90 rounded-2xl p-5 border border-slate-800/90 shadow-md backdrop-blur-md flex items-center justify-between">
          <div>
            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block mb-1">
              Critical Anomalies
            </span>
            <div className="text-3xl font-extrabold text-white tracking-tight">
              {criticalCount}
            </div>
            <span className="text-[10px] text-rose-400 font-medium">
              Severity: {incidentDetail?.incident?.severity || 'HIGH'}
            </span>
          </div>
          <div className="w-12 h-12 rounded-xl bg-rose-950/40 border border-rose-500/30 flex items-center justify-center text-rose-400 shadow-inner">
            <AlertTriangle className="w-5 h-5 text-rose-400" />
          </div>
        </div>

        {/* Card 3: FINANCIAL EXPOSURE */}
        <div className="bg-[#0c1427]/90 rounded-2xl p-5 border border-slate-800/90 shadow-md backdrop-blur-md flex items-center justify-between">
          <div>
            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block mb-1">
              Attempted Exposure
            </span>
            <div className="text-3xl font-extrabold text-white tracking-tight">
              ₹{attemptedExposure.toLocaleString()}
            </div>
            <span className="text-[10px] text-slate-400 font-medium">
              Confirmed: <strong className="text-rose-400">₹{confirmedLoss.toLocaleString()}</strong> &bull; Prevented: <strong className="text-teal-300">₹{preventedLoss.toLocaleString()}</strong>
            </span>
          </div>
          <div className="w-12 h-12 rounded-xl bg-amber-950/40 border border-amber-500/30 flex items-center justify-center text-amber-400 shadow-inner">
            <Eye className="w-5 h-5 text-amber-400" />
          </div>
        </div>

        {/* Card 4: CONTAINMENT & RECOVERY STATUS */}
        <div className="bg-[#0c1427]/90 rounded-2xl p-5 border border-slate-800/90 shadow-md backdrop-blur-md flex items-center justify-between">
          <div>
            <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block mb-1">
              Containment & Recovery
            </span>
            <div className={`text-xl font-black tracking-tight ${
              isRecovered ? 'text-emerald-400' : isExecuted ? 'text-cyan-400' : 'text-amber-400'
            }`}>
              {isRecovered ? 'RECOVERED' : isExecuted ? 'CONTAINED' : (incidentDetail?.incident?.lifecycle_state || 'ACTIVE')}
            </div>
            <span className="text-[10px] text-emerald-400 font-medium">
              Prevented: ₹{preventedLoss.toLocaleString()}
            </span>
          </div>
          <div className={`w-12 h-12 rounded-xl border flex items-center justify-center shadow-inner ${
            isRecovered
              ? 'bg-emerald-950/40 border-emerald-500/30 text-emerald-400'
              : 'bg-teal-950/40 border-teal-500/30 text-teal-400'
          }`}>
            <ShieldCheck className="w-5 h-5" />
          </div>
        </div>
      </div>

      {/* 3. CORE TWO-COLUMN INVESTIGATION WORKSPACE (Base44 Pattern) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* LEFT COLUMN: LIVE ACTIVITY STREAM (CHRONOLOGICAL EVIDENCE TIMELINE) */}
        <div className="lg:col-span-7 space-y-4">
          <div className="bg-[#0c1427]/90 rounded-2xl border border-slate-800/90 p-5 shadow-xl backdrop-blur-md">
            {/* Activity Stream Header & Toolbar */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-800/80">
              <div className="flex items-center gap-2.5">
                <Zap className="w-4 h-4 text-amber-400" />
                <h2 className="text-base font-bold text-white tracking-tight">
                  Live Activity Stream
                </h2>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-800 text-slate-300 border border-slate-700">
                  {filteredEvidence.length} events
                </span>
              </div>

              {/* Filters */}
              <div className="flex items-center gap-2">
                <div className="relative">
                  <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search evidence..."
                    className="pl-8 pr-3 py-1.5 bg-[#070e1e] border border-slate-700/80 rounded-xl text-xs text-white placeholder-slate-500 focus:outline-none focus:border-cyan-500 w-36 sm:w-44"
                  />
                </div>

                <div className="flex items-center bg-[#070e1e] border border-slate-700/80 rounded-xl p-0.5 text-[10px]">
                  {(['ALL', 'CRITICAL', 'HIGH'] as const).map((sev) => (
                    <button
                      key={sev}
                      onClick={() => setSelectedSeverityFilter(sev)}
                      className={`px-2 py-1 rounded-lg font-bold transition cursor-pointer ${
                        selectedSeverityFilter === sev
                          ? 'bg-slate-800 text-white'
                          : 'text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      {sev}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            {/* Reference Feedback Banner (Requirement F) */}
            {referenceFeedback && (
              <div className="mt-3 p-3 rounded-xl bg-amber-950/60 border border-amber-500/40 text-amber-300 text-xs flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
                  <span>{referenceFeedback}</span>
                </div>
                <button
                  onClick={() => setReferenceFeedback(null)}
                  className="text-amber-400 hover:text-white font-bold px-1.5 py-0.5 rounded cursor-pointer"
                >
                  ✕
                </button>
              </div>
            )}

            {/* Evidence Cards List */}
            <div className="pt-4 space-y-3">
              {filteredEvidence.length === 0 ? (
                <div className="p-8 text-center text-slate-400 text-xs rounded-xl border border-dashed border-slate-800">
                  <Activity className="w-8 h-8 text-slate-600 mx-auto mb-2 animate-pulse" />
                  <p className="font-semibold text-slate-300">No evidence events match active filters.</p>
                  <p className="text-[11px] text-slate-500 mt-1">Click "Launch Scenario" to trigger a fresh cyber incident stream.</p>
                </div>
              ) : (
                filteredEvidence.map((ev, idx) => {
                  const vis = getEventVisuals(ev);
                  const Icon = vis.icon;
                  const isExpanded = expandedEventId === ev.id;
                  const eventTime = ev.created_at ? new Date(ev.created_at).toLocaleTimeString() : '00:00:00';

                  return (
                    <div
                      key={ev.id || idx}
                      id={`evidence-card-${ev.id}`}
                      className={`bg-[#070e1e]/90 hover:bg-[#070e1e] border ${
                        highlightedReferenceId === ev.id
                          ? 'border-cyan-400 bg-cyan-950/40 ring-2 ring-cyan-500/50 shadow-lg shadow-cyan-500/20'
                          : 'border-slate-800/80 hover:border-slate-700'
                      } rounded-xl p-4 transition shadow-xs group`}
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex items-start gap-3">
                          <div className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 border ${vis.color}`}>
                            <Icon className="w-4 h-4" />
                          </div>
                          <div className="space-y-1">
                            <div className="flex items-center gap-2">
                              <span className="font-bold text-xs text-white">
                                {vis.title}
                              </span>
                              <span className={`px-2 py-0.5 rounded-full text-[9px] font-black border uppercase ${vis.badgeColor}`}>
                                {vis.severity}
                              </span>
                            </div>
                            <p className="text-xs text-slate-300 leading-relaxed font-normal">
                              {ev.notes || ev.audit_payload_json?.event || 'Telemetry observation recorded on service gateway.'}
                            </p>
                            <div className="flex flex-wrap items-center gap-3 text-[10px] text-slate-500 pt-1">
                              <span>captured-on-gateway: <strong className="text-slate-400">{eventTime}</strong></span>
                              <span>&bull;</span>
                              <span>source: <strong className="text-slate-400">{ev.target_gateway_id || 'BANKING_GATEWAY'}</strong></span>
                              {ev.step !== undefined && (
                                <>
                                  <span>&bull;</span>
                                  <span>step: <strong className="text-slate-400">{ev.step}</strong></span>
                                </>
                              )}
                            </div>
                          </div>
                        </div>

                        <button
                          onClick={() => setExpandedEventId(isExpanded ? null : ev.id)}
                          className="p-1 rounded-lg hover:bg-slate-800 text-slate-400 hover:text-white transition cursor-pointer shrink-0"
                          title="Inspect Payload"
                        >
                          {isExpanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                        </button>
                      </div>

                      {/* Expandable Payload & Raw Parameters */}
                      {isExpanded && (
                        <div className="mt-3 pt-3 border-t border-slate-800 text-xs space-y-2">
                          <span className="text-[10px] uppercase font-bold text-slate-400 block tracking-wider">
                            Raw Evidence Payload (Observation {ev.id.slice(0, 8)}...)
                          </span>
                          <div className="bg-[#050811] p-3 rounded-lg border border-slate-900 font-mono text-[11px] text-cyan-300 overflow-x-auto max-h-48">
                            <pre>
                              {JSON.stringify(ev.audit_payload_json || ev.metrics_json || {}, null, 2)}
                            </pre>
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })
              )}
            </div>
          </div>
        </div>

        {/* RIGHT COLUMN: INVESTIGATION RADAR & DECISION CENTER */}
        <div className="lg:col-span-5 space-y-4">
          <div className="bg-[#0c1427]/90 rounded-2xl border border-slate-800/90 p-5 shadow-xl backdrop-blur-md space-y-4">
            {/* Top Navigation Tabs for Right Panel */}
            <div className="flex items-center justify-between pb-3 border-b border-slate-800/80">
              <span className="text-xs font-bold text-white uppercase tracking-wider">
                Investigation Deck
              </span>

              {/* Tab Selector */}
              <div className="flex items-center gap-1 bg-[#070e1e] p-1 rounded-xl border border-slate-700/80 text-[11px]">
                <button
                  onClick={() => setActiveRightTab('governance')}
                  className={`px-2.5 py-1 rounded-lg font-bold transition cursor-pointer flex items-center gap-1 ${
                    activeRightTab === 'governance'
                      ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <Lock className="w-3 h-3" /> Decision
                </button>
                <button
                  onClick={() => setActiveRightTab('agents')}
                  className={`px-2.5 py-1 rounded-lg font-bold transition cursor-pointer flex items-center gap-1 ${
                    activeRightTab === 'agents'
                      ? 'bg-purple-500/20 text-purple-300 border border-purple-500/40'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <Eye className="w-3 h-3" /> Agents
                </button>
                <button
                  onClick={() => setActiveRightTab('relationships')}
                  className={`px-2.5 py-1 rounded-lg font-bold transition cursor-pointer flex items-center gap-1 ${
                    activeRightTab === 'relationships'
                      ? 'bg-amber-500/20 text-amber-300 border border-amber-500/40'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <GitBranch className="w-3 h-3" /> Causal
                </button>
                <button
                  onClick={() => setActiveRightTab('ledger')}
                  className={`px-2.5 py-1 rounded-lg font-bold transition cursor-pointer flex items-center gap-1 ${
                    activeRightTab === 'ledger'
                      ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <Database className="w-3 h-3" /> Ledger
                </button>
              </div>
            </div>

            {/* TAB 1: GOVERNANCE DECISION & HUMAN APPROVAL */}
            {activeRightTab === 'governance' && (
              <div className="space-y-4">
                <div className="p-4 rounded-xl bg-[#070e1e] border border-slate-800 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-extrabold uppercase tracking-wider text-rose-400 flex items-center gap-1.5">
                      <Lock className="w-3.5 h-3.5 text-rose-400" /> GovernanceGate Policy
                    </span>
                    <span className={`px-2 py-0.5 rounded text-[9px] font-black uppercase border ${
                      isExecuted
                        ? 'border-emerald-500/40 text-emerald-300 bg-emerald-950/40'
                        : isApproved
                        ? 'border-cyan-500/40 text-cyan-300 bg-cyan-950/40'
                        : latestExecution
                        ? 'border-amber-500/40 text-amber-300 bg-amber-950/40'
                        : 'border-slate-700 text-slate-400 bg-slate-900'
                    }`}>
                      {latestExecution?.status || (primaryOption ? 'PROPOSAL PENDING' : 'NO REMEDIATION REQ.')}
                    </span>
                  </div>

                  <div>
                    <h3 className="text-sm font-bold text-white">
                      {primaryOption ? primaryOption.title : 'Baseline Clean — Zero Remediation Options Required'}
                    </h3>
                    <p className="text-xs text-slate-400 mt-1 leading-relaxed">
                      {primaryOption
                        ? primaryOption.rationale
                        : (incidentDetail?.planner_result?.summary || 'System telemetry indicates benign baseline or insufficient malicious evidence to authorize remediation actions.')}
                    </p>
                  </div>

                  {primaryOption && primaryOption.evidence_references && primaryOption.evidence_references.length > 0 && (
                    <div className="flex items-center gap-1.5 flex-wrap pt-1">
                      <span className="text-[10px] text-slate-400 font-semibold">Supporting Evidence:</span>
                      {primaryOption.evidence_references.map((ref) => (
                        <button
                          key={ref}
                          onClick={() => handleReferenceClick(ref)}
                          className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-cyan-950/60 border border-cyan-500/40 text-cyan-300 hover:bg-cyan-900/60 transition cursor-pointer"
                        >
                          🔍 {ref}
                        </button>
                      ))}
                    </div>
                  )}

                  <div className="grid grid-cols-2 gap-2 text-[11px] pt-1">
                    <div className="p-2.5 rounded-lg bg-[#0c1427] border border-slate-800">
                      <span className="text-slate-500 block text-[9px] uppercase font-bold">Policy Rule</span>
                      <span className="font-bold text-slate-200">
                        {primaryOption?.governance_reason_code || (primaryOption ? 'POL-DEFAULT' : 'NO_ANOMALY')}
                      </span>
                    </div>
                    <div className="p-2.5 rounded-lg bg-[#0c1427] border border-slate-800">
                      <span className="text-slate-500 block text-[9px] uppercase font-bold">Risk Assessment</span>
                      <span className={`font-bold ${primaryOption?.risk_assessment?.risk_level === 'HIGH' ? 'text-rose-400' : 'text-amber-400'}`}>
                        {primaryOption?.risk_assessment?.risk_level || 'LOW'} &bull; {primaryOption?.risk_assessment?.reversibility !== false ? 'Reversible' : 'Irreversible'}
                      </span>
                    </div>
                  </div>

                  <div className="p-2.5 rounded-lg bg-[#0c1427] border border-slate-800 text-[11px]">
                    <span className="text-slate-500 block text-[9px] uppercase font-bold">Single-Use Token</span>
                    <span className="font-mono text-cyan-300 font-bold break-all">
                      {latestExecution?.single_use_token || 'Awaiting Proposal Submission'}
                    </span>
                  </div>

                  {/* Operator Decisions & Buttons */}
                  <div className="pt-2 border-t border-slate-800 flex flex-col gap-2">
                    {!latestExecution && (
                      <button
                        onClick={handleProposeRemediation}
                        disabled={proposingAction || !primaryOption}
                        className="w-full py-2.5 rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-700 hover:to-indigo-700 text-white font-bold text-xs flex items-center justify-center gap-2 shadow-md transition cursor-pointer disabled:opacity-50"
                      >
                        {proposingAction ? (
                          <>
                            <RefreshCw className="w-3.5 h-3.5 animate-spin" /> Submitting Proposal...
                          </>
                        ) : !primaryOption ? (
                          <>
                            <Lock className="w-3.5 h-3.5" /> No Proposal Required
                          </>
                        ) : (
                          <>
                            <Lock className="w-3.5 h-3.5" /> Submit Response Proposal
                          </>
                        )}
                      </button>
                    )}

                    {latestExecution && !isApproved && !isExecuted && (
                      <button
                        onClick={() => handleApproveProposal(latestExecution.id)}
                        disabled={approvingExecutionId !== null}
                        className="w-full py-2.5 rounded-xl bg-gradient-to-r from-amber-500 to-orange-600 hover:from-amber-600 hover:to-orange-700 text-white font-bold text-xs flex items-center justify-center gap-2 shadow-md transition cursor-pointer disabled:opacity-50"
                      >
                        {approvingExecutionId ? (
                          <>
                            <RefreshCw className="w-3.5 h-3.5 animate-spin" /> Authorizing...
                          </>
                        ) : (
                          <>
                            <Check className="w-3.5 h-3.5" /> Authorize Containment (Operator Sign-off)
                          </>
                        )}
                      </button>
                    )}

                    {latestExecution && isApproved && !isExecuted && (
                      <button
                        onClick={() => handleExecuteAction(latestExecution.id, latestExecution.single_use_token)}
                        disabled={executingActionId !== null}
                        className="w-full py-2.5 rounded-xl bg-gradient-to-r from-teal-500 to-cyan-600 hover:from-teal-600 hover:to-cyan-700 text-white font-bold text-xs flex items-center justify-center gap-2 shadow-md transition cursor-pointer disabled:opacity-50 animate-pulse"
                      >
                        {executingActionId ? (
                          <>
                            <RefreshCw className="w-3.5 h-3.5 animate-spin" /> Enforcing Containment...
                          </>
                        ) : (
                          <>
                            <ShieldAlert className="w-3.5 h-3.5" /> Execute Containment on Gateway
                          </>
                        )}
                      </button>
                    )}

                    {isExecuted && (
                      <div className="p-3 rounded-lg bg-teal-950/40 border border-teal-500/30 text-teal-300 text-xs flex items-center gap-2">
                        <CheckCircle2 className="w-4 h-4 text-teal-400 shrink-0" />
                        <span>Containment is active. Gateway successfully rejected attacker retry.</span>
                      </div>
                    )}
                  </div>
                </div>

                {/* Operator Identity Card */}
                <div className="p-3 rounded-xl bg-[#070e1e] border border-slate-800 text-[11px] flex items-center justify-between text-slate-400">
                  <span>Authorized Operator:</span>
                  <span className="font-bold text-slate-200">
                    {currentUser?.full_name || currentUser?.email || 'SecOps Admin (AURA)'}
                  </span>
                </div>
              </div>
            )}

            {/* TAB 2: AGENT REASONING RADAR */}
            {activeRightTab === 'agents' && (
              <div className="space-y-3">
                {/* Specialist sub-tabs */}
                <div className="grid grid-cols-4 gap-1 p-1 bg-[#070e1e] rounded-xl border border-slate-800 text-[10px]">
                  {(['bea', 'cpa', 'mrc', 'planner'] as const).map((spec) => (
                    <button
                      key={spec}
                      onClick={() => setAgentSpecialistTab(spec)}
                      className={`py-1.5 rounded-lg font-bold uppercase transition cursor-pointer text-center ${
                        agentSpecialistTab === spec
                          ? 'bg-slate-800 text-cyan-300 shadow-xs'
                          : 'text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      {spec}
                    </button>
                  ))}
                </div>

                {agentSpecialistTab === 'bea' && (
                  <div className="p-4 rounded-xl bg-[#070e1e] border border-slate-800 space-y-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-white flex items-center gap-1.5">
                        <Activity className="w-3.5 h-3.5 text-cyan-400" /> Behavioral Evidence Agent (BEA)
                      </span>
                      <span className={`text-[10px] font-bold px-2 py-0.5 rounded border ${
                        incidentDetail?.agent_statuses?.bea_status === 'FAILED'
                          ? 'bg-rose-950/40 border-rose-500/30 text-rose-300'
                          : 'bg-cyan-950/40 border-cyan-500/30 text-cyan-300'
                      }`}>
                        {incidentDetail?.agent_statuses?.bea_status || incidentDetail?.bea_package?.status || 'IDLE'}
                      </span>
                    </div>

                    <p className="text-slate-300 leading-relaxed">
                      {incidentDetail?.bea_package?.fact_summary || 'Evaluates telemetry observations against benign banking baselines.'}
                    </p>

                    {/* Measured Findings List */}
                    <div className="space-y-2">
                      <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block">
                        Measured Findings ({incidentDetail?.bea_package?.measured_findings?.length || 0})
                      </span>
                      {(!incidentDetail?.bea_package?.measured_findings || incidentDetail.bea_package.measured_findings.length === 0) ? (
                        <div className="p-3 rounded-lg bg-[#0c1427] border border-slate-800 text-slate-400 text-[11px] italic">
                          No behavioral metric deviations detected against baseline.
                        </div>
                      ) : (
                        incidentDetail.bea_package.measured_findings.map((f, idx) => (
                          <div key={idx} className="p-3 rounded-lg bg-[#0c1427] border border-slate-800 space-y-1.5">
                            <div className="flex items-center justify-between">
                              <span className="font-bold text-slate-200">{f.anomaly_type}</span>
                              <span className="text-[10px] px-1.5 py-0.5 rounded bg-rose-950/40 text-rose-300 border border-rose-500/30 font-mono">
                                +{f.absolute_deviation.toLocaleString()} ({f.metric_name})
                              </span>
                            </div>
                            <div className="text-[11px] text-slate-400 flex items-center justify-between">
                              <span>Observed: <strong className="text-white">{f.observed_value}</strong></span>
                              <span>Baseline: <strong className="text-slate-300">{f.baseline_value}</strong></span>
                            </div>
                            {f.supporting_evidence_references && f.supporting_evidence_references.length > 0 && (
                              <div className="pt-1 flex items-center gap-1 flex-wrap">
                                <span className="text-[10px] text-slate-500">Refs:</span>
                                {f.supporting_evidence_references.map((ref) => (
                                  <button
                                    key={ref}
                                    onClick={() => handleReferenceClick(ref)}
                                    className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-cyan-950/60 border border-cyan-500/40 text-cyan-300 hover:bg-cyan-900/60 transition cursor-pointer"
                                  >
                                    🔍 {ref}
                                  </button>
                                ))}
                              </div>
                            )}
                          </div>
                        ))
                      )}
                    </div>

                    {incidentDetail?.bea_package?.hypothesis_disclaimer && (
                      <div className="p-2.5 rounded-lg bg-[#0c1427] border border-slate-800 text-[10px] text-slate-400 italic">
                        {incidentDetail.bea_package.hypothesis_disclaimer}
                      </div>
                    )}
                  </div>
                )}

                {agentSpecialistTab === 'cpa' && (
                  <div className="p-4 rounded-xl bg-[#070e1e] border border-slate-800 space-y-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-white flex items-center gap-1.5">
                        <GitBranch className="w-3.5 h-3.5 text-purple-400" /> Change Provenance Agent (CPA)
                      </span>
                      <span className={`text-[10px] font-bold px-2 py-0.5 rounded border ${
                        incidentDetail?.agent_statuses?.cpa_status === 'FAILED'
                          ? 'bg-rose-950/40 border-rose-500/30 text-rose-300'
                          : 'bg-purple-950/40 border-purple-500/30 text-purple-300'
                      }`}>
                        {incidentDetail?.agent_statuses?.cpa_status || incidentDetail?.cpa_package?.status || 'IDLE'}
                      </span>
                    </div>

                    <p className="text-slate-300 leading-relaxed">
                      {incidentDetail?.cpa_package?.fact_summary || 'Correlates configuration mutations and audit trail provenance.'}
                    </p>

                    {/* Provenance Findings List */}
                    <div className="space-y-2">
                      <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block">
                        Provenance Findings ({incidentDetail?.cpa_package?.findings?.length || 0})
                      </span>
                      {(!incidentDetail?.cpa_package?.findings || incidentDetail.cpa_package.findings.length === 0) ? (
                        <div className="p-3 rounded-lg bg-[#0c1427] border border-slate-800 text-slate-400 text-[11px] italic">
                          No unverified configuration mutations or suspicious audit entries found.
                        </div>
                      ) : (
                        incidentDetail.cpa_package.findings.map((f, idx) => (
                          <div key={idx} className="p-3 rounded-lg bg-[#0c1427] border border-slate-800 space-y-2">
                            <div className="flex items-center justify-between">
                              <span className="font-bold text-slate-200">{f.change.metric_name}</span>
                              <span className={`text-[9px] px-1.5 py-0.5 rounded font-black uppercase border ${
                                f.provenance.classification === 'SUSPICIOUS_UNAUTHORIZED'
                                  ? 'bg-rose-950/40 text-rose-300 border-rose-500/30'
                                  : f.provenance.classification === 'INSUFFICIENT_PROVENANCE_DATA'
                                  ? 'bg-amber-950/40 text-amber-300 border-amber-500/30'
                                  : 'bg-emerald-950/40 text-emerald-300 border-emerald-500/30'
                              }`}>
                                {f.provenance.classification}
                              </span>
                            </div>

                            <div className="text-[11px] text-slate-400">
                              Transition: <span className="text-slate-200 font-mono">{f.change.before_value}</span> &rarr; <span className="text-white font-mono font-bold">{f.change.after_value}</span> (Step {f.change.step})
                            </div>

                            <p className="text-[11px] text-slate-300 leading-relaxed">
                              {f.provenance.explanation}
                            </p>

                            <div className="pt-1 flex items-center gap-1 flex-wrap">
                              {f.provenance.traceable_audit_event_id && (
                                <button
                                  onClick={() => handleReferenceClick(f.provenance.traceable_audit_event_id!)}
                                  className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-purple-950/60 border border-purple-500/40 text-purple-300 hover:bg-purple-900/60 transition cursor-pointer"
                                >
                                  🔍 Audit: {f.provenance.traceable_audit_event_id}
                                </button>
                              )}
                              {f.change.observation_id && (
                                <button
                                  onClick={() => handleReferenceClick(f.change.observation_id)}
                                  className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-slate-800 border border-slate-700 text-slate-300 hover:bg-slate-700 transition cursor-pointer"
                                >
                                  🔍 Obs: {f.change.observation_id}
                                </button>
                              )}
                            </div>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                )}

                {agentSpecialistTab === 'mrc' && (
                  <div className="p-4 rounded-xl bg-[#070e1e] border border-slate-800 space-y-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-white flex items-center gap-1.5">
                        <Eye className="w-3.5 h-3.5 text-amber-400" /> Mission Recovery Coordinator (MRC)
                      </span>
                      <span className={`text-[10px] font-bold px-2 py-0.5 rounded border ${
                        incidentDetail?.agent_statuses?.mrc_status === 'FAILED'
                          ? 'bg-rose-950/40 border-rose-500/30 text-rose-300'
                          : 'bg-amber-950/40 border-amber-500/30 text-amber-300'
                      }`}>
                        {incidentDetail?.agent_statuses?.mrc_status || incidentDetail?.mrc_result?.status || 'IDLE'}
                      </span>
                    </div>

                    <p className="text-slate-300 leading-relaxed">
                      {incidentDetail?.mrc_result?.summary || 'Synthesizes specialized evidence packages into structured threat hypotheses.'}
                    </p>

                    {/* Hypotheses List */}
                    <div className="space-y-2">
                      <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block">
                        Synthesized Hypotheses ({incidentDetail?.mrc_result?.hypotheses?.length || 0})
                      </span>
                      {(!incidentDetail?.mrc_result?.hypotheses || incidentDetail.mrc_result.hypotheses.length === 0) ? (
                        <div className="p-3 rounded-lg bg-[#0c1427] border border-slate-800 text-slate-400 text-[11px] italic">
                          No threat hypotheses formulated for this incident.
                        </div>
                      ) : (
                        incidentDetail.mrc_result.hypotheses.map((h, idx) => (
                          <div key={idx} className="p-3 rounded-lg bg-[#0c1427] border border-slate-800 space-y-2">
                            <div className="font-bold text-white">
                              {h.statement}
                            </div>

                            <p className="text-[11px] text-slate-300 leading-relaxed">
                              {h.interpretation}
                            </p>

                            {h.limitations_and_uncertainties && (
                              <div className="p-2 rounded bg-slate-900/80 border border-slate-800/80 text-[10px] text-amber-300/80">
                                <strong>Caveats:</strong> {h.limitations_and_uncertainties}
                              </div>
                            )}

                            {h.supporting_evidence_references && h.supporting_evidence_references.length > 0 && (
                              <div className="pt-1 flex items-center gap-1 flex-wrap">
                                <span className="text-[10px] text-slate-500">Evidence Refs:</span>
                                {h.supporting_evidence_references.map((ref) => (
                                  <button
                                    key={ref}
                                    onClick={() => handleReferenceClick(ref)}
                                    className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-amber-950/60 border border-amber-500/40 text-amber-300 hover:bg-amber-900/60 transition cursor-pointer"
                                  >
                                    🔍 {ref}
                                  </button>
                                ))}
                              </div>
                            )}
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                )}

                {agentSpecialistTab === 'planner' && (
                  <div className="p-4 rounded-xl bg-[#070e1e] border border-slate-800 space-y-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-white flex items-center gap-1.5">
                        <FileText className="w-3.5 h-3.5 text-teal-400" /> Response Planner
                      </span>
                      <span className={`text-[10px] font-bold px-2 py-0.5 rounded border ${
                        incidentDetail?.agent_statuses?.planner_status === 'FAILED'
                          ? 'bg-rose-950/40 border-rose-500/30 text-rose-300'
                          : 'bg-teal-950/40 border-teal-500/30 text-teal-300'
                      }`}>
                        {incidentDetail?.agent_statuses?.planner_status || incidentDetail?.planner_result?.status || 'IDLE'}
                      </span>
                    </div>

                    <p className="text-slate-300 leading-relaxed">
                      {incidentDetail?.planner_result?.summary || 'Formulates risk-weighted response proposals under GovernanceGate policies.'}
                    </p>

                    {/* Options List */}
                    <div className="space-y-2">
                      <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block">
                        Response Options ({incidentDetail?.planner_result?.options?.length || 0})
                      </span>
                      {(!incidentDetail?.planner_result?.options || incidentDetail.planner_result.options.length === 0) ? (
                        <div className="p-3 rounded-lg bg-[#0c1427] border border-slate-800 text-slate-400 text-[11px] italic">
                          Zero remediation options required (system baseline clean or anomalies suppressed).
                        </div>
                      ) : (
                        incidentDetail.planner_result.options.map((opt, idx) => (
                          <div key={idx} className="p-3 rounded-lg bg-[#0c1427] border border-slate-800 space-y-2">
                            <div className="flex items-center justify-between">
                              <span className="font-bold text-white">{opt.title}</span>
                              <span className="text-[9px] px-1.5 py-0.5 rounded bg-teal-950/40 text-teal-300 border border-teal-500/30 font-black uppercase">
                                {opt.action_type}
                              </span>
                            </div>

                            <p className="text-[11px] text-slate-300 leading-relaxed">
                              {opt.rationale}
                            </p>

                            <div className="grid grid-cols-2 gap-2 text-[10px]">
                              <div className="p-1.5 rounded bg-[#070e1e] border border-slate-800">
                                <span className="text-slate-500 block text-[9px] uppercase">Target</span>
                                <span className="font-mono text-slate-200">{opt.target_resource}</span>
                              </div>
                              <div className="p-1.5 rounded bg-[#070e1e] border border-slate-800">
                                <span className="text-slate-500 block text-[9px] uppercase">Risk & Approval</span>
                                <span className="text-amber-400 font-bold">
                                  {opt.risk_assessment?.risk_level} &bull; {opt.requires_human_approval ? 'Approval Req' : 'Auto'}
                                </span>
                              </div>
                            </div>

                            {opt.evidence_references && opt.evidence_references.length > 0 && (
                              <div className="pt-1 flex items-center gap-1 flex-wrap">
                                <span className="text-[10px] text-slate-500">Refs:</span>
                                {opt.evidence_references.map((ref) => (
                                  <button
                                    key={ref}
                                    onClick={() => handleReferenceClick(ref)}
                                    className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-teal-950/60 border border-teal-500/40 text-teal-300 hover:bg-teal-900/60 transition cursor-pointer"
                                  >
                                    🔍 {ref}
                                  </button>
                                ))}
                              </div>
                            )}
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* TAB 3: CAUSAL INCIDENT RELATIONSHIPS */}
            {activeRightTab === 'relationships' && (
              <div className="p-4 rounded-xl bg-[#070e1e] border border-slate-800 space-y-3 text-xs">
                <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block">
                  Causal Incident Chain
                </span>

                <div className="space-y-2.5">
                  <div className="p-3 rounded-lg bg-[#0c1427] border border-slate-800 flex items-center justify-between">
                    <div>
                      <span className="text-[10px] text-rose-400 font-bold block">1. PHISHING LURE</span>
                      <span className="font-bold text-white">Spoofed Banking Email</span>
                      <span className="text-[10px] text-slate-500 block">IP: 198.51.100.42 &bull; Target: USR-1042</span>
                    </div>
                    <span className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">FACT</span>
                  </div>

                  <div className="text-center text-slate-600">↓</div>

                  <div className="p-3 rounded-lg bg-[#0c1427] border border-slate-800 flex items-center justify-between">
                    <div>
                      <span className="text-[10px] text-amber-400 font-bold block">2. ROGUE SESSION</span>
                      <span className="font-bold text-white">Attacker Bot Login</span>
                      <span className="text-[10px] text-slate-500 block">Risk Score: 0.95 &bull; sess_rogue_...</span>
                    </div>
                    <span className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">CORRELATED</span>
                  </div>

                  <div className="text-center text-slate-600">↓</div>

                  <div className="p-3 rounded-lg bg-[#0c1427] border border-slate-800 flex items-center justify-between">
                    <div>
                      <span className="text-[10px] text-rose-400 font-bold block">3. UNAUTHORIZED TRANSFER</span>
                      <span className="font-bold text-white">Debit ₹50,000 (TXN-92881)</span>
                      <span className="text-[10px] text-slate-500 block">To Mule BEN-9921 from ACC-10428</span>
                    </div>
                    <span className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">CONFIRMED</span>
                  </div>
                </div>
              </div>
            )}

            {/* TAB 4: SANDBOX LEDGER & VERIFICATION */}
            {activeRightTab === 'ledger' && (
              <div className="space-y-4 text-xs">
                {/* Controlled Demonstration Sandbox Ledger */}
                <div className="p-4 rounded-xl bg-[#070e1e] border border-slate-800 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                      Sandbox Ledger (ACC-10428)
                    </span>
                    <span className={`px-2 py-0.5 rounded text-[9px] font-black uppercase border ${
                      isRecovered
                        ? 'border-emerald-500/40 text-emerald-300 bg-emerald-950/40'
                        : isExecuted
                        ? 'border-cyan-500/40 text-cyan-300 bg-cyan-950/40'
                        : 'border-rose-500/40 text-rose-300 bg-rose-950/40'
                    }`}>
                      {isRecovered ? 'RECONCILED' : isExecuted ? 'CONTAINED' : 'COMPROMISED'}
                    </span>
                  </div>

                  <div className="grid grid-cols-3 gap-2 text-[11px]">
                    <div className="p-2.5 rounded-lg bg-[#0c1427] border border-slate-800">
                      <span className="text-slate-500 block text-[9px] uppercase font-bold">Current Balance</span>
                      <span className={`font-extrabold text-base ${isRecovered ? 'text-emerald-400' : 'text-rose-400'}`}>
                        ₹{currentBal.toLocaleString()}
                      </span>
                    </div>
                    <div className="p-2.5 rounded-lg bg-[#0c1427] border border-slate-800">
                      <span className="text-slate-500 block text-[9px] uppercase font-bold">Initial Balance</span>
                      <span className="font-extrabold text-base text-slate-300">
                        ₹{initialBal.toLocaleString()}
                      </span>
                    </div>
                    <div className="p-2.5 rounded-lg bg-[#0c1427] border border-slate-800">
                      <span className="text-slate-500 block text-[9px] uppercase font-bold">Outstanding Loss</span>
                      <span className={`font-extrabold text-base ${outstandingLoss === 0 ? 'text-emerald-400' : 'text-amber-400'}`}>
                        ₹{outstandingLoss.toLocaleString()}
                      </span>
                    </div>
                  </div>

                  {/* Transaction Sequence in Isolated Ledger */}
                  <div className="space-y-1.5 pt-1">
                    <span className="text-[9px] uppercase font-bold text-slate-500 block">Transaction Stream</span>
                    <div className="space-y-1 font-mono text-[10px]">
                      <div className="p-2 rounded bg-[#0c1427] border border-slate-800/80 flex items-center justify-between text-rose-300">
                        <span>TXN-92881: Debit ₹50,000</span>
                        <span className="text-rose-400 font-bold">EXECUTED</span>
                      </div>
                      {isExecuted && (
                        <div className="p-2 rounded bg-teal-950/30 border border-teal-500/30 flex items-center justify-between text-teal-300">
                          <span>TXN-92882: Attacker Retry ₹25,000</span>
                          <span className="text-teal-400 font-bold">BLOCKED</span>
                        </div>
                      )}
                      {isRecovered && (
                        <div className="p-2 rounded bg-emerald-950/30 border border-emerald-500/30 flex items-center justify-between text-emerald-300">
                          <span>REC-92881: Restorative Credit ₹50,000</span>
                          <span className="text-emerald-400 font-bold">RESTORED</span>
                        </div>
                      )}
                    </div>
                  </div>
                </div>

                {/* Independent Recovery Verification Trigger */}
                <div className="p-4 rounded-xl bg-[#070e1e] border border-slate-800 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                      Independent Verifier
                    </span>
                    <span className={`px-2 py-0.5 rounded text-[9px] font-black uppercase border ${
                      isRecovered
                        ? 'border-emerald-500/40 text-emerald-300 bg-emerald-950/40'
                        : 'border-slate-700 text-slate-400 bg-slate-900'
                    }`}>
                      {verificationResult?.verification_outcome || (isRecovered ? 'RECOVERED' : 'PENDING CHECK')}
                    </span>
                  </div>

                  <p className="text-slate-400 text-xs leading-relaxed">
                    Evaluates post-action telemetry against baseline criteria: ledger balance restoration, threat neutralization, and SLA boundaries.
                  </p>

                  <button
                    onClick={handleVerifyRecovery}
                    disabled={verifyingRecovery || !isExecuted}
                    className="w-full py-2.5 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-600 hover:from-emerald-600 hover:to-teal-700 text-white font-bold text-xs flex items-center justify-center gap-2 shadow-md transition cursor-pointer disabled:opacity-50"
                  >
                    {verifyingRecovery ? (
                      <>
                        <RefreshCw className="w-3.5 h-3.5 animate-spin" /> Verifying Criteria...
                      </>
                    ) : (
                      <>
                        <ShieldCheck className="w-3.5 h-3.5" /> Run Independent Verification
                      </>
                    )}
                  </button>

                  {isRecovered && onNavigateToReports && (
                    <button
                      onClick={() => onNavigateToReports(incidentDetail?.incident?.id)}
                      className="w-full py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 font-bold text-xs flex items-center justify-center gap-1.5 transition cursor-pointer"
                    >
                      <FileText className="w-3.5 h-3.5 text-cyan-400" /> Open Incident Post-Mortem Report
                    </button>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
