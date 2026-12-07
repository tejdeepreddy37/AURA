import React, { useState, useEffect } from 'react';
import {
  Play,
  RefreshCw,
  AlertTriangle,
  CheckCircle2,
  ShieldCheck,
  Search,
  Eye,
  GitBranch,
  Target,
  ListChecks,
  Lock,
  Zap,
  ShieldAlert,
  Activity,
  ChevronRight,
} from 'lucide-react';
import { AuraApi } from '../services/api';
import type {
  UserProfile,
  EvidencePackage,
  ProvenancePackage,
  MissionResult,
  PlannerResult,
  ActionExecutionSchema,
  RecoveryVerificationSchema,
  ResponseOption,
  Hypothesis,
} from '../types';

interface ScenarioWorkflowViewProps {
  currentUser: UserProfile | null;
  onNavigateView?: (view: string, incidentId?: string) => void;
}

interface ScenarioMeta {
  id: string;
  name: string;
  targetGateway: string;
  badge: string;
  description: string;
  behavior: string;
  steps: number;
  category: 'FINANCIAL' | 'TECHNICAL';
  isFlagship?: boolean;
}

const PREDEFINED_SCENARIOS: ScenarioMeta[] = [
  {
    id: 'PHISHING_UNAUTHORIZED_TRANSFER',
    name: 'Phishing Unauthorized Transfer',
    targetGateway: 'ACC-10428',
    badge: 'Flagship Cyber Incident',
    description: 'Simulates a phishing account compromise resulting in an unauthorized ₹50,000 transaction, followed by a ₹25,000 blocked attacker retry.',
    behavior: 'Initial ₹50k debit, post-containment ₹25k blocked retry, and controlled ₹50k reconciliation.',
    steps: 10,
    category: 'FINANCIAL',
    isFlagship: true,
  },
  {
    id: 'FAKE_OTP_ACCOUNT_COMPROMISE',
    name: 'Fake OTP Account Compromise',
    targetGateway: 'ACC-10428',
    badge: 'OTP Interception',
    description: 'Simulates intercepted OTP codes leading to unauthorized account access and synthetic transfers.',
    behavior: 'Simulates OTP theft, unauthorized login, and suspect transaction initiation.',
    steps: 8,
    category: 'FINANCIAL',
  },
  {
    id: 'ACCOUNT_TAKEOVER_RAPID_TRANSFERS',
    name: 'Account Takeover Rapid Transfers',
    targetGateway: 'ACC-10428',
    badge: 'Rapid ATO',
    description: 'Simulates high-velocity credential stuffing and rapid outbound transfer attempts.',
    behavior: 'Multiple high-speed transfer attempts triggering rate anomalies.',
    steps: 12,
    category: 'FINANCIAL',
  },
  {
    id: 'LATENCY_SPIKE_ALPHA',
    name: 'Latency Spike (Alpha)',
    targetGateway: 'GATEWAY_ALPHA',
    badge: 'Latency Elevation',
    description: 'Simulates severe transaction queue processing delays on the primary payment gateway.',
    behavior: 'Elevates average processing latency up to 1500ms over 5 steps.',
    steps: 5,
    category: 'TECHNICAL',
  },
  {
    id: 'ERROR_BURST_BETA',
    name: 'Error Burst (Beta)',
    targetGateway: 'GATEWAY_BETA',
    badge: 'Transaction Errors',
    description: 'Simulates a sudden burst of HTTP 5xx transaction errors on secondary processor gateway.',
    behavior: 'Reduces transaction success rate down to 40%.',
    steps: 5,
    category: 'TECHNICAL',
  },
  {
    id: 'GATEWAY_DEGRADATION_CASCADE',
    name: 'Gateway Cascade',
    targetGateway: 'GATEWAY_ALPHA',
    badge: 'Cluster Cascade',
    description: 'Simulates multi-step cumulative degradation of latency and error rates across gateway cluster.',
    behavior: 'Pushes latency up to 2000ms and drops success rate to 5% over 15 steps.',
    steps: 15,
    category: 'TECHNICAL',
  },
  {
    id: 'TRAFFIC_HIJACK_STALE',
    name: 'Traffic Hijack (Stale Route)',
    targetGateway: 'GATEWAY_ALPHA',
    badge: 'BGP / Route Manipulated',
    description: 'Simulates unauthorized routing manipulation diverting payment traffic to a stale, unmaintained gateway.',
    behavior: 'Diverts 100% of traffic to a stale gateway route (stale_fraction = 1.0).',
    steps: 5,
    category: 'TECHNICAL',
  },
];

export const ScenarioWorkflowView: React.FC<ScenarioWorkflowViewProps> = ({ onNavigateView }) => {
  const [selectedScenarioId, setSelectedScenarioId] = useState<string>('PHISHING_UNAUTHORIZED_TRANSFER');
  const [activeInstanceId, setActiveInstanceId] = useState<string>(() => {
    return sessionStorage.getItem('aura_active_instance_id') || '';
  });
  const [activeScenarioId, setActiveScenarioId] = useState<string>(() => {
    return sessionStorage.getItem('aura_active_scenario_id') || '';
  });
  const [instances, setInstances] = useState<string[]>([]);
  const [loadingInstances, setLoadingInstances] = useState<boolean>(false);

  // Execution States
  const [launching, setLaunching] = useState<boolean>(false);
  const [launchSuccessMsg, setLaunchSuccessMsg] = useState<string | null>(null);
  const [createdIncident, setCreatedIncident] = useState<any | null>(null);
  const [investigating, setInvestigating] = useState<boolean>(false);

  // Agent Findings
  const [beaResult, setBeaResult] = useState<EvidencePackage | null>(null);
  const [cpaResult, setCpaResult] = useState<ProvenancePackage | null>(null);
  const [mrcResult, setMrcResult] = useState<MissionResult | null>(null);
  const [plannerResult, setPlannerResult] = useState<PlannerResult | null>(null);
  const [investigationError, setInvestigationError] = useState<string | null>(null);

  // Action Execution & Verification
  const [executions, setExecutions] = useState<Record<string, ActionExecutionSchema>>({});
  const [verification, setVerification] = useState<RecoveryVerificationSchema | null>(null);
  const [actionLoading, setActionLoading] = useState<boolean>(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const loadInstances = async () => {
    setLoadingInstances(true);
    try {
      const activeList = await AuraApi.listActiveInstances();
      setInstances(activeList);
      const storedInst = sessionStorage.getItem('aura_active_instance_id');
      const storedScen = sessionStorage.getItem('aura_active_scenario_id');
      if (storedInst && activeList.includes(storedInst)) {
        setActiveInstanceId(storedInst);
        if (storedScen) setActiveScenarioId(storedScen);
      }
    } catch (err: any) {
      setInvestigationError(err.message || 'Failed to fetch active simulator instances.');
    } finally {
      setLoadingInstances(false);
    }
  };

  useEffect(() => {
    loadInstances();
  }, []);

  const handleSelectScenario = (scId: string) => {
    setSelectedScenarioId(scId);
    // Phase 1 Isolation: If scenario ID changes, invalidate active instance context and reset investigation findings
    if (scId !== activeScenarioId) {
      setActiveInstanceId('');
      sessionStorage.removeItem('aura_active_instance_id');
      setActiveScenarioId('');
      sessionStorage.removeItem('aura_active_scenario_id');
      setBeaResult(null);
      setCpaResult(null);
      setMrcResult(null);
      setPlannerResult(null);
      setExecutions({});
      setVerification(null);
      setInvestigationError(null);
      setLaunchSuccessMsg(null);
      setActionError(null);
    }
  };

  const updateActiveInstance = (instanceId: string, scenarioId?: string) => {
    setActiveInstanceId(instanceId);
    if (instanceId) {
      sessionStorage.setItem('aura_active_instance_id', instanceId);
    } else {
      sessionStorage.removeItem('aura_active_instance_id');
    }

    const scId = scenarioId || selectedScenarioId;
    setActiveScenarioId(scId);
    if (instanceId && scId) {
      sessionStorage.setItem('aura_active_scenario_id', scId);
    } else {
      sessionStorage.removeItem('aura_active_scenario_id');
    }
  };

  // Launch Controlled Attacker Scenario
  const handleRunScenario = async (scenarioIdToRun?: string) => {
    const scId = scenarioIdToRun || selectedScenarioId;
    setLaunching(true);
    setInvestigationError(null);
    setLaunchSuccessMsg(null);
    setActionError(null);
    setBeaResult(null);
    setCpaResult(null);
    setMrcResult(null);
    setPlannerResult(null);
    setExecutions({});
    setVerification(null);

    const isFinancial = ['PHISHING_UNAUTHORIZED_TRANSFER', 'FAKE_OTP_ACCOUNT_COMPROMISE', 'ACCOUNT_TAKEOVER_RAPID_TRANSFERS'].includes(scId);

    try {
      let instanceId = '';
      let obsCount = 5;
      let incObj: any = null;

      if (isFinancial) {
        // Phase 2 Routing: Financial scenarios launch via /api/v1/incident/launch
        const res = await AuraApi.launchIncident({
          scenario_id: scId,
          total_steps: 5,
        });
        incObj = res.incident;
        instanceId = res.incident.simulator_instance_id || res.incident.instance_id || '';
        obsCount = res.incident.total_steps || 5;
        if (res.incident.id) {
          sessionStorage.setItem('aura_active_incident_id', res.incident.id);
        }
      } else {
        // Technical scenarios launch via /api/v1/agents/simulator/run
        const res = await AuraApi.runSimulatorScenario({
          scenario_id: scId,
          total_steps: 5,
          max_latency_spike_ms: 1500.0,
        });
        instanceId = res.instance_id;
        obsCount = res.evaluated_observation_count;
      }

      setCreatedIncident(incObj);
      updateActiveInstance(instanceId, scId);
      setInstances(prev => [instanceId, ...prev.filter(id => id !== instanceId)]);
      setLaunchSuccessMsg(
        `Simulator scenario '${scId}' executed successfully. Created active instance '${instanceId}' with ${obsCount} telemetry observations.`
      );
      await loadInstances();
    } catch (err: any) {
      setInvestigationError(err.message || 'Failed to launch simulator scenario.');
    } finally {
      setLaunching(false);
    }
  };

  // Run End-to-End Investigation (BEA -> CPA -> MRC -> Response Planner)
  const handleRunInvestigation = async () => {
    if (!activeInstanceId) {
      setInvestigationError('No active simulator instance for the selected scenario. Please launch the selected scenario first.');
      return;
    }

    if (activeScenarioId && activeScenarioId !== selectedScenarioId) {
      setInvestigationError(
        `Active instance '${activeInstanceId}' belongs to scenario '${activeScenarioId}', but '${selectedScenarioId}' is currently selected. Please launch '${selectedScenarioId}' first to create a fresh instance.`
      );
      return;
    }

    setInvestigating(true);
    setInvestigationError(null);

    try {
      // 1. BEA Analysis
      try {
        const bea = await AuraApi.analyzeEvidence({ instance_id: activeInstanceId });
        setBeaResult(bea);
      } catch (err: any) {
        setInvestigationError(`Behavioral Evidence Agent (BEA) stage failed: ${err.message || 'Error evaluating telemetry'}`);
        return;
      }

      // 2. CPA Analysis
      try {
        const cpa = await AuraApi.analyzeProvenance({ instance_id: activeInstanceId });
        setCpaResult(cpa);
      } catch (err: any) {
        setInvestigationError(`Change & Provenance Agent (CPA) stage failed: ${err.message || 'Error evaluating audit logs'}`);
        return;
      }

      // 3. MRC Mission Coordination
      try {
        const mrc = await AuraApi.coordinateMission({
          mission_id: `mission_${activeInstanceId}`,
          instance_id: activeInstanceId,
        });
        setMrcResult(mrc);
      } catch (err: any) {
        setInvestigationError(`Mission & Recovery Coordinator (MRC) stage failed: ${err.message || 'Error formulating hypothesis'}`);
        return;
      }

      // 4. Response Planner
      try {
        const plan = await AuraApi.generateResponsePlan({
          plan_id: `plan_${activeInstanceId}`,
          instance_id: activeInstanceId,
        });
        setPlannerResult(plan);
      } catch (err: any) {
        setInvestigationError(`Response Planner stage failed: ${err.message || 'Error synthesizing response options'}`);
        return;
      }

      // Fetch active lifecycle state
      try {
        const lc = await AuraApi.getIncidentLifecycle(activeInstanceId);
        const execMap: Record<string, ActionExecutionSchema> = {};
        lc.executions.forEach(e => { execMap[e.action_type] = e; });
        setExecutions(execMap);
        if (lc.verifications.length > 0) {
          setVerification(lc.verifications[lc.verifications.length - 1]);
        }
      } catch {
        // Lifecycle details optional
      }
    } finally {
      setInvestigating(false);
    }
  };

  // Action Execution Workflow
  const handleProposeAndExecuteCanary = async (option: ResponseOption) => {
    if (!activeInstanceId) return;

    setActionLoading(true);
    setActionError(null);

    try {
      const prop = await AuraApi.proposeAction({
        instance_id: activeInstanceId,
        proposal_id: `prop_${option.option_id}`,
        proposing_agent: 'RESPONSE_PLANNER',
        proposed_action: option.action_type,
        target_resource: option.target_resource,
        evidence_references: option.evidence_references,
        risk_level: option.risk_assessment.risk_level,
        reversibility: option.risk_assessment.reversibility,
      });

      const exec = await AuraApi.executeAction({
        execution_id: prop.id,
        single_use_token: prop.single_use_token,
      });

      setExecutions(prev => ({ ...prev, [option.action_type]: exec }));
    } catch (err: any) {
      setActionError(err.message || 'Canary probe execution failed.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleProposeFullRemediation = async (option: ResponseOption) => {
    if (!activeInstanceId) return;

    setActionLoading(true);
    setActionError(null);

    try {
      const prop = await AuraApi.proposeAction({
        instance_id: activeInstanceId,
        proposal_id: `prop_${option.option_id}`,
        proposing_agent: 'RESPONSE_PLANNER',
        proposed_action: option.action_type,
        target_resource: option.target_resource,
        evidence_references: option.evidence_references,
        risk_level: option.risk_assessment.risk_level,
        reversibility: option.risk_assessment.reversibility,
      });
      setExecutions(prev => ({ ...prev, [option.action_type]: prop }));
    } catch (err: any) {
      setActionError(err.message || 'Remediation proposal failed.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleApproveRemediation = async (option: ResponseOption) => {
    const existing = executions[option.action_type];
    if (!existing) return;

    setActionLoading(true);
    setActionError(null);

    try {
      const approved = await AuraApi.approveAction({ execution_id: existing.id });
      setExecutions(prev => ({ ...prev, [option.action_type]: approved }));
    } catch (err: any) {
      setActionError(err.message || 'Operator approval failed.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleExecuteRemediation = async (option: ResponseOption) => {
    const existing = executions[option.action_type];
    if (!existing) return;

    setActionLoading(true);
    setActionError(null);

    try {
      const exec = await AuraApi.executeAction({
        execution_id: existing.id,
        single_use_token: existing.single_use_token,
      });
      setExecutions(prev => ({ ...prev, [option.action_type]: exec }));
    } catch (err: any) {
      setActionError(err.message || 'Remediation execution failed.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleVerifyResult = async (option: ResponseOption) => {
    if (!activeInstanceId) return;
    const exec = executions[option.action_type];

    setActionLoading(true);
    setActionError(null);

    try {
      const ver = await AuraApi.verifyRecovery({
        instance_id: activeInstanceId,
        execution_id: exec?.id,
      });
      setVerification(ver);
    } catch (err: any) {
      setActionError(err.message || 'Independent recovery verification failed.');
    } finally {
      setActionLoading(false);
    }
  };

  const activeMeta = PREDEFINED_SCENARIOS.find(s => s.id === selectedScenarioId) || PREDEFINED_SCENARIOS[0];

  return (
    <div className="space-y-6 max-w-7xl mx-auto font-sans">
      {/* Page Header */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <div className="w-10 h-10 rounded-xl bg-purple-50 border border-purple-100 flex items-center justify-center text-purple-600">
              <Activity className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900 tracking-tight">Scenario-Driven Incident Demonstration</h1>
              <p className="text-xs text-slate-500">Controlled attacker simulation, multi-agent reasoning, governed response authorization, and independent recovery verification.</p>
            </div>
          </div>
        </div>

        {/* Instance Selector / Indicator */}
        <div className="flex items-center gap-3 bg-slate-50 p-2 rounded-xl border border-slate-200">
          <div className="text-[11px] font-semibold text-slate-500 pl-2">Active Instance:</div>
          {instances.length > 0 ? (
            <select
              value={activeInstanceId}
              onChange={(e) => updateActiveInstance(e.target.value)}
              className="px-3 py-1.5 bg-white border border-slate-200 text-slate-800 text-xs font-mono rounded-lg focus:outline-none focus:ring-2 focus:ring-purple-500/20"
            >
              {instances.map(id => (
                <option key={id} value={id}>{id}</option>
              ))}
            </select>
          ) : (
            <span className="text-xs font-mono text-amber-700 font-semibold px-2 py-1 bg-amber-50 rounded border border-amber-200">
              No Instance Active
            </span>
          )}
          <button
            onClick={loadInstances}
            disabled={loadingInstances}
            className="p-1.5 text-slate-500 hover:text-slate-900 rounded-lg hover:bg-slate-200/50 transition cursor-pointer"
            title="Refresh instances"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loadingInstances ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Attacker Demonstration Banner */}
      <div className="bg-gradient-to-r from-purple-900 via-indigo-900 to-slate-900 p-6 rounded-2xl text-white shadow-md space-y-4">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-purple-500/20 border border-purple-400/30 flex items-center justify-center text-purple-300">
              <Zap className="w-5 h-5 text-purple-400" />
            </div>
            <div>
              <span className="text-[10px] font-bold uppercase tracking-widest text-purple-300 px-2 py-0.5 rounded bg-purple-500/20 border border-purple-400/30">
                Attacker Simulator Sandbox
              </span>
              <h2 className="text-base font-bold tracking-tight text-white mt-1">Controlled Cyber Incident Demonstration Engine</h2>
            </div>
          </div>
          <button
            onClick={() => handleRunScenario()}
            disabled={launching}
            className="px-5 py-2.5 bg-purple-500 hover:bg-purple-600 text-white font-bold text-xs rounded-xl shadow-lg shadow-purple-500/30 flex items-center gap-2 transition cursor-pointer disabled:opacity-50"
          >
            {launching ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
            <span>{launching ? 'Launching Scenario...' : `Execute ${activeMeta.name}`}</span>
          </button>
        </div>

        <p className="text-xs text-purple-200/80 leading-relaxed max-w-3xl">
          Select a pre-existing banking simulation scenario below. Launches a controlled synthetic cyber incident and generates persisted evidence for investigation, response and recovery validation.
        </p>
      </div>

      {/* STAGE 1: Scenario Selection Cards */}
      <div className="space-y-4">
        <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
          <Target className="w-4 h-4 text-purple-600" />
          <span>Stage 1: Select Simulation Scenario</span>
        </h3>

        {/* Financial Cyber Incident Scenarios */}
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <span className="text-xs font-bold text-slate-700">Financial Cyber Incident Scenarios</span>
            <span className="text-[10px] font-extrabold px-2 py-0.5 rounded bg-purple-100 text-purple-800 border border-purple-200">
              PRIMARY DEMO WORKFLOW
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {PREDEFINED_SCENARIOS.filter(s => s.category === 'FINANCIAL').map(sc => {
              const isSelected = selectedScenarioId === sc.id;
              return (
                <div
                  key={sc.id}
                  onClick={() => handleSelectScenario(sc.id)}
                  className={`p-4 rounded-2xl border transition-all cursor-pointer flex flex-col justify-between space-y-3 ${
                    isSelected
                      ? 'bg-purple-50/70 border-purple-300 ring-2 ring-purple-500/20 shadow-sm'
                      : 'bg-white border-slate-200 hover:border-slate-300 hover:bg-slate-50/50'
                  }`}
                >
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <span className={`text-[10px] font-bold px-2 py-0.5 rounded border font-mono ${
                        sc.isFlagship ? 'bg-amber-100 text-amber-900 border-amber-300 font-extrabold' : 'bg-purple-100 text-purple-800 border-purple-200'
                      }`}>
                        {sc.badge}
                      </span>
                      <span className="text-[10px] font-bold text-slate-400">{sc.steps} Steps</span>
                    </div>

                    <h4 className="text-xs font-bold text-slate-900">{sc.name}</h4>
                    <p className="text-[11px] text-slate-600 leading-relaxed">{sc.description}</p>
                  </div>

                  <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-[11px]">
                    <span className="text-slate-500 font-mono">Account: {sc.targetGateway}</span>
                    <span className={`font-bold ${isSelected ? 'text-purple-700' : 'text-slate-400'}`}>
                      {isSelected ? 'Selected ✓' : 'Select'}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Technical / Infrastructure Scenarios */}
        <div className="space-y-2 pt-2">
          <span className="text-xs font-bold text-slate-500">Technical / Infrastructure Validation Scenarios</span>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            {PREDEFINED_SCENARIOS.filter(s => s.category === 'TECHNICAL').map(sc => {
              const isSelected = selectedScenarioId === sc.id;
              return (
                <div
                  key={sc.id}
                  onClick={() => handleSelectScenario(sc.id)}
                  className={`p-4 rounded-2xl border transition-all cursor-pointer flex flex-col justify-between space-y-3 ${
                    isSelected
                      ? 'bg-purple-50/70 border-purple-300 ring-2 ring-purple-500/20 shadow-sm'
                      : 'bg-white border-slate-200 hover:border-slate-300 hover:bg-slate-50/50'
                  }`}
                >
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200 font-mono">
                        {sc.badge}
                      </span>
                      <span className="text-[10px] font-bold text-slate-400">{sc.steps} Steps</span>
                    </div>

                    <h4 className="text-xs font-bold text-slate-900">{sc.name}</h4>
                    <p className="text-[11px] text-slate-600 leading-relaxed">{sc.description}</p>
                  </div>

                  <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-[11px]">
                    <span className="text-slate-500 font-mono">Gateway: {sc.targetGateway}</span>
                    <span className={`font-bold ${isSelected ? 'text-purple-700' : 'text-slate-400'}`}>
                      {isSelected ? 'Selected ✓' : 'Select'}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Prominent Investigation Handoff Banner */}
      {createdIncident && onNavigateView && (
        <div className="p-5 bg-gradient-to-r from-indigo-900 via-purple-900 to-slate-900 border border-indigo-400/40 text-white rounded-2xl shadow-lg flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <span className="font-mono text-xs font-bold px-2.5 py-0.5 rounded bg-indigo-500/30 text-indigo-200 border border-indigo-400/30">
                {createdIncident.incident_number || 'INC-2026-ACTIVE'}
              </span>
              <span className="text-[10px] font-extrabold px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-400/30">
                {createdIncident.severity || 'CRITICAL'}
              </span>
              <span className="text-xs font-bold text-indigo-200">Incident Created & Ready for Investigation</span>
            </div>
            <h4 className="text-sm font-bold text-white">{createdIncident.title}</h4>
            <p className="text-xs text-purple-200/80">
              The attacker scenario has materialized into an active incident record. Switch to the unified Investigation Workspace to examine the attack reconstruction timeline, correlate evidence, and initiate governed containment.
            </p>
          </div>
          <div className="shrink-0 flex items-center gap-3">
            <button
              onClick={() => onNavigateView('incident_detail', createdIncident.id)}
              className="px-5 py-2.5 bg-indigo-500 hover:bg-indigo-600 text-white text-xs font-bold rounded-xl shadow-md transition flex items-center gap-2 cursor-pointer"
            >
              <span>Open Investigation Workspace</span>
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}

      {/* Launch Success Alert */}
      {launchSuccessMsg && !createdIncident && (
        <div className="p-4 bg-emerald-50 border border-emerald-200 text-emerald-900 rounded-xl text-xs flex items-center justify-between">
          <div className="flex items-center gap-2 font-medium">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>{launchSuccessMsg}</span>
          </div>
          <button onClick={() => setLaunchSuccessMsg(null)} className="text-emerald-700 font-bold cursor-pointer">✕</button>
        </div>
      )}

      {/* Error Alert */}
      {investigationError && (
        <div className="p-4 bg-rose-50 border border-rose-200 text-rose-800 rounded-xl text-xs flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0" />
            <span>{investigationError}</span>
          </div>
          <button onClick={() => setInvestigationError(null)} className="text-rose-700 font-bold cursor-pointer">✕</button>
        </div>
      )}

      {/* STAGE 2: Execute Scenario & Run Multi-Agent Investigation */}
      {activeInstanceId && (
        <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-100">
            <div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">Active Instance Lifecycle</span>
                <span className="text-xs font-mono font-bold px-2 py-0.5 bg-slate-100 text-purple-700 rounded border border-slate-200">
                  {activeInstanceId}
                </span>
              </div>
              <p className="text-xs text-slate-500 mt-0.5">Instance canonical telemetry recorded in-memory & SQLite DB ledger.</p>
            </div>

            <div className="flex items-center gap-3">
              <button
                onClick={() => handleRunInvestigation()}
                disabled={investigating}
                className="px-5 py-2 bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-xs rounded-xl shadow-sm flex items-center gap-2 transition cursor-pointer disabled:opacity-50"
              >
                {investigating ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Search className="w-3.5 h-3.5" />}
                <span>{investigating ? 'Running Multi-Agent Pipeline...' : 'Run Full Multi-Agent Investigation'}</span>
              </button>
            </div>
          </div>

          {/* STAGE 3: Multi-Agent Findings Summary */}
          {investigating && (
            <div className="py-12 text-center text-slate-500 text-xs space-y-3">
              <RefreshCw className="w-8 h-8 animate-spin mx-auto text-purple-600" />
              <p className="font-semibold text-slate-800">Executing Multi-Agent Reasoning Pipeline...</p>
              <p className="text-[11px] text-slate-400 max-w-sm mx-auto">
                Executing Behavioral Evidence Agent, Change Provenance Agent, Mission Coordinator, and Response Planner against instance <code className="font-mono text-purple-600">{activeInstanceId}</code>.
              </p>
            </div>
          )}

          {/* Results Grid */}
          {!investigating && (beaResult || cpaResult || mrcResult || plannerResult) && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                {/* BEA Findings Card */}
                {beaResult && (
                  <div className="bg-slate-50 p-5 rounded-xl border border-slate-200 space-y-3 text-xs">
                    <div className="flex items-center justify-between pb-2 border-b border-slate-200">
                      <div className="flex items-center gap-2 font-bold text-slate-900">
                        <Eye className="w-4 h-4 text-purple-600" />
                        <span>Behavioral Evidence Agent (BEA)</span>
                      </div>
                      <span className="text-[10px] font-bold px-2 py-0.5 bg-purple-100 text-purple-800 rounded">
                        {beaResult.measured_findings.length} Metric Findings
                      </span>
                    </div>

                    <p className="text-slate-600 leading-relaxed">{beaResult.fact_summary}</p>

                    {beaResult.measured_findings.length > 0 && (
                      <div className="space-y-1.5 pt-1">
                        <span className="font-semibold text-slate-800 text-[11px] block">Measured Metric Findings:</span>
                        {beaResult.measured_findings.map((finding, idx) => (
                          <div key={idx} className="p-2 bg-white rounded-lg border border-slate-200 text-[11px] space-y-0.5 font-mono">
                            <div className="font-bold text-slate-900">{finding.metric_name} ({finding.anomaly_type})</div>
                            <div className="text-slate-500">Observed: {finding.observed_value} | Baseline: {finding.baseline_value} (Dev: {finding.absolute_deviation})</div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {/* CPA Findings Card */}
                {cpaResult && (
                  <div className="bg-slate-50 p-5 rounded-xl border border-slate-200 space-y-3 text-xs">
                    <div className="flex items-center justify-between pb-2 border-b border-slate-200">
                      <div className="flex items-center gap-2 font-bold text-slate-900">
                        <GitBranch className="w-4 h-4 text-indigo-600" />
                        <span>Change & Provenance Agent (CPA)</span>
                      </div>
                      <span className="text-[10px] font-bold px-2 py-0.5 bg-indigo-100 text-indigo-800 rounded">
                        {cpaResult.findings.length} Audit Traces
                      </span>
                    </div>

                    <p className="text-slate-600 leading-relaxed">{cpaResult.fact_summary}</p>
                    <div className="text-[11px] text-slate-500 font-mono">
                      Correlated Audit Traces: {cpaResult.findings.length}
                    </div>
                  </div>
                )}
              </div>

              {/* MRC Hypotheses & Proposal Card */}
              {mrcResult && (
                <div className="bg-purple-50/40 p-5 rounded-xl border border-purple-100 space-y-3 text-xs">
                  <div className="flex items-center justify-between pb-2 border-b border-purple-200/60">
                    <div className="flex items-center gap-2 font-bold text-purple-950">
                      <Target className="w-4 h-4 text-purple-600" />
                      <span>Mission & Recovery Coordinator (MRC)</span>
                    </div>
                    <span className="text-[10px] font-bold px-2 py-0.5 bg-purple-100 text-purple-800 rounded">
                      Status: {mrcResult.status}
                    </span>
                  </div>

                  <p className="text-purple-900 leading-relaxed">{mrcResult.summary}</p>

                  {mrcResult.hypotheses.map((h: Hypothesis) => (
                    <div key={h.hypothesis_id} className="p-3 bg-white rounded-lg border border-purple-200/80 space-y-1 text-[11px]">
                      <div className="font-bold text-slate-900">{h.statement}</div>
                      <p className="text-slate-600">{h.evidence_summary}</p>
                    </div>
                  ))}
                </div>
              )}

              {/* STAGE 4: Response Planner Options & Governed Recovery Workflow */}
              {plannerResult && (
                <div className="space-y-4 pt-2">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                      <ListChecks className="w-4 h-4 text-purple-600" />
                      <span>Stage 4: Governed Response Plan Options & Recovery Execution</span>
                    </h3>
                  </div>

                  {actionError && (
                    <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 rounded-xl text-xs flex items-center gap-2">
                      <AlertTriangle className="w-4 h-4 shrink-0" />
                      <span>{actionError}</span>
                    </div>
                  )}

                  <div className="grid grid-cols-1 gap-4">
                    {plannerResult.options.map((option: ResponseOption) => {
                      const exec = executions[option.action_type];
                      const isCanary = option.action_type === 'CANARY_PROBE';
                      const isRemediation = option.action_type === 'FULL_REMEDIATION';

                      return (
                        <div key={option.option_id} className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-4 text-xs">
                          {/* Option Title & Governance Badges */}
                          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-slate-100">
                            <div>
                              <div className="flex items-center gap-2">
                                <h4 className="text-sm font-bold text-slate-900">{option.title}</h4>
                                <span className="font-mono text-[10px] px-2 py-0.5 bg-slate-100 text-slate-600 rounded">
                                  {option.action_type}
                                </span>
                              </div>
                              <p className="text-[11px] text-slate-500 font-mono mt-0.5">Target: {option.target_resource}</p>
                            </div>

                            <div className="flex items-center gap-2 shrink-0">
                              {option.executable && (
                                <span className="text-xs font-bold px-3 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 flex items-center gap-1">
                                  <ShieldCheck className="w-3.5 h-3.5" />
                                  Autonomously Executable
                                </span>
                              )}
                              {option.requires_human_approval && (
                                <span className="text-xs font-bold px-3 py-1 rounded-full bg-amber-50 text-amber-700 border border-amber-200 flex items-center gap-1">
                                  <Lock className="w-3.5 h-3.5" />
                                  Requires Human Approval
                                </span>
                              )}
                            </div>
                          </div>

                          <p className="text-slate-600 leading-relaxed">{option.rationale}</p>

                          {/* Action Workflow Control Buttons */}
                          <div className="p-4 rounded-xl bg-purple-50/50 border border-purple-100 space-y-3">
                            <div className="flex items-center justify-between">
                              <span className="font-bold text-purple-950 text-xs">Action Execution Controls</span>
                              {exec && (
                                <span className="text-[10px] font-bold px-2.5 py-0.5 rounded bg-purple-100 text-purple-800 border border-purple-200 font-mono">
                                  Status: {exec.status}
                                </span>
                              )}
                            </div>

                            <div className="flex flex-wrap items-center gap-3">
                              {/* CANARY_PROBE Flow */}
                              {isCanary && (!exec || exec.status !== 'EXECUTED') && (
                                <button
                                  onClick={() => handleProposeAndExecuteCanary(option)}
                                  disabled={actionLoading}
                                  className="px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white font-bold text-xs rounded-xl flex items-center gap-2 transition cursor-pointer disabled:opacity-50"
                                >
                                  {actionLoading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
                                  <span>Execute Canary Probe (Autonomous)</span>
                                </button>
                              )}

                              {/* FULL_REMEDIATION Flow */}
                              {isRemediation && !exec && (
                                <button
                                  onClick={() => handleProposeFullRemediation(option)}
                                  disabled={actionLoading}
                                  className="px-4 py-2 bg-amber-600 hover:bg-amber-700 text-white font-bold text-xs rounded-xl flex items-center gap-2 transition cursor-pointer disabled:opacity-50"
                                >
                                  {actionLoading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Lock className="w-3.5 h-3.5" />}
                                  <span>Submit Full Remediation Proposal</span>
                                </button>
                              )}

                              {isRemediation && exec && exec.status === 'AWAITING_APPROVAL' && (
                                <button
                                  onClick={() => handleApproveRemediation(option)}
                                  disabled={actionLoading}
                                  className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs rounded-xl flex items-center gap-2 transition cursor-pointer disabled:opacity-50"
                                >
                                  {actionLoading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <CheckCircle2 className="w-3.5 h-3.5" />}
                                  <span>Approve as Human Operator</span>
                                </button>
                              )}

                              {isRemediation && exec && exec.status === 'APPROVED' && (
                                <button
                                  onClick={() => handleExecuteRemediation(option)}
                                  disabled={actionLoading}
                                  className="px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white font-bold text-xs rounded-xl flex items-center gap-2 transition cursor-pointer disabled:opacity-50"
                                >
                                  {actionLoading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Zap className="w-3.5 h-3.5" />}
                                  <span>Execute Full Remediation (With Token)</span>
                                </button>
                              )}

                              {/* Executed Badge */}
                              {exec && exec.status === 'EXECUTED' && (
                                <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-900 rounded-xl text-xs space-y-1 w-full">
                                  <div className="font-bold flex items-center gap-1.5">
                                    <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                                    <span>Action Execution Completed</span>
                                  </div>
                                  <p className="text-[11px] text-emerald-700 font-mono">
                                    Single-use Token <code className="font-bold">{exec.single_use_token}</code> consumed. Simulator state mutated.
                                  </p>
                                </div>
                              )}

                              {/* Verification Trigger */}
                              {exec && exec.status === 'EXECUTED' && !verification && (
                                <button
                                  onClick={() => handleVerifyResult(option)}
                                  disabled={actionLoading}
                                  className="px-4 py-2 bg-slate-900 hover:bg-slate-800 text-white font-bold text-xs rounded-xl flex items-center gap-2 transition cursor-pointer disabled:opacity-50"
                                >
                                  {actionLoading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <ShieldAlert className="w-3.5 h-3.5 text-emerald-400" />}
                                  <span>Run Independent Recovery Verification</span>
                                </button>
                              )}
                            </div>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* STAGE 5: Independent Verification Outcome */}
              {verification && (
                <div className="p-6 bg-white rounded-2xl border border-emerald-200 shadow-sm space-y-4">
                  <div className="flex items-center justify-between pb-3 border-b border-emerald-100">
                    <div className="flex items-center gap-3">
                      <div className="w-10 h-10 rounded-xl bg-emerald-50 border border-emerald-200 flex items-center justify-center text-emerald-600">
                        <CheckCircle2 className="w-6 h-6" />
                      </div>
                      <div>
                        <span className="text-[10px] font-bold uppercase tracking-wider text-emerald-700">Independent Verification Complete</span>
                        <h3 className="text-sm font-bold text-slate-900">Recovery Criteria Assessment Result</h3>
                      </div>
                    </div>
                    <span className="px-3.5 py-1.5 bg-emerald-100 text-emerald-900 font-extrabold rounded-full text-xs border border-emerald-300">
                      Outcome: {verification.verification_outcome}
                    </span>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                    <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 font-mono">
                      <span className="text-slate-500 block text-[10px]">Processing Latency</span>
                      <strong className="text-slate-900 text-sm">{verification.evaluated_criteria.measured_latency_ms} ms</strong>
                      <span className="text-emerald-600 block text-[10px]">Pass: {verification.evaluated_criteria.latency_pass ? 'Yes' : 'No'}</span>
                    </div>
                    <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 font-mono">
                      <span className="text-slate-500 block text-[10px]">Transaction Success Rate</span>
                      <strong className="text-slate-900 text-sm">{((verification.evaluated_criteria.measured_success_rate || 0) * 100).toFixed(1)}%</strong>
                      <span className="text-emerald-600 block text-[10px]">Pass: {verification.evaluated_criteria.success_rate_pass ? 'Yes' : 'No'}</span>
                    </div>
                    <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 font-mono">
                      <span className="text-slate-500 block text-[10px]">Stale Traffic Fraction</span>
                      <strong className="text-slate-900 text-sm">{verification.evaluated_criteria.measured_stale_fraction}</strong>
                      <span className="text-emerald-600 block text-[10px]">Pass: {verification.evaluated_criteria.stale_fraction_pass ? 'Yes' : 'No'}</span>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
