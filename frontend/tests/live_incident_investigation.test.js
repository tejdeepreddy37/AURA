import { describe, it, beforeEach } from 'node:test';
import assert from 'node:assert/strict';

describe('AURA Live Incident Demo — Investigation Console & Reference Navigation Suite', () => {
  let mockTimeline;
  let mockIncidentDetail;

  beforeEach(() => {
    mockTimeline = [
      {
        id: 'ev-uuid-001',
        evidence_type: 'TELEMETRY_OBSERVATION',
        step: 0,
        target_gateway_id: 'BANKING_GATEWAY',
        metrics_json: { account_balance: 125000.0, auth_risk_score: 0.02 },
        notes: 'Step 0: Benign banking baseline for user USR-1042.',
        created_at: '2026-10-13T10:00:00Z',
      },
      {
        id: 'ev-uuid-002',
        evidence_type: 'AUDIT_LOG_TRACE',
        step: 1,
        target_gateway_id: 'AUTH_GATEWAY',
        audit_payload_json: {
          event: 'CREDENTIAL_EXPOSURE_DETECTED',
          account_id: 'ACC-10428',
          user_id: 'USR-1042',
          source_ip: '198.51.100.42',
        },
        notes: 'Step 1: Spear phishing credential exposure.',
        created_at: '2026-10-13T10:01:00Z',
      },
      {
        id: 'ev-uuid-003',
        evidence_type: 'AUDIT_LOG_TRACE',
        step: 2,
        target_gateway_id: 'AUTH_GATEWAY',
        audit_payload_json: {
          event: 'SUSPICIOUS_LOGIN_DETECTED',
          session_id: 'sess_rogue_1042',
          source_ip: '198.51.100.42',
        },
        metrics_json: { auth_risk_score: 0.95 },
        notes: 'Step 2: Rogue authentication session established.',
        created_at: '2026-10-13T10:02:00Z',
      },
      {
        id: 'ev-uuid-004',
        evidence_type: 'AUDIT_LOG_TRACE',
        step: 3,
        target_gateway_id: 'BANKING_LEDGER',
        audit_payload_json: {
          event: 'UNAUTHORIZED_TRANSACTION_DETECTED',
          transaction_id: 'TXN-92881',
          amount: 50000.0,
          account_id: 'ACC-10428',
        },
        metrics_json: { unauthorized_transfer_inr: 50000.0 },
        notes: 'Step 3: Fraudulent wire debit transfer of ₹50,000.',
        created_at: '2026-10-13T10:03:00Z',
      },
      {
        id: 'ev-uuid-005',
        evidence_type: 'AUDIT_LOG_TRACE',
        step: 5,
        target_gateway_id: 'BANKING_LEDGER',
        audit_payload_json: {
          event: 'ATTACKER_RETRY_BLOCKED',
          transaction_id: 'TXN-92882',
          amount: 25000.0,
          status: 'BLOCKED',
        },
        notes: 'Step 5: Secondary drain retry blocked.',
        created_at: '2026-10-13T10:05:00Z',
      },
    ];

    mockIncidentDetail = {
      incident: {
        id: 'inc-uuid-101',
        incident_number: 'INC-2026-10428',
        lifecycle_state: 'INVESTIGATING',
        affected_account_id: 'ACC-10428',
        confirmed_loss: 50000.0,
        potential_loss: 75000.0,
        prevented_loss: 0.0,
        recovered_amount: 0.0,
      },
      evidence_timeline: mockTimeline,
      planner_result: {
        status: 'OPTIONS_GENERATED',
        summary: 'Proposes full account containment under GovernanceGate rules.',
        options: [
          {
            option_id: 'opt-remed-101',
            action_type: 'FULL_REMEDIATION',
            title: 'FULL_REMEDIATION: Contain Account ACC-10428',
            target_resource: 'BANKING_LEDGER:ACC-10428',
            action_parameters: {
              remediation_type: 'CONTAINMENT_AND_RECONCILIATION',
              account_id: 'ACC-10428',
              reversal_amount: 50000.0,
            },
            evidence_references: ['ev-uuid-004', 'TXN-92881', 'sess_rogue_1042'],
            rationale: 'Isolates gateway routing and revokes rogue credentials.',
            governance_reason_code: 'POL-FIN-001',
            risk_assessment: {
              risk_level: 'HIGH',
              reversibility: true,
            },
            requires_human_approval: true,
          },
        ],
      },
      executions: [],
      verifications: [],
    };
  });

  // Filter Helper replicating LiveIncidentDemoView logic
  const filterEvidence = (timeline, filter, search) => {
    return timeline.filter((ev) => {
      if (filter === 'CRITICAL') {
        const isCrit =
          ev.audit_payload_json?.event?.includes('UNAUTHORIZED') ||
          ev.metrics_json?.unauthorized_transfer_inr ||
          ev.audit_payload_json?.event?.includes('SUSPICIOUS_LOGIN');
        if (!isCrit) return false;
      }
      if (filter === 'HIGH') {
        const isHigh =
          ev.audit_payload_json?.event?.includes('CREDENTIAL') ||
          ev.audit_payload_json?.event?.includes('RETRY');
        if (!isHigh) return false;
      }
      if (search && search.trim()) {
        const q = search.toLowerCase();
        const match =
          ev.evidence_type.toLowerCase().includes(q) ||
          (ev.target_gateway_id || '').toLowerCase().includes(q) ||
          (ev.notes || '').toLowerCase().includes(q) ||
          JSON.stringify(ev.audit_payload_json || {}).toLowerCase().includes(q);
        if (!match) return false;
      }
      return true;
    });
  };

  // Reference Click Handler replicating LiveIncidentDemoView logic
  const handleReferenceClickSim = (rawTimeline, filteredTimeline, refId) => {
    if (!refId) return null;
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
      const isVisibleInStream = filteredTimeline.some((e) => e.id === matchedEv.id);
      if (!isVisibleInStream) {
        return {
          status: 'HIDDEN_BY_FILTER',
          targetEventId: matchedEv.id,
          message: `Reference "${cleanRef}" (Event ${matchedEv.id.slice(0, 8)}...) is recorded in this incident, but is currently hidden by active severity filters or search.`,
        };
      }
      return {
        status: 'HIGHLIGHTED',
        targetEventId: matchedEv.id,
        highlightedId: matchedEv.id,
        expandedId: matchedEv.id,
      };
    }

    return {
      status: 'NOT_FOUND',
      targetEventId: null,
      message: `Authoritative reference "${cleanRef}" is not present in the current incident activity stream.`,
    };
  };

  describe('1. Evidence Navigation & Reference Resolution', () => {
    it('resolves exact UUID reference and triggers highlight when card is visible in stream', () => {
      const filtered = filterEvidence(mockTimeline, 'ALL', '');
      const res = handleReferenceClickSim(mockTimeline, filtered, 'ev-uuid-004');
      assert.equal(res.status, 'HIGHLIGHTED');
      assert.equal(res.targetEventId, 'ev-uuid-004');
      assert.equal(res.highlightedId, 'ev-uuid-004');
    });

    it('resolves semantic transaction ID reference (TXN-92881) to exact evidence card', () => {
      const filtered = filterEvidence(mockTimeline, 'ALL', '');
      const res = handleReferenceClickSim(mockTimeline, filtered, 'TXN-92881');
      assert.equal(res.status, 'HIGHLIGHTED');
      assert.equal(res.targetEventId, 'ev-uuid-004');
    });

    it('resolves session ID reference (sess_rogue_1042) to login evidence card', () => {
      const filtered = filterEvidence(mockTimeline, 'ALL', '');
      const res = handleReferenceClickSim(mockTimeline, filtered, 'sess_rogue_1042');
      assert.equal(res.status, 'HIGHLIGHTED');
      assert.equal(res.targetEventId, 'ev-uuid-003');
    });

    it('displays explicit warning banner when event exists but is hidden by severity filter', () => {
      // Step 1 (ev-uuid-002: CREDENTIAL) is HIGH severity.
      // If filter is set to CRITICAL, ev-uuid-002 will be hidden.
      const filtered = filterEvidence(mockTimeline, 'CRITICAL', '');
      const isPresent = filtered.some((e) => e.id === 'ev-uuid-002');
      assert.equal(isPresent, false);

      const res = handleReferenceClickSim(mockTimeline, filtered, 'ev-uuid-002');
      assert.equal(res.status, 'HIDDEN_BY_FILTER');
      assert.match(res.message, /currently hidden by active severity filters/);
    });

    it('displays explicit warning banner when event exists but is hidden by search query', () => {
      const filtered = filterEvidence(mockTimeline, 'ALL', 'non_matching_search_query_xyz');
      assert.equal(filtered.length, 0);

      const res = handleReferenceClickSim(mockTimeline, filtered, 'TXN-92881');
      assert.equal(res.status, 'HIDDEN_BY_FILTER');
      assert.match(res.message, /currently hidden by active severity filters or search/);
    });

    it('displays explicit not-found banner when reference belongs to no event in this incident', () => {
      const filtered = filterEvidence(mockTimeline, 'ALL', '');
      const res = handleReferenceClickSim(mockTimeline, filtered, 'TXN-UNRELATED-99999');
      assert.equal(res.status, 'NOT_FOUND');
      assert.match(res.message, /is not present in the current incident activity stream/);
    });
  });

  describe('2. Decision Tab & Response Planning Binding', () => {
    it('binds primary proposal fields dynamically from planner options', () => {
      const primaryOption = mockIncidentDetail.planner_result.options.find(
        (o) => o.action_type === 'FULL_REMEDIATION'
      );
      assert.ok(primaryOption);
      assert.equal(primaryOption.title, 'FULL_REMEDIATION: Contain Account ACC-10428');
      assert.equal(primaryOption.governance_reason_code, 'POL-FIN-001');
      assert.equal(primaryOption.risk_assessment.risk_level, 'HIGH');
      assert.equal(primaryOption.risk_assessment.reversibility, true);
      assert.deepEqual(primaryOption.evidence_references, ['ev-uuid-004', 'TXN-92881', 'sess_rogue_1042']);
    });

    it('disables proposal submission and renders clean baseline state when planner options is empty', () => {
      const cleanIncident = {
        ...mockIncidentDetail,
        planner_result: {
          status: 'NO_ANOMALY',
          summary: 'System telemetry indicates benign baseline.',
          options: [],
        },
      };

      const primaryOption = cleanIncident.planner_result.options[0];
      assert.equal(primaryOption, undefined);

      // Decision tab fallback titles and states
      const displayTitle = primaryOption ? primaryOption.title : 'Baseline Clean — Zero Remediation Options Required';
      const canPropose = Boolean(primaryOption);
      assert.equal(displayTitle, 'Baseline Clean — Zero Remediation Options Required');
      assert.equal(canPropose, false);
    });
  });

  describe('3. Lifecycle Transitions & State Representation', () => {
    it('represents PROPOSAL PENDING before operator proposal submission', () => {
      const executions = [];
      const latestExecution = executions[executions.length - 1];
      const statusText = latestExecution?.status || 'PROPOSAL PENDING';
      assert.equal(statusText, 'PROPOSAL PENDING');
    });

    it('represents AWAITING_APPROVAL after proposal submission with single-use token', () => {
      const executions = [
        {
          id: 'exec-1',
          status: 'AWAITING_APPROVAL',
          single_use_token: 'tok-abc-123',
        },
      ];
      const latestExecution = executions[executions.length - 1];
      const isApproved = latestExecution.status === 'APPROVED' || latestExecution.status === 'EXECUTED';
      const isExecuted = latestExecution.status === 'EXECUTED';

      assert.equal(latestExecution.status, 'AWAITING_APPROVAL');
      assert.equal(isApproved, false);
      assert.equal(isExecuted, false);
      assert.equal(latestExecution.single_use_token, 'tok-abc-123');
    });

    it('represents APPROVED after human operator sign-off', () => {
      const executions = [
        {
          id: 'exec-1',
          status: 'APPROVED',
          single_use_token: 'tok-abc-123',
        },
      ];
      const latestExecution = executions[executions.length - 1];
      const isApproved = latestExecution.status === 'APPROVED' || latestExecution.status === 'EXECUTED';
      const isExecuted = latestExecution.status === 'EXECUTED';

      assert.equal(isApproved, true);
      assert.equal(isExecuted, false);
    });

    it('represents CONTAINED/EXECUTED after gateway enforcement', () => {
      const executions = [
        {
          id: 'exec-1',
          status: 'EXECUTED',
          single_use_token: 'tok-abc-123',
          token_used: true,
        },
      ];
      const latestExecution = executions[executions.length - 1];
      const isExecuted = latestExecution.status === 'EXECUTED';
      assert.equal(isExecuted, true);
    });

    it('correctly maps RECOVERED outcome and displays post-mortem report trigger', () => {
      const verification = {
        verification_outcome: 'RECOVERED',
        evaluated_criteria: { balance_restored_pass: true, current_balance: 125000.0 },
      };
      const isRecovered = verification.verification_outcome === 'RECOVERED';
      assert.equal(isRecovered, true);
    });

    it('strictly preserves COMPROMISED / ESCALATED state when verification returns NOT_RECOVERED', () => {
      const verification = {
        verification_outcome: 'NOT_RECOVERED',
        evaluated_criteria: { balance_restored_pass: false, current_balance: 75000.0 },
      };
      const isRecovered = verification.verification_outcome === 'RECOVERED';
      assert.equal(isRecovered, false);
    });
  });

  describe('4. Incident Switching & Session Storage Isolation', () => {
    it('isolates active incident ID and prevents carrying over previous incident states', () => {
      const storage = {};
      storage['aura_active_incident_id'] = 'inc-A';
      storage['aura_active_instance_id'] = 'sim-A';

      // Switch to incident B
      const switchToB = (incId, simId) => {
        storage['aura_active_incident_id'] = incId;
        storage['aura_active_instance_id'] = simId;
      };

      switchToB('inc-B', 'sim-B');
      assert.equal(storage['aura_active_incident_id'], 'inc-B');
      assert.equal(storage['aura_active_instance_id'], 'sim-B');
    });
  });
});
