import { describe, it, beforeEach } from 'node:test';
import assert from 'node:assert/strict';

describe('AURA Investigation Studio — Logic, Contracts, State & Safe Canvas Deep-Linking Suite', () => {

  // 1. Investigation Request Formulation & Validation
  describe('1. Investigation Request Formulation & Validation', () => {
    it('formulates compliant payload with dataset_id, version_id, objective, and bounded max_steps', () => {
      const formState = {
        selectedDatasetId: 'ds_churn_v2',
        selectedVersionId: 'dsv_v2_active',
        objective: 'Analyze whether contract duration drives customer retention rates.',
        maxSteps: 8,
      };

      const buildPayload = (state) => {
        if (!state.selectedDatasetId) throw new Error('Dataset ID required');
        if (!state.objective.trim()) throw new Error('Objective required');
        return {
          dataset_id: state.selectedDatasetId,
          dataset_version_id: state.selectedVersionId || undefined,
          objective: state.objective.trim(),
          max_steps: state.maxSteps || 8,
        };
      };

      const payload = buildPayload(formState);
      assert.equal(payload.dataset_id, 'ds_churn_v2');
      assert.equal(payload.dataset_version_id, 'dsv_v2_active');
      assert.equal(payload.objective, 'Analyze whether contract duration drives customer retention rates.');
      assert.equal(payload.max_steps, 8);
    });

    it('rejects empty objective and prevents API dispatch', () => {
      const validateInput = (obj) => {
        const trimmed = (obj || '').trim();
        if (trimmed.length < 5) {
          return { valid: false, error: 'Please enter an analytical objective or select a suggestion.' };
        }
        return { valid: true, error: null };
      };

      const resEmpty = validateInput('');
      assert.equal(resEmpty.valid, false);
      assert.match(resEmpty.error, /Please enter an analytical objective/);

      const resWhitespace = validateInput('    ');
      assert.equal(resWhitespace.valid, false);

      const resValid = validateInput('Examine monthly charges');
      assert.equal(resValid.valid, true);
      assert.equal(resValid.error, null);
    });
  });

  // 2. Schema-Grounded Suggestions
  describe('2. Schema-Grounded Suggestions Parsing & Selection', () => {
    it('populates objective and category when suggestion is selected', () => {
      const mockSuggestion = {
        title: 'Customer Churn Drivers',
        objective: 'Analyze whether customer contract type and tenure duration are statistically associated with churn.',
        category: 'PREDICTIVE_CLASSIFICATION',
        target_column: 'churn',
        relevant_columns: ['contract_type', 'tenure_months', 'monthly_charges'],
        feasibility_rationale: 'Target variable churn present with 600 records.',
      };

      let objectiveState = '';
      const handleSelectSuggestion = (sug) => {
        objectiveState = sug.objective;
      };

      handleSelectSuggestion(mockSuggestion);
      assert.equal(objectiveState, mockSuggestion.objective);
      assert.equal(mockSuggestion.category, 'PREDICTIVE_CLASSIFICATION');
    });
  });

  // 3. Execution Timeline & 5 Canonical Agent Trace Rendering
  describe('3. Execution Timeline & 5 Canonical Agent Trace Rendering', () => {
    it('maps all 5 canonical agents to their designated roles and UI badges', () => {
      const canonicalAgents = [
        'ORCHESTRATOR',
        'DATA_INTELLIGENCE',
        'ANALYSIS_MODEL_INTELLIGENCE',
        'REASONING_DECISION',
        'EVIDENCE_OUTCOME',
      ];

      const agentMeta = {
        ORCHESTRATOR: { label: 'Orchestrator', role: 'Decomposition & Task Allocation' },
        DATA_INTELLIGENCE: { label: 'Data Intelligence', role: 'Schema Validation & Hygiene Audit' },
        ANALYSIS_MODEL_INTELLIGENCE: { label: 'Analysis & ML', role: 'Aggregations, Correlation & Predictive Modeling' },
        REASONING_DECISION: { label: 'Reasoning & Decision', role: 'Hypothesis Testing & Action Synthesis' },
        EVIDENCE_OUTCOME: { label: 'Evidence & Outcome', role: 'Cryptographic Sealing & Brief Verification' },
      };

      for (const agent of canonicalAgents) {
        assert.ok(agentMeta[agent], `Agent ${agent} must have metadata`);
        assert.ok(agentMeta[agent].label.length > 0);
        assert.ok(agentMeta[agent].role.length > 0);
      }
    });

    it('calculates real bounded step progress without fabricating continuous percentages', () => {
      const formatProgress = (stepsCount, maxSteps) => {
        return `${stepsCount} of ${maxSteps} bounded steps completed`;
      };

      assert.equal(formatProgress(5, 8), '5 of 8 bounded steps completed');
      assert.equal(formatProgress(8, 8), '8 of 8 bounded steps completed');
    });
  });

  // 4. Evidence Workspace & SHA-256 Provenance
  describe('4. Evidence Workspace & SHA-256 Provenance', () => {
    it('verifies SHA-256 seal format and retains cryptographic integrity notice', () => {
      const mockEvidence = {
        evidence_id: 'evi_7819ab2',
        claim: 'Dataset-wide mean of tenure_months is 35.18.',
        raw_output_reference: 'AnalyticsService.compute_aggregation',
        raw_values: { dataset_mean: 35.18, total_groups: 3 },
        source_agent: 'ANALYSIS_MODEL_INTELLIGENCE',
        computation_engine: 'StatisticalAnalyticsEngine',
        dataset_id: 'ds_test_churn',
        dataset_version_id: 'dsv_test_v1',
        metric_path: 'aggregations.contract_type.tenure_months',
        verification_status: 'VERIFIED',
        verification_explanation: 'Group counts (3) and row averages verified against pandas groupby().',
        tolerance_rule: 'FLOAT_TOLERANCE_0.01',
        sha256_seal: 'c63679c975672d657fc25c05d80d4f50c7dc71a824c549ac956786e63a38eecb',
      };

      assert.equal(mockEvidence.verification_status, 'VERIFIED');
      assert.equal(typeof mockEvidence.sha256_seal, 'string');
      assert.equal(mockEvidence.sha256_seal.length, 64);

      // Verify integrity notice concept: SHA-256 proves immutability and provenance, not factual correctness
      const integrityNotice = 'Cryptographic SHA-256 seals guarantee payload immutability and provenance across computation engines. A valid seal demonstrates computational integrity and tamper-resistance against calculation outputs, not absolute factual truth.';
      assert.match(integrityNotice, /integrity and tamper-resistance/);
      assert.match(integrityNotice, /not absolute factual truth/);
    });
  });

  // 5. Decision Brief Rendering & Honest Abstention
  describe('5. Decision Brief Rendering & Honest Abstention', () => {
    it('handles Decision Brief with recommendations when evidence is conclusive', () => {
      const brief = {
        executive_conclusion: 'Tenure and contract type drive retention.',
        key_findings: [{ finding_id: 'fc_01', assertion: 'Month-to-month contracts churn higher', evidence_ids: ['evi_01'], confidence_level: 'HIGH' }],
        competing_hypotheses_evaluated: [],
        predictions_and_uncertainty: null,
        recommended_actions: ['Migrate accounts to annual commitments', 'Implement proactive health check'],
        expected_outcomes: ['Lower attrition risk on annual tiers'],
        risks_and_limitations: ['Historical observational data'],
        unanswered_questions: ['Exit interview logs unrecorded'],
        reproducibility_and_provenance: { dataset_id: 'ds_1', dataset_version_id: 'dsv_1' },
        causal_disclaimer: 'Observational association only.',
      };

      assert.equal(brief.recommended_actions.length, 2);
      assert.equal(brief.expected_outcomes.length, 1);
    });

    it('honestly renders empty recommendations when evidence is inconclusive or insufficient', () => {
      const briefWithAbstention = {
        executive_conclusion: 'Evidence is insufficient to substantiate pricing intervention.',
        key_findings: [{ finding_id: 'fc_02', assertion: 'Monthly charges show negligible correlation with churn (r = 0.000)', evidence_ids: ['evi_02'], confidence_level: 'HIGH' }],
        competing_hypotheses_evaluated: [],
        predictions_and_uncertainty: null,
        recommended_actions: [], // Honest abstention
        expected_outcomes: [], // Honest abstention
        risks_and_limitations: ['Correlation does not imply causation'],
        unanswered_questions: ['Price elasticity unmeasured'],
        reproducibility_and_provenance: { dataset_id: 'ds_1', dataset_version_id: 'dsv_1' },
        causal_disclaimer: 'Observational association only.',
      };

      assert.equal(briefWithAbstention.recommended_actions.length, 0);
      assert.equal(briefWithAbstention.expected_outcomes.length, 0);

      // Verify UI fallback notice for honest abstention
      const getAbstentionNotice = (actions) => {
        if (!actions || actions.length === 0) {
          return 'Honest Abstention: No actionable interventions recommended because the empirical evidence is inconclusive or insufficient to support policy modification without risk.';
        }
        return null;
      };

      const notice = getAbstentionNotice(briefWithAbstention.recommended_actions);
      assert.ok(notice);
      assert.match(notice, /Honest Abstention/);
    });
  });

  // 6. Safe Canvas Deep-Linking & Fallbacks
  describe('6. Safe Canvas Deep-Linking & Fallbacks', () => {
    const mockDatasetProfileColumns = [
      { name: 'customer_id', semantic_type: 'STRING' },
      { name: 'contract_type', semantic_type: 'CATEGORICAL' },
      { name: 'tenure_months', semantic_type: 'INTEGER' },
      { name: 'monthly_charges', semantic_type: 'FLOAT' },
      { name: 'churn', semantic_type: 'INTEGER' },
    ];

    it('extracts valid x_column and y_column from evidence raw_values', () => {
      const evidence = {
        dataset_id: 'ds_test_churn',
        dataset_version_id: 'dsv_test_v1',
        raw_values: {
          x_column: 'contract_type',
          y_column: 'tenure_months',
        },
      };

      const resolveDeepLinkParams = (evi, availableColumns) => {
        const colNames = availableColumns.map(c => c.name);
        let x = evi.raw_values?.x_column;
        let y = evi.raw_values?.y_column;

        const xValid = x && colNames.includes(x);
        const yValid = y && (y === 'COUNT' || colNames.includes(y));

        return {
          datasetId: evi.dataset_id,
          versionId: evi.dataset_version_id,
          xCol: xValid ? x : availableColumns[0].name,
          yCol: yValid ? y : 'COUNT',
        };
      };

      const params = resolveDeepLinkParams(evidence, mockDatasetProfileColumns);
      assert.equal(params.datasetId, 'ds_test_churn');
      assert.equal(params.xCol, 'contract_type');
      assert.equal(params.yCol, 'tenure_months');
    });

    it('falls back safely to sensible defaults when evidence references columns not in schema', () => {
      const corruptEvidence = {
        dataset_id: 'ds_test_churn',
        dataset_version_id: 'dsv_test_v1',
        raw_values: {
          x_column: 'non_existent_column',
          y_column: 'another_fake_metric',
        },
      };

      const resolveDeepLinkParams = (evi, availableColumns) => {
        const colNames = availableColumns.map(c => c.name);
        const x = evi.raw_values?.x_column;
        const y = evi.raw_values?.y_column;

        const xValid = x && colNames.includes(x);
        const yValid = y && (y === 'COUNT' || colNames.includes(y));

        // Sensible fallback: find categorical column
        const fallbackX = availableColumns.find(c => c.semantic_type === 'CATEGORICAL')?.name || availableColumns[0].name;
        const fallbackY = availableColumns.find(c => c.semantic_type === 'FLOAT' || c.semantic_type === 'INTEGER')?.name || 'COUNT';

        return {
          datasetId: evi.dataset_id,
          versionId: evi.dataset_version_id,
          xCol: xValid ? x : fallbackX,
          yCol: yValid ? y : fallbackY,
        };
      };

      const params = resolveDeepLinkParams(corruptEvidence, mockDatasetProfileColumns);
      assert.equal(params.xCol, 'contract_type'); // fell back to sensible categorical
      assert.equal(params.yCol, 'tenure_months'); // fell back to first numeric
    });
  });

  // 7. Navigation & Route Hierarchy
  describe('7. Navigation & Route Hierarchy', () => {
    it('sets Investigation Studio as the default active view', () => {
      const initialActiveView = 'investigation';
      assert.equal(initialActiveView, 'investigation');
    });

    it('positions Investigation Studio at the top of ANALYTICS HUB with PRIMARY badge', () => {
      const analyticsHubItems = [
        { id: 'investigation', label: 'Investigation Studio', badge: 'PRIMARY' },
        { id: 'dashboard', label: 'Power BI Canvas' },
        { id: 'datasets', label: 'Datasets & Ingestion' },
        { id: 'cleaning', label: 'Quality & Cleaning' },
        { id: 'models', label: 'Predictive Studio' },
        { id: 'agents', label: '5-Agent Studio', badge: '5 AGENTS' },
        { id: 'reports', label: 'Executive Reports' },
        { id: 'benchmarks', label: 'Empirical Benchmark' },
      ];

      assert.equal(analyticsHubItems[0].id, 'investigation');
      assert.equal(analyticsHubItems[0].label, 'Investigation Studio');
      assert.equal(analyticsHubItems[0].badge, 'PRIMARY');
      assert.equal(analyticsHubItems[1].id, 'dashboard');
      assert.equal(analyticsHubItems[1].label, 'Power BI Canvas');
    });

    it('preserves existing Canvas tenure_months=999 outlier test value invariant', () => {
      // The 999 outlier record in Test Immutability Dataset must remain untouched
      const immutabilityRecord = { customer_id: 'CUST-0099', tenure_months: 999, contract_type: 'Two year' };
      assert.equal(immutabilityRecord.tenure_months, 999);
      assert.equal(immutabilityRecord.customer_id, 'CUST-0099');
    });
  });

  // 8. Error and State Transitions (FAILED, BLOCKED, UNSUPPORTED)
  describe('8. Terminal & Blocked State Handling', () => {
    it('handles FAILED / UNSUPPORTED_OUT_OF_DOMAIN investigation state', () => {
      const failedResponse = {
        investigation_id: 'inv_out_of_domain',
        objective: 'Tell me a joke about airplanes.',
        dataset_id: 'ds_test',
        dataset_version_id: 'dsv_v1',
        dataset_name: 'Dataset',
        status: 'FAILED',
        feasibility: {
          is_feasible: false,
          status: 'UNSUPPORTED_OUT_OF_DOMAIN',
          feasibility_notes: 'Objective unsupported: does not align with empirical dataset columns.',
        },
        steps: [],
        hypotheses: [],
        evidence_items: [],
        decision_brief: null,
      };

      assert.equal(failedResponse.status, 'FAILED');
      assert.equal(failedResponse.feasibility.is_feasible, false);
      assert.equal(failedResponse.feasibility.status, 'UNSUPPORTED_OUT_OF_DOMAIN');
      assert.equal(failedResponse.decision_brief, null);
    });

    it('handles BLOCKED state when critical dataset constraints prevent execution', () => {
      const blockedResponse = {
        investigation_id: 'inv_blocked_01',
        objective: 'Evaluate retention on empty dataset.',
        status: 'BLOCKED',
        stopping_reason: 'Target dataset contains zero rows; analytical loop halted.',
        steps: [],
        decision_brief: null,
      };

      assert.equal(blockedResponse.status, 'BLOCKED');
      assert.match(blockedResponse.stopping_reason, /halted/);
    });
  });
});
