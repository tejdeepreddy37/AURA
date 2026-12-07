import React, { useState, useEffect } from 'react';
import {
  ListChecks,
  ShieldCheck,
  Lock,
  FileCode,
  Info,
  RefreshCw,
  AlertTriangle,
  CheckCircle2,
  Zap,
  Play,
  Send,
  UserCheck,
  ShieldAlert,
} from 'lucide-react';
import type { UserProfile, PlannerResult, ResponseOption, ActionExecutionSchema, RecoveryVerificationSchema } from '../types';
import { AuraApi, AuraApiError } from '../services/api';

interface ResponsePlannerViewProps {
  currentUser: UserProfile | null;
}

export const ResponsePlannerView: React.FC<ResponsePlannerViewProps> = () => {
  const [instances, setInstances] = useState<string[]>([]);
  const [selectedInstanceId, setSelectedInstanceId] = useState<string>('');
  const [customInstanceId, setCustomInstanceId] = useState<string>('');
  const [windowSize, setWindowSize] = useState<number>(5);
  const [minRequiredObservations, setMinRequiredObservations] = useState<number>(2);

  const [loadingInstances, setLoadingInstances] = useState<boolean>(true);
  const [instanceError, setInstanceError] = useState<{ message: string; isAuthError: boolean } | null>(null);

  const [launchingScenario, setLaunchingScenario] = useState<boolean>(false);
  const [launchSuccessMsg, setLaunchSuccessMsg] = useState<string | null>(null);

  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [plannerResult, setPlannerResult] = useState<PlannerResult | null>(null);

  // Action Execution & Verification State
  const [executions, setExecutions] = useState<Record<string, ActionExecutionSchema>>({});
  const [verifications, setVerifications] = useState<Record<string, RecoveryVerificationSchema>>({});
  const [actionLoading, setActionLoading] = useState<Record<string, boolean>>({});
  const [actionError, setActionError] = useState<Record<string, string>>({});

  const loadInstances = async () => {
    setLoadingInstances(true);
    setInstanceError(null);
    try {
      const activeList = await AuraApi.listActiveInstances();
      setInstances(activeList);
      const stored = sessionStorage.getItem('aura_active_instance_id');
      if (stored && activeList.includes(stored)) {
        setSelectedInstanceId(stored);
      } else if (activeList.length > 0 && !selectedInstanceId) {
        setSelectedInstanceId(activeList[0]);
        sessionStorage.setItem('aura_active_instance_id', activeList[0]);
      }
    } catch (err: any) {
      const isAuth = err.statusCode === 401 || err.statusCode === 403;
      setInstanceError({
        message: err.message || 'Failed to fetch active simulator instances.',
        isAuthError: isAuth,
      });
      setInstances([]);
    } finally {
      setLoadingInstances(false);
    }
  };

  useEffect(() => {
    loadInstances();
  }, []);

  const handleLaunchSimulator = async (scenarioId: string = 'LATENCY_SPIKE_ALPHA') => {
    setLaunchingScenario(true);
    setError(null);
    setLaunchSuccessMsg(null);
    try {
      const res = await AuraApi.runSimulatorScenario({
        scenario_id: scenarioId,
        total_steps: 5,
        max_latency_spike_ms: 1500.0,
      });
      await loadInstances();
      setSelectedInstanceId(res.instance_id);
      setCustomInstanceId('');
      setLaunchSuccessMsg(
        `Simulator scenario '${res.scenario_id}' executed successfully. Active instance '${res.instance_id}' created with ${res.evaluated_observation_count} telemetry observations.`
      );
    } catch (err: any) {
      setError(
        err instanceof AuraApiError ? err.message : (err.message || 'Failed to launch simulator scenario.')
      );
    } finally {
      setLaunchingScenario(false);
    }
  };

  const handleGeneratePlan = async (instanceIdToRun?: string) => {
    const targetId = instanceIdToRun || selectedInstanceId || customInstanceId.trim();
    if (!targetId) {
      setError('Please select or specify a simulator instance ID.');
      return;
    }

    if (!selectedInstanceId && customInstanceId.trim()) {
      if (instances.length > 0 && !instances.includes(customInstanceId.trim())) {
        setError(
          `Instance ID '${customInstanceId.trim()}' is unrecorded in active telemetry history. Please select or launch a valid simulator instance.`
        );
        return;
      }
    }

    setLoading(true);
    setError(null);
    setPlannerResult(null);

    try {
      const res = await AuraApi.generateResponsePlan({
        plan_id: `plan_${Date.now()}`,
        instance_id: targetId,
        window_size: windowSize,
        min_required_observations: minRequiredObservations,
      });
      setPlannerResult(res);

      // Load lifecycle history if exists
      try {
        const lc = await AuraApi.getIncidentLifecycle(targetId);
        const execMap: Record<string, ActionExecutionSchema> = {};
        lc.executions.forEach(e => { execMap[e.action_type] = e; });
        setExecutions(execMap);

        const verMap: Record<string, RecoveryVerificationSchema> = {};
        lc.verifications.forEach(v => {
          const key = v.instance_id || v.id;
          if (key) verMap[key] = v;
        });
        setVerifications(verMap);
      } catch {
        // Lifecycle details optional
      }
    } catch (err: any) {
      setError(
        err instanceof AuraApiError ? err.message : (err.message || 'Failed to generate response plan.')
      );
    } finally {
      setLoading(false);
    }
  };

  // Execution Handlers
  const handleProposeAndExecuteCanary = async (option: ResponseOption) => {
    const instanceId = plannerResult?.instance_id || selectedInstanceId;
    if (!instanceId) return;

    setActionLoading(prev => ({ ...prev, [option.option_id]: true }));
    setActionError(prev => ({ ...prev, [option.option_id]: '' }));

    try {
      // Step 1: Propose
      const prop = await AuraApi.proposeAction({
        instance_id: instanceId,
        proposal_id: `prop_${option.option_id}`,
        proposing_agent: 'RESPONSE_PLANNER',
        proposed_action: option.action_type,
        target_resource: option.target_resource,
        evidence_references: option.evidence_references,
        risk_level: option.risk_assessment.risk_level,
        reversibility: option.risk_assessment.reversibility,
      });

      // Step 2: Execute
      const exec = await AuraApi.executeAction({
        execution_id: prop.id,
        single_use_token: prop.single_use_token,
      });

      setExecutions(prev => ({ ...prev, [option.action_type]: exec }));
    } catch (err: any) {
      setActionError(prev => ({ ...prev, [option.option_id]: err.message || 'Execution failed.' }));
    } finally {
      setActionLoading(prev => ({ ...prev, [option.option_id]: false }));
    }
  };

  const handleProposeFullRemediation = async (option: ResponseOption) => {
    const instanceId = plannerResult?.instance_id || selectedInstanceId;
    if (!instanceId) return;

    setActionLoading(prev => ({ ...prev, [option.option_id]: true }));
    setActionError(prev => ({ ...prev, [option.option_id]: '' }));

    try {
      const prop = await AuraApi.proposeAction({
        instance_id: instanceId,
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
      setActionError(prev => ({ ...prev, [option.option_id]: err.message || 'Proposal failed.' }));
    } finally {
      setActionLoading(prev => ({ ...prev, [option.option_id]: false }));
    }
  };

  const handleApproveFullRemediation = async (option: ResponseOption) => {
    const existing = executions[option.action_type];
    if (!existing) return;

    setActionLoading(prev => ({ ...prev, [option.option_id]: true }));
    setActionError(prev => ({ ...prev, [option.option_id]: '' }));

    try {
      const approved = await AuraApi.approveAction({ execution_id: existing.id });
      setExecutions(prev => ({ ...prev, [option.action_type]: approved }));
    } catch (err: any) {
      setActionError(prev => ({ ...prev, [option.option_id]: err.message || 'Approval failed.' }));
    } finally {
      setActionLoading(prev => ({ ...prev, [option.option_id]: false }));
    }
  };

  const handleExecuteFullRemediation = async (option: ResponseOption) => {
    const existing = executions[option.action_type];
    if (!existing) return;

    setActionLoading(prev => ({ ...prev, [option.option_id]: true }));
    setActionError(prev => ({ ...prev, [option.option_id]: '' }));

    try {
      const exec = await AuraApi.executeAction({
        execution_id: existing.id,
        single_use_token: existing.single_use_token,
      });
      setExecutions(prev => ({ ...prev, [option.action_type]: exec }));
    } catch (err: any) {
      setActionError(prev => ({ ...prev, [option.option_id]: err.message || 'Execution failed.' }));
    } finally {
      setActionLoading(prev => ({ ...prev, [option.option_id]: false }));
    }
  };

  const handleVerifyRecovery = async (option: ResponseOption) => {
    const instanceId = plannerResult?.instance_id || selectedInstanceId;
    if (!instanceId) return;

    const exec = executions[option.action_type];

    setActionLoading(prev => ({ ...prev, [option.option_id]: true }));
    setActionError(prev => ({ ...prev, [option.option_id]: '' }));

    try {
      const ver = await AuraApi.verifyRecovery({
        instance_id: instanceId,
        execution_id: exec?.id,
      });
      setVerifications(prev => ({ ...prev, [instanceId]: ver }));
    } catch (err: any) {
      setActionError(prev => ({ ...prev, [option.option_id]: err.message || 'Verification failed.' }));
    } finally {
      setActionLoading(prev => ({ ...prev, [option.option_id]: false }));
    }
  };

  const getRiskBadge = (level: string) => {
    switch (level.toUpperCase()) {
      case 'LOW':
        return <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">LOW RISK</span>;
      case 'MEDIUM':
        return <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-amber-50 text-amber-700 border border-amber-200">MEDIUM RISK</span>;
      case 'HIGH':
        return <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-orange-50 text-orange-700 border border-orange-200">HIGH RISK</span>;
      case 'CRITICAL':
        return <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-rose-50 text-rose-700 border border-rose-200">CRITICAL RISK</span>;
      default:
        return <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-slate-100 text-slate-700">{level}</span>;
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <div className="w-10 h-10 rounded-xl bg-purple-50 border border-purple-100 flex items-center justify-center text-purple-600">
              <ListChecks className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900 tracking-tight">Response Planner</h1>
              <p className="text-xs text-slate-500">Deterministic response option synthesis, human operator approval, controlled token execution, and verification.</p>
            </div>
          </div>
        </div>
      </div>

      {/* Simulator Instance Controls Card */}
      <div className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
        <div className="flex items-center justify-between pb-3 border-b border-slate-100">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-purple-600" />
            <h3 className="text-xs font-bold text-slate-900 uppercase tracking-wider">Active Simulator Telemetry Target</h3>
          </div>
          <span className="text-xs text-slate-500">Available Instances: {instances.length}</span>
        </div>

        {/* Loading State */}
        {loadingInstances && (
          <div className="py-4 text-center text-xs text-slate-500 flex items-center justify-center gap-2">
            <RefreshCw className="w-4 h-4 animate-spin text-purple-600" />
            Loading active simulator instances...
          </div>
        )}

        {/* Error State */}
        {instanceError && (
          <div className="p-4 bg-rose-50 border border-rose-200 text-rose-800 rounded-xl text-xs space-y-2">
            <div className="flex items-center gap-2 font-bold">
              <AlertTriangle className="w-4 h-4 text-rose-600" />
              <span>Instance Loading Error</span>
            </div>
            <p>{instanceError.message}</p>
            <button
              onClick={loadInstances}
              className="px-3 py-1.5 bg-rose-100 hover:bg-rose-200 text-rose-900 rounded-lg font-semibold text-[11px] transition-colors"
            >
              Retry Loading Instances
            </button>
          </div>
        )}

        {/* Empty Instances State */}
        {!loadingInstances && !instanceError && instances.length === 0 && (
          <div className="p-6 bg-amber-50/70 border border-amber-200 rounded-xl space-y-3 text-xs text-amber-900">
            <div className="flex items-start gap-3">
              <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
              <div className="space-y-1">
                <span className="font-bold text-slate-900 block text-sm">No Recorded Simulator Instances Found</span>
                <p className="text-slate-700 leading-relaxed">
                  No active simulator instances exist in memory. Click below to execute a controlled attacker simulation scenario, generate telemetry steps, and create an active instance.
                </p>
              </div>
            </div>

            <div className="flex items-center gap-3 pt-2">
              <button
                onClick={() => handleLaunchSimulator('LATENCY_SPIKE_ALPHA')}
                disabled={launchingScenario}
                className="px-4 py-2 text-xs font-bold text-white bg-purple-600 hover:bg-purple-700 disabled:opacity-50 rounded-xl flex items-center gap-2 shadow-sm transition-colors"
              >
                {launchingScenario ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
                {launchingScenario ? 'Launching Scenario...' : 'Launch Latency Spike Scenario (Alpha)'}
              </button>

              <button
                onClick={() => handleLaunchSimulator('TRAFFIC_HIJACK_STALE')}
                disabled={launchingScenario}
                className="px-4 py-2 text-xs font-bold text-slate-700 bg-white hover:bg-slate-50 border border-slate-300 disabled:opacity-50 rounded-xl flex items-center gap-2 transition-colors"
              >
                {launchingScenario ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5 text-slate-600" />}
                {launchingScenario ? 'Launching Scenario...' : 'Launch Traffic Hijack Scenario (Stale)'}
              </button>
            </div>
          </div>
        )}

        {/* Populated Instances Form */}
        {!loadingInstances && !instanceError && instances.length > 0 && (
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="md:col-span-2 space-y-2">
              <label className="block text-xs font-semibold text-slate-700">
                Active Simulator Instance
              </label>
              <select
                value={selectedInstanceId}
                onChange={(e) => {
                  setSelectedInstanceId(e.target.value);
                  setCustomInstanceId('');
                }}
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 text-slate-800 focus:outline-none focus:ring-2 focus:ring-purple-500/20 focus:border-purple-500 font-mono"
              >
                <option value="">-- Select Active Instance --</option>
                {instances.map((id) => (
                  <option key={id} value={id}>
                    {id}
                  </option>
                ))}
              </select>

              <div className="pt-1">
                <input
                  type="text"
                  placeholder="Or specify custom instance ID..."
                  value={customInstanceId}
                  onChange={(e) => {
                    setCustomInstanceId(e.target.value);
                    if (e.target.value) setSelectedInstanceId('');
                  }}
                  className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 bg-slate-50 text-slate-800 focus:outline-none focus:ring-2 focus:ring-purple-500/20 focus:border-purple-500 font-mono"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Window Size (Observations)
              </label>
              <input
                type="number"
                min={1}
                max={100}
                value={windowSize}
                onChange={(e) => setWindowSize(parseInt(e.target.value) || 5)}
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 text-slate-800 focus:outline-none focus:ring-2 focus:ring-purple-500/20 focus:border-purple-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Min Observations
              </label>
              <input
                type="number"
                min={1}
                max={10}
                value={minRequiredObservations}
                onChange={(e) => setMinRequiredObservations(parseInt(e.target.value) || 2)}
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 text-slate-800 focus:outline-none focus:ring-2 focus:ring-purple-500/20 focus:border-purple-500"
              />
            </div>
          </div>
        )}

        {/* Action Controls & Error/Success Alerts */}
        <div className="flex items-center justify-between pt-2">
          <button
            onClick={loadInstances}
            disabled={loadingInstances}
            className="px-3 py-1.5 text-xs text-slate-600 hover:text-slate-900 border border-slate-200 hover:bg-slate-50 rounded-xl flex items-center gap-1.5 transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loadingInstances ? 'animate-spin' : ''}`} />
            Refresh Instances
          </button>

          <button
            onClick={() => handleGeneratePlan()}
            disabled={loading || (!selectedInstanceId && !customInstanceId.trim())}
            className="px-5 py-2 text-xs font-bold text-white bg-purple-600 hover:bg-purple-700 disabled:opacity-50 disabled:cursor-not-allowed rounded-xl flex items-center gap-2 shadow-sm transition-colors"
          >
            {loading && <RefreshCw className="w-3.5 h-3.5 animate-spin" />}
            {loading ? 'Evaluating Response Plan...' : 'Generate Response Plan'}
          </button>
        </div>

        {launchSuccessMsg && (
          <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl text-xs flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>{launchSuccessMsg}</span>
          </div>
        )}

        {error && (
          <div className="p-3 bg-rose-50 border border-rose-200 text-rose-700 rounded-xl text-xs flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
      </div>

      {/* Plan Results Section */}
      {plannerResult && (
        <div className="space-y-6">
          {/* Summary & Governance Boundaries */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="md:col-span-2 bg-white p-5 rounded-2xl border border-slate-200 shadow-sm space-y-2">
              <div className="text-xs font-bold text-slate-400 uppercase tracking-wider">Evaluation Summary</div>
              <p className="text-xs text-slate-800 leading-relaxed">{plannerResult.summary}</p>
              <div className="pt-2 text-[11px] text-slate-500 border-t border-slate-100 flex items-start gap-1.5">
                <Info className="w-3.5 h-3.5 text-slate-400 shrink-0 mt-0.5" />
                <span>{plannerResult.limitations}</span>
              </div>
            </div>

            <div className="bg-gradient-to-br from-purple-50/50 to-slate-50 p-5 rounded-2xl border border-purple-100 shadow-sm space-y-3">
              <div className="text-xs font-bold text-purple-900 flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4 text-purple-600" />
                <span>Governance & Execution Enforcer</span>
              </div>
              <div className="space-y-2 text-[11px] text-slate-600">
                <div className="flex items-center gap-1.5">
                  <FileCode className="w-3.5 h-3.5 text-indigo-600" />
                  <span><strong>CANARY_PROBE:</strong> Autonomously Executable when policy-compliant.</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <Lock className="w-3.5 h-3.5 text-amber-600" />
                  <span><strong>FULL_REMEDIATION:</strong> Requires Human Operator Approval.</span>
                </div>
              </div>
            </div>
          </div>

          {/* Response Options List */}
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <ListChecks className="w-4 h-4 text-purple-600" />
                <span>Structured Response Options ({plannerResult.options.length})</span>
              </h3>
            </div>

            {plannerResult.options.length === 0 ? (
              <div className="bg-white p-8 rounded-2xl border border-slate-200 text-center text-slate-500 space-y-2">
                <ShieldCheck className="w-8 h-8 text-slate-300 mx-auto" />
                <p className="text-xs font-semibold text-slate-700">No Action Options Required or Permitted</p>
                <p className="text-[11px] text-slate-500 max-w-md mx-auto">
                  Either no telemetry anomalies were detected, change provenance remains unresolved, or governance policies restricted option generation.
                </p>
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-6">
                {plannerResult.options.map((option: ResponseOption) => {
                  const exec = executions[option.action_type];
                  const ver = verifications[plannerResult.instance_id];
                  const isLoading = actionLoading[option.option_id];
                  const actionErr = actionError[option.option_id];

                  return (
                    <div key={option.option_id} className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-5">
                      {/* Option Header */}
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-slate-100">
                        <div>
                          <div className="flex items-center gap-2">
                            <h4 className="text-sm font-bold text-slate-900">{option.title}</h4>
                            <span className="text-[10px] font-mono px-2 py-0.5 bg-slate-100 text-slate-600 rounded">
                              {option.action_type}
                            </span>
                          </div>
                          <p className="text-[11px] text-slate-500 font-mono mt-0.5">Target: {option.target_resource} | Option ID: {option.option_id}</p>
                        </div>

                        {/* Governance Boundary Badge */}
                        <div className="flex items-center gap-2 shrink-0">
                          {option.executable && (
                            <span className="text-xs font-bold px-3 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 flex items-center gap-1.5">
                              <ShieldCheck className="w-3.5 h-3.5" />
                              Autonomously Executable
                            </span>
                          )}
                          {option.requires_human_approval && (
                            <span className="text-xs font-bold px-3 py-1 rounded-full bg-amber-50 text-amber-700 border border-amber-200 flex items-center gap-1.5">
                              <Lock className="w-3.5 h-3.5" />
                              Requires Human Approval
                            </span>
                          )}
                        </div>
                      </div>

                      {/* Option Rationale & Risk Assessment */}
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                        <div className="space-y-2">
                          <span className="font-bold text-slate-900 block">Rationale & Policy Assessment</span>
                          <p className="text-slate-600 leading-relaxed">{option.rationale}</p>
                          {option.governance_explanation && (
                            <div className="p-2.5 bg-slate-50 rounded-xl border border-slate-200 text-[11px] text-slate-700 space-y-1">
                              <span className="font-semibold block text-slate-900">Governance Gate Policy Finding:</span>
                              <span>{option.governance_explanation}</span>
                            </div>
                          )}
                        </div>

                        <div className="space-y-2 bg-slate-50/50 p-3.5 rounded-xl border border-slate-200/80">
                          <div className="flex items-center justify-between">
                            <span className="font-bold text-slate-900">Risk Assessment</span>
                            {getRiskBadge(option.risk_assessment.risk_level)}
                          </div>
                          <p className="text-[11px] text-slate-600">{option.risk_assessment.impact_analysis}</p>
                          <div className="text-[11px] text-slate-500">
                            Reversible: <strong className={option.risk_assessment.reversibility ? "text-emerald-700" : "text-rose-700"}>
                              {option.risk_assessment.reversibility ? "Yes" : "No"}
                            </strong>
                          </div>
                        </div>
                      </div>

                      {/* Interactive Execution Controls */}
                      <div className="p-4 rounded-xl bg-purple-50/40 border border-purple-100 space-y-3">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-bold text-purple-900 flex items-center gap-1.5">
                            <Zap className="w-4 h-4 text-purple-600" />
                            <span>Action Execution Workflow</span>
                          </span>

                          {exec && (
                            <span className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full border ${
                              exec.status === 'EXECUTED' ? 'bg-emerald-100 text-emerald-800 border-emerald-300' :
                              exec.status === 'APPROVED' ? 'bg-blue-100 text-blue-800 border-blue-300' :
                              exec.status === 'AWAITING_APPROVAL' ? 'bg-amber-100 text-amber-800 border-amber-300' :
                              'bg-slate-100 text-slate-700 border-slate-300'
                            }`}>
                              Status: {exec.status}
                            </span>
                          )}
                        </div>

                        {actionErr && (
                          <div className="p-2.5 bg-rose-50 border border-rose-200 text-rose-700 rounded-lg text-xs flex items-center gap-2">
                            <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                            <span>{actionErr}</span>
                          </div>
                        )}

                        {/* Buttons & Status Workflows */}
                        <div className="flex flex-wrap items-center gap-3 pt-1">
                          {/* CANARY_PROBE workflow */}
                          {option.action_type === 'CANARY_PROBE' && (
                            <>
                              {(!exec || exec.status !== 'EXECUTED') && (
                                <button
                                  onClick={() => handleProposeAndExecuteCanary(option)}
                                  disabled={isLoading}
                                  className="px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white rounded-xl font-bold text-xs flex items-center gap-2 transition-colors disabled:opacity-50"
                                >
                                  {isLoading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
                                  <span>Execute Canary Probe (Autonomous)</span>
                                </button>
                              )}
                              {exec && exec.status === 'EXECUTED' && (
                                <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-900 rounded-xl text-xs space-y-1 w-full">
                                  <div className="font-bold flex items-center gap-1.5">
                                    <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                                    <span>Canary Probe Successfully Executed</span>
                                  </div>
                                  <p className="text-[11px] text-emerald-700 font-mono">
                                    Token Token: {exec.single_use_token} (Consumed) | Consequence: Probe fraction routed, metric improvement observed.
                                  </p>
                                </div>
                              )}
                            </>
                          )}

                          {/* FULL_REMEDIATION workflow */}
                          {option.action_type === 'FULL_REMEDIATION' && (
                            <>
                              {!exec && (
                                <button
                                  onClick={() => handleProposeFullRemediation(option)}
                                  disabled={isLoading}
                                  className="px-4 py-2 bg-amber-600 hover:bg-amber-700 text-white rounded-xl font-bold text-xs flex items-center gap-2 transition-colors disabled:opacity-50"
                                >
                                  {isLoading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
                                  <span>Submit Remediation Proposal</span>
                                </button>
                              )}

                              {exec && exec.status === 'AWAITING_APPROVAL' && (
                                <div className="flex items-center gap-3 w-full flex-wrap">
                                  <div className="text-xs text-amber-800 bg-amber-50 p-2.5 rounded-xl border border-amber-200 flex-1">
                                    <strong>Governance Boundary Enforced:</strong> Proposal submitted. Human approval required before execution. Token generated: <code className="font-mono font-bold">{exec.single_use_token}</code>
                                  </div>
                                  <button
                                    onClick={() => handleApproveFullRemediation(option)}
                                    disabled={isLoading}
                                    className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl font-bold text-xs flex items-center gap-2 transition-colors disabled:opacity-50"
                                  >
                                    {isLoading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <UserCheck className="w-3.5 h-3.5" />}
                                    <span>Approve as Human Operator</span>
                                  </button>
                                </div>
                              )}

                              {exec && exec.status === 'APPROVED' && (
                                <div className="flex items-center gap-3 w-full flex-wrap">
                                  <div className="text-xs text-blue-800 bg-blue-50 p-2.5 rounded-xl border border-blue-200 flex-1">
                                    <strong>Approved by Operator:</strong> Proposal approved. Single-use execution token ready.
                                  </div>
                                  <button
                                    onClick={() => handleExecuteFullRemediation(option)}
                                    disabled={isLoading}
                                    className="px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white rounded-xl font-bold text-xs flex items-center gap-2 transition-colors disabled:opacity-50"
                                  >
                                    {isLoading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Zap className="w-3.5 h-3.5" />}
                                    <span>Execute Full Remediation (With Token)</span>
                                  </button>
                                </div>
                              )}

                              {exec && exec.status === 'EXECUTED' && (
                                <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-900 rounded-xl text-xs space-y-1 w-full">
                                  <div className="font-bold flex items-center gap-1.5">
                                    <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                                    <span>Full Remediation Successfully Executed</span>
                                  </div>
                                  <p className="text-[11px] text-emerald-700 font-mono">
                                    Single-use Token <code className="font-bold">{exec.single_use_token}</code> consumed and invalidated. Simulator routing state restored to baseline.
                                  </p>
                                </div>
                              )}
                            </>
                          )}

                          {/* Independent Verification Trigger */}
                          {exec && exec.status === 'EXECUTED' && (
                            <div className="pt-2 border-t border-purple-200/60 w-full space-y-3">
                              {!ver ? (
                                <button
                                  onClick={() => handleVerifyRecovery(option)}
                                  disabled={isLoading}
                                  className="px-4 py-2 bg-slate-900 hover:bg-slate-800 text-white rounded-xl font-bold text-xs flex items-center gap-2 transition-colors disabled:opacity-50"
                                >
                                  {isLoading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <ShieldAlert className="w-3.5 h-3.5 text-emerald-400" />}
                                  <span>Run Independent Recovery Verification</span>
                                </button>
                              ) : (
                                <div className="p-4 bg-white rounded-xl border border-emerald-200 space-y-2 shadow-sm">
                                  <div className="flex items-center justify-between">
                                    <div className="flex items-center gap-2">
                                      <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                                      <span className="font-bold text-slate-900 text-sm">Independent Verification Complete</span>
                                    </div>
                                    <span className="px-3 py-1 bg-emerald-100 text-emerald-900 font-bold rounded-full text-xs border border-emerald-300">
                                      Outcome: {ver.verification_outcome}
                                    </span>
                                  </div>
                                  <div className="grid grid-cols-3 gap-2 pt-2 text-[11px] font-mono text-slate-700 bg-slate-50 p-2.5 rounded-lg border border-slate-100">
                                    <div>Latency: <strong>{ver.evaluated_criteria.measured_latency_ms} ms</strong> (Pass: {ver.evaluated_criteria.latency_pass ? 'Yes' : 'No'})</div>
                                    <div>Success Rate: <strong>{((ver.evaluated_criteria.measured_success_rate || 0) * 100).toFixed(1)}%</strong> (Pass: {ver.evaluated_criteria.success_rate_pass ? 'Yes' : 'No'})</div>
                                    <div>Stale Fraction: <strong>{ver.evaluated_criteria.measured_stale_fraction}</strong> (Pass: {ver.evaluated_criteria.stale_fraction_pass ? 'Yes' : 'No'})</div>
                                  </div>
                                </div>
                              )}
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
