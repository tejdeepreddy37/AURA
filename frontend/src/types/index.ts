// -------------------------------------------------------------
// Core Domain-Neutral Types
// -------------------------------------------------------------

export interface SessionResponse {
  session_id: string;
  user_id?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ApiErrorDetail {
  loc: string[];
  msg: string;
  type: string;
}

export interface ApiErrorResponse {
  error_code: string;
  message: string;
  detail?: string;
  details?: Record<string, any>;
  request_id?: string;
  timestamp?: string;
}

// -------------------------------------------------------------
// Authentication & RBAC Governance Types
// -------------------------------------------------------------

export interface UserProfile {
  id: string;
  username: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_verified?: boolean;
  roles: string[];
  primary_role: string;
  permissions: string[];
  created_at: string;
  updated_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user_id: string;
  username: string;
  email: string;
  full_name: string;
  roles: string[];
  primary_role: string;
  permissions: string[];
}

export interface RegistrationConfirmation {
  user_id: string;
  username: string;
  email: string;
  full_name: string;
  account_type: string;
  roles: string[];
  primary_role: string;
  next_step: string;
  email_sent: boolean;
  email_status?: string;
  email_message: string;
  preview_verification_url?: string;
}

export interface RoleDefinition {
  id: string;
  name: string;
  description: string;
}

export interface PermissionDefinition {
  id: string;
  code: string;
  module: string;
  description: string;
}

export interface AuditLogEvent {
  id: string;
  event_type: string;
  user_id: string | null;
  session_id: string;
  resource_type: string | null;
  resource_id: string | null;
  action_status: string;
  details_json: Record<string, any>;
  ip_address: string | null;
  user_agent: string | null;
  timestamp: string;
}

// -------------------------------------------------------------
// Password Recovery & OTP Types
// -------------------------------------------------------------

export interface ForgotPasswordRequest {
  username_or_email: string;
}

export interface ForgotPasswordResponse {
  status: string;
  message: string;
}

export interface VerifyOTPRequest {
  email: string;
  otp: string;
}

export interface VerifyOTPResponse {
  status: string;
  message: string;
  masked_email?: string;
}

export interface ResetPasswordRequest {
  token?: string;
  new_password: string;
  confirm_password?: string;
}

export interface ResetPasswordResponse {
  status: string;
  message: string;
}

export type RecoveryStage = 'email' | 'check_inbox' | 'verify_otp' | 'new_password' | 'success';

// -------------------------------------------------------------
// Agent & Mission Types
// -------------------------------------------------------------

export interface MetricFinding {
  anomaly_type: string;
  metric_name: string;
  observed_value: number;
  baseline_value: number;
  absolute_deviation: number;
  relative_deviation_pct?: number | null;
  evaluated_steps: number[];
  supporting_evidence_references: string[];
}

export interface EvidencePackage {
  package_id: string;
  instance_id: string;
  scenario_id?: string | null;
  status: string;
  measured_findings: MetricFinding[];
  fact_summary: string;
  hypothesis_disclaimer: string;
  evaluated_observation_count: number;
  initial_state_fingerprint?: string | null;
}

export interface ConfigurationChange {
  change_id: string;
  step: number;
  metric_name: string;
  before_value: string;
  after_value: string;
  observation_id: string;
}

export interface ProvenanceTrace {
  classification: string;
  traceable_audit_event_id?: string | null;
  initiator_identity?: string | null;
  authorization_status?: string | null;
  explanation: string;
}

export interface ProvenanceFinding {
  change: ConfigurationChange;
  provenance: ProvenanceTrace;
}

export interface ProvenancePackage {
  package_id: string;
  instance_id: string;
  scenario_id?: string | null;
  status: string;
  findings: ProvenanceFinding[];
  fact_summary: string;
  hypothesis_disclaimer: string;
  evaluated_observation_count: number;
  initial_state_fingerprint?: string | null;
}

export interface Hypothesis {
  hypothesis_id: string;
  statement: string;
  supporting_evidence_references: string[];
  evidence_summary: string;
  interpretation: string;
  limitations_and_uncertainties: string;
}

export interface AgentProposal {
  proposal_id: string;
  mission_id?: string | null;
  proposing_agent: string;
  proposed_action: string;
  target_resource: string;
  action_parameters: Record<string, any>;
  evidence_references: string[];
  rationale: string;
  risk_assessment: {
    risk_level: string;
    impact_analysis: string;
    reversibility: boolean;
    potential_side_effects: string[];
  };
  expected_outcome: string;
}

export interface GovernanceValidationResult {
  proposal_id: string;
  allowed: boolean;
  executable: boolean;
  requires_approval: boolean;
  reason_code: string;
  explanation: string;
  evidence_status: string;
  timestamp: string;
  audit_event_id?: string | null;
}

export interface MissionResult {
  mission_id: string;
  instance_id: string;
  status: string;
  hypotheses: Hypothesis[];
  behavioral_package?: EvidencePackage | null;
  provenance_package?: ProvenancePackage | null;
  proposal?: AgentProposal | null;
  governance_result?: GovernanceValidationResult | null;
  summary: string;
}

export interface PlannerRequest {
  plan_id: string;
  instance_id: string;
  window_size?: number;
  min_required_observations?: number;
}

export interface ResponseOption {
  option_id: string;
  action_type: string;
  title: string;
  target_resource: string;
  action_parameters: Record<string, any>;
  evidence_references: string[];
  rationale: string;
  risk_assessment: {
    risk_level: string;
    impact_analysis: string;
    reversibility: boolean;
    potential_side_effects: string[];
  };
  executable: boolean;
  requires_human_approval: boolean;
  governance_reason_code?: string | null;
  governance_explanation?: string | null;
}

export interface PlannerResult {
  plan_id: string;
  instance_id: string;
  status: string;
  options: ResponseOption[];
  mission_result?: MissionResult | null;
  summary: string;
  limitations: string;
}

// -------------------------------------------------------------
// Incident Lifecycle & Execution Types
// -------------------------------------------------------------

export interface ActionExecutionSchema {
  id: string;
  incident_id?: string | null;
  instance_id?: string | null;
  proposal_id: string;
  action_type: string;
  status: string;
  single_use_token: string;
  token_used: boolean;
  requested_by_user_id?: string | null;
  approved_by_user_id?: string | null;
  executed_by_user_id?: string | null;
  governance_reason_code?: string | null;
  explanation?: string | null;
  pre_action_telemetry?: Record<string, any> | null;
  post_action_telemetry?: Record<string, any> | null;
  created_at: string;
  updated_at: string;
  executed_at?: string | null;
}

export interface RecoveryVerificationSchema {
  id: string;
  incident_id?: string | null;
  instance_id?: string | null;
  action_execution_id?: string | null;
  verification_outcome: string;
  evaluated_criteria: Record<string, any>;
  pre_recovery_telemetry?: Record<string, any> | null;
  post_recovery_telemetry?: Record<string, any> | null;
  verified_at: string;
}

export interface IncidentRecordSchema {
  id: string;
  incident_number: string;
  title: string;
  description?: string | null;
  affected_service: string;
  severity: string;
  source: string;
  is_simulated: boolean;
  simulator_instance_id?: string | null;
  instance_id?: string | null;
  lifecycle_state: string;
  scenario_id?: string | null;
  scenario_version?: string | null;
  total_steps?: number;
  initial_state_fingerprint?: string | null;
  time_detected: string;
  created_by_user_id?: string | null;
  affected_account_id?: string | null;
  potential_loss?: number | null;
  confirmed_loss?: number | null;
  prevented_loss?: number | null;
  recovered_amount?: number | null;
  created_at: string;
  updated_at: string;
}

export interface IncidentEvidenceSchema {
  id: string;
  incident_id: string;
  simulator_instance_id?: string | null;
  evidence_type: string;
  step?: number | null;
  target_gateway_id?: string | null;
  metrics_json?: Record<string, any> | null;
  audit_payload_json?: Record<string, any> | null;
  notes?: string | null;
  created_at: string;
}

export interface AgentStatusSummary {
  bea_status: string; // NOT_RUN, WAITING_FOR_EVIDENCE, COMPLETE, INSUFFICIENT_EVIDENCE, FAILED
  cpa_status: string;
  mrc_status: string;
  planner_status: string;
}

export interface IncidentDetailResponse {
  incident: IncidentRecordSchema;
  agent_statuses: AgentStatusSummary;
  evidence_timeline: IncidentEvidenceSchema[];
  bea_package?: EvidencePackage | null;
  cpa_package?: ProvenancePackage | null;
  mrc_result?: MissionResult | null;
  planner_result?: PlannerResult | null;
  current_telemetry?: Record<string, any> | null;
  executions: ActionExecutionSchema[];
  verifications: RecoveryVerificationSchema[];
  audit_logs: Record<string, any>[];
  sandbox_ledger?: Record<string, any> | null;
}

export interface CreateIncidentRequest {
  title: string;
  description?: string;
  affected_service: string;
  severity: string;
  source?: string;
  is_simulated?: boolean;
  simulator_instance_id?: string;
  time_detected?: string;
}

export interface AttachEvidenceRequest {
  evidence_type: string;
  step?: number;
  target_gateway_id?: string;
  metrics_json?: Record<string, any>;
  audit_payload_json?: Record<string, any>;
  notes?: string;
}

export interface ConnectorSchema {
  id: string;
  name: string;
  category: string;
  status: string; // NOT_CONNECTED, CONFIG_REQUIRED, CONNECTED
  description: string;
  last_sync?: string | null;
  config_fields: string[];
}

export interface IntegrationsCatalogResponse {
  connectors: ConnectorSchema[];
}

export interface IncidentLifecycleResponse {
  incident: IncidentRecordSchema;
  current_telemetry?: Record<string, any> | null;
  executions: ActionExecutionSchema[];
  verifications: RecoveryVerificationSchema[];
}

export interface CandidateLead {
  candidate_id: string;
  row_index: number;
  primary_identifier: string;
  affected_entity?: string | null;
  amount?: number | null;
  timestamp?: string | null;
  anomaly_score: number;
  suggested_severity: string;
  detection_reasons: string[];
  supporting_records: Record<string, any>;
}

export interface CSVAnalysisResult {
  filename: string;
  schema_info: {
    detected_schema_type: string;
    confidence: number;
    inferred_columns: Record<string, string>;
    primary_key_column?: string | null;
    amount_column?: string | null;
    entity_column?: string | null;
    timestamp_column?: string | null;
  };
  data_quality: {
    total_rows: number;
    total_columns: number;
    quality_score_pct: number;
    missing_values_by_column: Record<string, number>;
    duplicate_records_count: number;
    validation_warnings: string[];
  };
  analytics: {
    observed_facts: {
      total_rows: number;
      total_columns: number;
      columns_evaluated: string[];
      numeric_volume_sum?: number | null;
      numeric_min?: number | null;
      numeric_max?: number | null;
      time_span?: { start?: string | null; end?: string | null } | null;
    };
    calculated_statistics: {
      mean_value?: number | null;
      median_value?: number | null;
      standard_deviation?: number | null;
      interquartile_range?: number | null;
      outlier_count: number;
    };
    ai_interpretations: {
      pattern_summary: string;
      investigation_recommendation: string;
      disclaimer: string;
    };
    top_entities: { entity: string; count: number; total_amount?: number }[];
    volume_over_time: { date: string; volume: number }[];
    events_over_time: { date: string; count: number }[];
    candidates_count: number;
  };
  candidates: CandidateLead[];
  sample_records: Record<string, any>[];
}

export interface CreateCandidateInvestigationRequest {
  dataset_filename: string;
  candidate_id: string;
  row_index: number;
  primary_identifier: string;
  affected_entity?: string | null;
  amount?: number | null;
  timestamp?: string | null;
  suggested_severity?: string;
  detection_reasons?: string[];
  supporting_records?: Record<string, any>;
  anomaly_score?: number;
  dataset_summary?: Record<string, any> | null;
  existing_incident_id?: string | null;
}

// -------------------------------------------------------------
// Power BI Analytics, Five-Agent & ML Modeling Types
// -------------------------------------------------------------

export interface ColumnProfile {
  name: string;
  semantic_type: 'INTEGER' | 'FLOAT' | 'CATEGORICAL' | 'DATETIME' | 'BOOLEAN' | 'STRING' | 'EMPTY';
  semantic_role?: string;
  secondary_roles?: string[];
  confidence?: 'HIGH' | 'MODERATE' | 'LOW' | 'UNCERTAIN';
  confidence_score?: number;
  is_identifier?: boolean;
  is_potential_target?: boolean;
  is_potential_predictor?: boolean;
  supporting_evidence?: string[];
  contradicting_evidence?: string[];
  alternative_roles?: string[];
  uncertainty_reason?: string;
  warnings?: string[];
  missing_count: number;
  missing_pct: number;
  unique_count: number;
  min_value?: any;
  max_value?: any;
  mean_value?: number;
  median_value?: number;
  std_value?: number;
  outlier_count?: number;
  top_categories?: { value: string; count: number }[];
}

export interface VariableIntelligenceItem {
  name: string;
  physical_type: string;
  inferred_type: string;
  primary_role: string;
  secondary_roles: string[];
  confidence: 'HIGH' | 'MODERATE' | 'LOW' | 'UNCERTAIN';
  confidence_score: number;
  supporting_evidence: string[];
  contradicting_evidence: string[];
  alternative_roles: string[];
  uncertainty_reason?: string | null;
  cardinality: number;
  unique_ratio: number;
  missing_count: number;
  missing_percentage: number;
  is_constant: boolean;
  is_identifier: boolean;
  is_potential_target: boolean;
  is_potential_predictor: boolean;
  numeric_characteristics?: Record<string, any> | null;
  categorical_characteristics?: Record<string, any> | null;
  temporal_characteristics?: Record<string, any> | null;
  warnings: string[];
}

export interface TargetCandidateItem {
  column_name: string;
  target_type: string;
  confidence: 'HIGH' | 'MODERATE' | 'LOW' | 'UNCERTAIN';
  suitability_score: number;
  evidence: string[];
  limitations_or_leakage_risks: string[];
  suitable_analytical_methods: string[];
}

export interface FeatureCandidateItem {
  column_name: string;
  feature_type: string;
  suitability_score: number;
  importance_rationale: string;
  recommended_preprocessing: string;
}

export interface CapabilityAssessmentItem {
  capability: string;
  status: 'AVAILABLE' | 'CONDITIONALLY_AVAILABLE' | 'UNAVAILABLE' | 'INSUFFICIENT_DATA';
  reason: string;
  required_variables: string[];
  eligible_variables: string[];
  sample_size_notes: string;
  key_assumptions: string[];
  blocking_issues: string[];
  warnings: string[];
}

export interface AnalyticalOpportunityItem {
  id: string;
  category: string;
  title: string;
  explanation: string;
  target_variable?: string | null;
  candidate_predictors: string[];
  available_methods: string[];
  recommended_pathway: string[];
  assumptions_and_prerequisites: string[];
  limitations_and_causal_caveats: string[];
}

export interface DataQualityDimensionItem {
  dimension: string;
  score_pct: number;
  weight: number;
  finding: string;
  details: Record<string, any>;
}

export interface DataQualityAssessmentItem {
  overall_quality_score: number;
  quality_band: string;
  dimensions: DataQualityDimensionItem[];
  primary_concerns: string[];
  remediation_recommendations: string[];
  formula_explanation: string;
}

export interface StructuralSummaryItem {
  row_count: number;
  column_count: number;
  cell_count: number;
  memory_bytes: number;
  duplicate_rows: number;
  duplicate_columns: string[];
  empty_columns: string[];
  constant_columns: string[];
  identifier_columns: string[];
  high_cardinality_columns: string[];
  sparse_columns: string[];
  shape_description: string;
}

export interface RelationshipCandidateItem {
  source_col: string;
  target_col: string;
  relationship_type: string;
  strength: number;
  metric_name: string;
  p_value?: number | null;
  notes: string;
  causal_disclaimer: string;
}

export interface DatasetIntelligenceProfile {
  dataset_id: string;
  version_id?: string | null;
  dataset_name: string;
  sha256_hash?: string | null;
  profile_timestamp: string;
  structural_summary: StructuralSummaryItem;
  data_quality: DataQualityAssessmentItem;
  variables: VariableIntelligenceItem[];
  primary_target_candidate?: TargetCandidateItem | null;
  target_candidates: TargetCandidateItem[];
  feature_candidates: FeatureCandidateItem[];
  capability_map: Record<string, CapabilityAssessmentItem>;
  opportunities: AnalyticalOpportunityItem[];
  key_relationships: RelationshipCandidateItem[];
  global_limitations: string[];
  recommended_next_actions: string[];
}

export interface DataProfile {
  total_rows: number;
  total_columns: number;
  duplicate_rows: number;
  quality_score_pct: number;
  columns: ColumnProfile[];
  warnings: string[];
}

export interface DatasetVersionItem {
  id: string;
  version_number: number;
  description: string;
  row_count: number;
  column_count: number;
  sha256_hash: string;
  created_at: string;
}

export interface DatasetCompletenessInfo {
  expected_row_count: number;
  available_row_count: number;
  missing_row_count: number;
  completeness_ratio: number;
  is_partial_dataset: boolean;
  completeness_status: 'COMPLETE' | 'PARTIAL';
  completeness_warning?: string | null;
}

export interface DatasetListItem {
  id: string;
  name: string;
  filename: string;
  file_format: string;
  current_version_number: number;
  row_count: number;
  available_row_count?: number;
  is_partial_dataset?: boolean;
  completeness_status?: 'COMPLETE' | 'PARTIAL';
  completeness_warning?: string | null;
  column_count: number;
  quality_score_pct: number;
  created_at: string;
  updated_at: string;
}

export interface DatasetDetail {
  id: string;
  dataset_id?: string;
  name: string;
  filename: string;
  file_format: string;
  current_version_number: number;
  current_version_id?: string;
  versions: DatasetVersionItem[];
  dataset_completeness?: DatasetCompletenessInfo;
  profile: DataProfile;
  intelligence?: DatasetIntelligenceProfile;
  dataset_intelligence?: DatasetIntelligenceProfile;
  preview: Record<string, any>[];
  sample_data?: Record<string, any>[];
  created_at: string;
  updated_at: string;
}

export type DatasetDetailResponse = DatasetDetail;

export interface KpiCard {
  id: string;
  label: string;
  value: string;
  raw_value: number;
  type: string;
  provenance: string;
}

export interface AggregationDataPoint {
  x: string;
  y: number;
}

export interface AnomalyDiagnostics {
  detected: boolean;
  outlier_count: number;
  method?: string;
  lower_bound?: number;
  upper_bound?: number;
  baseline_dataset_mean?: number;
  sensitivity_mean_without_outliers?: number;
  delta_mean?: number;
  data_preservation_policy?: string;
  detected_values_sample?: number[];
}

export interface AggregationResponse {
  x_column: string;
  y_column: string;
  aggregation: string;
  data: AggregationDataPoint[];
  provenance: string;
  filtered_rows?: number;
  total_groups?: number;
  dataset_total?: number;
  dataset_mean?: number;
  grouped_mean?: number;
  top_n_sum?: number;
  top_n_avg?: number;
  anomaly_diagnostics?: AnomalyDiagnostics;
}

export interface CorrelationMatrix {
  columns: string[];
  matrix: Record<string, Record<string, number>> | Array<{ column: string; values: number[] }>;
  correlation_matrix?: Record<string, Record<string, number>>;
  matrix_dict?: Record<string, Record<string, number>>;
  calculation_status?: string;
  unavailability_reason?: string;
  provenance?: string;
}

export interface DistributionBin {
  bin_start: number;
  bin_end: number;
  label: string;
  count: number;
}

export interface DistributionMetrics {
  column: string;
  count: number;
  mean: number;
  median: number;
  std_dev: number;
  min: number;
  max: number;
  q25: number;
  q75: number;
  iqr: number;
  skewness: number;
  bins: DistributionBin[];
  is_skewed: boolean;
  status?: string;
}

export interface ChartRecommendation {
  chart_type: 'BAR' | 'LINE' | 'SCATTER' | 'AREA' | 'HISTOGRAM' | 'DONUT';
  x_column: string;
  y_column: string;
  aggregation: string;
  reason: string;
  rationale?: string;
}

export interface CleaningRecipeItem {
  action: 'remove_duplicates' | 'impute_missing' | 'cap_outliers';
  column?: string;
  strategy?: 'mean' | 'median' | 'mode' | 'drop';
}

export interface CleaningPreviewResponse {
  recipe: CleaningRecipeItem[];
  before: {
    total_rows: number;
    duplicate_rows: number;
    quality_score_pct: number;
  };
  after: {
    total_rows: number;
    duplicate_rows: number;
    quality_score_pct: number;
  };
  sample_before: Record<string, any>[];
  sample_after: Record<string, any>[];
  changes_summary: string[];
}

export interface ModelTrainingResult {
  task_type: 'classification' | 'regression';
  target_column: string;
  algorithm: string;
  metrics: {
    accuracy?: number;
    precision?: number;
    recall?: number;
    f1_score?: number;
    roc_auc?: number;
    r2_score?: number;
    rmse?: number;
    mae?: number;
  };
  feature_importances: { feature: string; importance: number }[];
  confusion_matrix?: { labels: string[]; matrix: number[][] };
  residuals?: { predicted: number[]; actual: number[] };
  training_samples: number;
  test_samples: number;
}

export type AgentIdentifier =
  | 'ORCHESTRATOR'
  | 'DATA_INTELLIGENCE'
  | 'ANALYSIS_MODEL_INTELLIGENCE'
  | 'REASONING_DECISION'
  | 'EVIDENCE_OUTCOME';

export interface AgentTaskStep {
  step_number: number;
  agent: AgentIdentifier;
  action: string;
  tool: string;
  status: 'PENDING' | 'IN_PROGRESS' | 'COMPLETED' | 'FAILED';
  input_params: Record<string, any>;
  output_summary?: string;
  latency_ms?: number;
  timestamp: string;
}

export interface ExecutionPlan {
  query: string;
  dataset_id: string;
  steps: AgentTaskStep[];
  current_step_index: number;
  status: 'INITIALIZED' | 'EXECUTING' | 'SUCCESS' | 'FAILED';
  started_at: string;
  completed_at?: string;
}

export interface AgentQueryResponse {
  query: string;
  execution_plan: ExecutionPlan;
  answer: string;
  reasoning_trace: {
    summary: string;
    key_drivers: string[];
    risks_limitations: string[];
    actionable_recommendations: string[];
  };
  evidence_validation: {
    status: 'VERIFIED' | 'VALIDATION_FAILED' | 'PARTIAL';
    receipt_id: string;
    tolerance_boundary: string;
    verified_data_points: Record<string, any>;
    sha256_seal: string;
  };
  chart_data?: AggregationResponse;
  kpis?: KpiCard[];
}

export interface BenchmarkTaskResult {
  task: string;
  task_type?: 'CALCULATION' | 'FALSE_CLAIM_REJECTION';
  ground_truth: any;
  aura_agent_result: any;
  baseline_result?: any;
  aura_accuracy_pct: number;
  baseline_accuracy_pct: number;
  aura_time_ms: number;
  baseline_time_ms: number;
  status: string;
}

export interface CompetitorComparison {
  system: string;
  execution_status: 'RUN' | 'NOT RUN' | 'FAILED';
  calculation_accuracy_pct?: number | null;
  false_claim_rejection_pct?: number | null;
  overall_benchmark_score_pct?: number | null;
  accuracy_pct?: number | null;
  completion_rate_pct?: number | null;
  evidence_correctness_pct?: number | null;
  unsupported_claims_passed?: number | null;
  latency_ms?: number | null;
  estimated_cost_usd?: number | null;
  notes: string;
}

export interface BenchmarkEvaluationResult {
  evaluation_suite: string;
  timestamp: string;
  metric_definitions?: Record<string, string>;
  total_benchmark_tasks: number;
  passed_benchmark_tasks: number;
  task_completion_rate_pct: number;
  aura_calculation_accuracy_pct?: number;
  aura_false_claim_rejection_pct?: number;
  aura_overall_accuracy_pct: number;
  tasks: BenchmarkTaskResult[];
  comparisons?: CompetitorComparison[];
  comparison_notes: string;
}

// -------------------------------------------------------------
// Investigation Studio Types (Stage 2/3/4)
// -------------------------------------------------------------

export type InvestigationStatus = 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED' | 'BLOCKED' | 'HALTED' | 'CANCELLED' | 'CREATED' | 'PLANNING' | 'WAITING_FOR_ANALYSIS' | 'ADAPTIVE_DECISION' | 'VALIDATING';

export type HypothesisStatus =
  | 'PROPOSED'
  | 'TESTING'
  | 'SUPPORTED'
  | 'PARTIALLY_SUPPORTED'
  | 'NOT_SUPPORTED'
  | 'REFUTED'
  | 'INCONCLUSIVE'
  | 'INSUFFICIENT_DATA'
  | 'INVALID';

export type VerificationStatus = 'VERIFIED' | 'DISCREPANCY_DETECTED' | 'UNVERIFIABLE' | 'PENDING_VERIFICATION';

export type HypothesisMethod =
  | 'BIVARIATE_CORRELATION'
  | 'GROUP_RATE_DIFFERENCE'
  | 'FEATURE_IMPORTANCE'
  | 'DISTRIBUTION_COMPARISON'
  | 'DATA_QUALITY_ASSESSMENT';

export interface Hypothesis {
  id: string;
  statement: string;
  method: HypothesisMethod;
  status: HypothesisStatus;
  target_variable?: string | null;
  predictor_variables: string[];
  decision_rule: string;
  effect_size_metric?: string | null;
  p_value_or_ci?: string | null;
  statistical_explanation?: string | null;
  uncertainty_notes: string[];
  evidence_citations: string[];
}

export interface InvestigationStep {
  step_number: number;
  task_id: string;
  agent: 'ORCHESTRATOR' | 'DATA_INTELLIGENCE' | 'ANALYSIS_MODEL_INTELLIGENCE' | 'REASONING_DECISION' | 'EVIDENCE_OUTCOME';
  tool_name: string;
  purpose: string;
  selection_rationale: string;
  status: string;
  input_parameters: Record<string, any>;
  output_result?: Record<string, any> | null;
  evidence_references: string[];
  impact_on_investigation: string;
  next_action_or_stopping_reason: string;
  is_adaptive_follow_up?: boolean;
  adaptive_trigger?: string | null;
  start_time?: string | null;
  end_time?: string | null;
  duration_ms?: number | null;
  error_message?: string | null;
}

export interface EvidenceItem {
  evidence_id: string;
  claim: string;
  raw_output_reference: string;
  raw_values: Record<string, any>;
  source_agent: 'ORCHESTRATOR' | 'DATA_INTELLIGENCE' | 'ANALYSIS_MODEL_INTELLIGENCE' | 'REASONING_DECISION' | 'EVIDENCE_OUTCOME';
  computation_engine: string;
  dataset_id: string;
  dataset_version_id: string;
  metric_path: string;
  verification_status: VerificationStatus;
  verification_explanation: string;
  tolerance_rule: string;
  sha256_seal?: string | null;
  operation_id?: string | null;
  statistical_method?: string | null;
  input_variables?: string[] | null;
  sample_size?: number | null;
  parameters?: Record<string, any> | null;
  limitations?: string[] | null;
  created_at: string;
}

export interface FindingClaim {
  finding_id: string;
  assertion: string;
  evidence_ids: string[];
  confidence_level: string;
}

export interface DecisionBrief {
  executive_conclusion: string;
  key_findings: FindingClaim[];
  competing_hypotheses_evaluated: Hypothesis[];
  predictions_and_uncertainty?: Record<string, any> | null;
  recommended_actions: string[];
  expected_outcomes: string[];
  risks_and_limitations: string[];
  unanswered_questions: string[];
  reproducibility_and_provenance: Record<string, any>;
  causal_disclaimer: string;
}

export interface InvestigationFeasibility {
  is_feasible: boolean;
  status: string;
  question_type?: string;
  target_candidate?: string | null;
  identified_dimensions: string[];
  identified_measures: string[];
  missing_variables: string[];
  feasibility_notes: string;
}

export interface InvestigationRequest {
  dataset_id: string;
  dataset_version_id?: string;
  objective: string;
  scope_constraints?: Record<string, any>;
  source_opportunity_id?: string;
  max_steps?: number;
  max_adaptive_steps?: number;
}

export interface InvestigationResponse {
  investigation_id: string;
  objective: string;
  dataset_id: string;
  dataset_version_id: string;
  dataset_name: string;
  status: InvestigationStatus;
  max_steps?: number;
  feasibility: InvestigationFeasibility;
  questions_investigated: string[];
  hypotheses: Hypothesis[];
  steps: InvestigationStep[];
  evidence_items: EvidenceItem[];
  unresolved_questions: string[];
  decision_brief?: DecisionBrief | null;
  statistical_summary?: Record<string, any> | null;
  stopping_reason?: string | null;
  analytical_plan?: AnalyticalPlan | null;
  adaptive_decisions?: any[] | null;
  evidence_ledger?: EvaluatedEvidenceItem[] | null;
  execution_records?: MethodExecutionRecord[] | null;
  plan_revisions?: PlanRevision[] | null;
  investigation_synthesis?: InvestigationSynthesis | null;
  created_at: string;
  completed_at?: string | null;
  total_duration_ms?: number | null;
}

export interface InvestigationSuggestion {
  title: string;
  objective: string;
  category: string;
  target_column?: string | null;
  relevant_columns: string[];
  feasibility_rationale: string;
  opportunity_id?: string | null;
  priority_level?: string | null;
  composite_priority_score?: number | null;
  priority_rationale?: string | null;
  discovery_evidence?: Record<string, any> | null;
  recommended_next_step?: string | null;
}

// -------------------------------------------------------------
// Mission 8 — Autonomous Discovery & Opportunity Intelligence
// -------------------------------------------------------------
export type OpportunityCategory =
  | 'DISTRIBUTIONAL_IRREGULARITY'
  | 'SEGMENT_DIFFERENCE'
  | 'VARIABLE_RELATIONSHIP'
  | 'OUTCOME_ASSOCIATION'
  | 'OUTLIER_PATTERN'
  | 'UNUSUAL_SUBGROUP'
  | 'AGGREGATE_SUBGROUP_DIVERGENCE'
  | 'TEMPORAL_SHIFT'
  | 'RISK_CONCENTRATION'
  | 'DATA_QUALITY_ANOMALY';

export type OpportunityStatus =
  | 'CANDIDATE'
  | 'ACTIVE'
  | 'INVESTIGATING'
  | 'CONFIRMED'
  | 'REVISED'
  | 'RESOLVED'
  | 'PRUNED'
  | 'INFEASIBLE';

export interface OpportunityEvidence {
  metric_name: string;
  observed_value: any;
  baseline_value?: any;
  statistical_signal?: number | null;
  sample_size: number;
  data_grounding: string;
  limitations: string[];
}

export interface DiscoveryScoreBreakdown {
  signal_strength: number;
  data_adequacy: number;
  analytical_feasibility: number;
  potential_investigative_value: number;
  composite_priority_score: number;
  scoring_formulation: string;
  scoring_caveats: string;
}

export interface InvestigationOpportunity {
  opportunity_id: string;
  dataset_id: string;
  dataset_version_id: string;
  title: string;
  investigative_question: string;
  category: OpportunityCategory;
  target_variable?: string | null;
  variables_involved: string[];
  discovery_evidence: OpportunityEvidence;
  why_generated: string;
  supporting_metrics: Record<string, any>;
  candidate_methods: string[];
  analytical_feasibility: string;
  priority_rank: number;
  priority_level: string;
  score_breakdown: DiscoveryScoreBreakdown;
  priority_rationale: string;
  status: OpportunityStatus;
  recommended_next_step: string;
  is_suppressed: boolean;
  suppression_reason?: string | null;
}

export interface DiscoveryOpportunityProfile {
  dataset_id: string;
  dataset_version_id: string;
  total_candidates_detected: number;
  prioritized_opportunities: InvestigationOpportunity[];
  suppressed_opportunities: InvestigationOpportunity[];
  discovery_summary: string;
  method_readiness: Record<string, boolean>;
  dataset_quality_notes?: string | null;
  evaluated_at: string;
}

export interface DashboardNavigationParams {
  datasetId?: string;
  versionId?: string;
  xCol?: string;
  yCol?: string;
  chartType?: 'BAR' | 'LINE' | 'AREA' | 'SCATTER' | 'DONUT' | 'HISTOGRAM';
}

export type IntentType =
  | 'DESCRIPTIVE'
  | 'COMPARISON'
  | 'ASSOCIATION'
  | 'EXPLANATORY_INVESTIGATIVE'
  | 'PREDICTION'
  | 'SEGMENTATION'
  | 'ANOMALY_DETECTION'
  | 'TEMPORAL_TREND'
  | 'CAUSAL'
  | 'OPEN_ENDED_EXPLORATION'
  | 'UNSUPPORTED_OUT_OF_DOMAIN';

export type QuestionFeasibilityStatus =
  | 'SUPPORTED'
  | 'PARTIALLY_SUPPORTED'
  | 'NEEDS_CLARIFICATION'
  | 'INSUFFICIENT_DATA'
  | 'UNSUPPORTED';

export interface VariableMapping {
  user_phrase: string;
  matched_variable: string;
  mapping_type: string;
  confidence: 'HIGH' | 'MODERATE' | 'LOW';
  evidence: string[];
  alternative_candidates: string[];
  is_ambiguous: boolean;
  semantic_role?: string | null;
  is_quarantined_identifier: boolean;
}

export interface Subquestion {
  subquestion_id: string;
  question: string;
  intent: IntentType;
  target_variable?: string | null;
  focal_variables: string[];
  execution_order: number;
  rationale: string;
}

export interface CausalAssessment {
  has_causal_language: boolean;
  detected_causal_phrases: string[];
  dataset_is_observational: boolean;
  causal_identification_possible: boolean;
  can_only_address_via_association: boolean;
  limitations_and_caveats: string[];
  required_assumptions_for_causal_inference: string[];
}

export interface AmbiguityAssessment {
  is_ambiguous: boolean;
  ambiguity_type: string;
  details?: string | null;
  candidate_interpretations: string[];
  clarification_needed: boolean;
  suggested_clarification_question?: string | null;
}

export interface CapabilityReadinessComparison {
  dataset_suitable: boolean;
  implemented_in_aura: boolean;
  readiness_notes: string;
  unmet_prerequisites: string[];
}

export interface QuestionUnderstandingResponse {
  understanding_id: string;
  dataset_id: string;
  version_id?: string | null;
  original_question: string;
  normalized_question: string;
  primary_intent: IntentType;
  secondary_intents: IntentType[];
  all_detected_intents: IntentType[];
  objective_summary: string;
  target_candidate?: string | null;
  target_status: string;
  variable_mappings: VariableMapping[];
  unmapped_phrases: string[];
  subquestions: Subquestion[];
  feasibility_status: QuestionFeasibilityStatus;
  feasibility_notes: string;
  dataset_readiness: CapabilityReadinessComparison;
  missing_requirements: string[];
  unsupported_aspects: string[];
  alternative_supported_formulation?: string | null;
  ambiguity: AmbiguityAssessment;
  causal_assessment: CausalAssessment;
  overall_confidence: 'HIGH' | 'MODERATE' | 'LOW';
  confidence_rationale: string;
  next_step_recommendation: string;
  timestamp: string;
}

// ============================================================================
// Mission 5: Universal Analytical Planning Intelligence Types
// ============================================================================

export type PlanStatus =
  | 'READY'
  | 'READY_WITH_WARNINGS'
  | 'PARTIALLY_SUPPORTED'
  | 'NEEDS_CLARIFICATION'
  | 'BLOCKED'
  | 'UNSUPPORTED';

export type StepStatus =
  | 'PLANNED'
  | 'READY'
  | 'CONDITIONAL'
  | 'BLOCKED'
  | 'NOT_EXECUTABLE';

export type MethodCategory =
  | 'DATA_QUALITY'
  | 'DESCRIPTIVE'
  | 'DISTRIBUTION'
  | 'ASSOCIATION'
  | 'GROUP_COMPARISON'
  | 'PREDICTIVE_CLASSIFICATION'
  | 'PREDICTIVE_REGRESSION'
  | 'SEGMENTATION'
  | 'ANOMALY_DETECTION'
  | 'TEMPORAL_TREND'
  | 'CAUSAL';

export type IssueSeverity = 'INFO' | 'WARNING' | 'ERROR' | 'CRITICAL';

export type ExecutionReadinessStatus =
  | 'READY_FOR_EXECUTION'
  | 'REQUIRES_USER_INPUT'
  | 'DEGRADED_EXECUTION'
  | 'BLOCKED_MISSING_PREREQUISITES'
  | 'UNSUPPORTED_OUT_OF_SCOPE';

export interface ValidationIssue {
  issue_id: string;
  severity: IssueSeverity;
  code: string;
  message: string;
  affected_step_id?: string | null;
  affected_variable?: string | null;
  remediation_suggestion?: string | null;
}

export interface MethodRequirement {
  method_id: string;
  method_name: string;
  category: MethodCategory;
  min_sample_size: number;
  supported_target_types: string[];
  supported_feature_types: string[];
  requires_target: boolean;
  requires_group: boolean;
  assumptions: string[];
  limitations: string[];
  is_implemented_in_aura: boolean;
  execution_source: string;
}

export interface RejectedMethod {
  method_id: string;
  method_name: string;
  category: MethodCategory;
  rejection_reason: string;
  missing_requirements: string[];
  alternative_suggested?: string | null;
}

export interface DAGEdge {
  from_step_id: string;
  to_step_id: string;
  dependency_type: string;
}

export interface DependencyGraph {
  nodes: string[];
  edges: DAGEdge[];
  is_acyclic: boolean;
  topological_order: string[];
  parallelizable_groups: string[][];
  critical_path: string[];
}

export interface AnalyticalPlanStep {
  step_id: string;
  step_order: number;
  title: string;
  objective: string;
  method_id: string;
  method_name: string;
  method_category: MethodCategory;
  status: StepStatus;
  target_variable?: string | null;
  feature_variables: string[];
  grouping_variables: string[];
  quarantined_variables: string[];
  input_requirements: Record<string, any>;
  preconditions: string[];
  assumptions: string[];
  validation_requirements: string[];
  dependencies: string[];
  expected_output: string;
  expected_evidence: string[];
  uncertainty_requirements: string[];
  limitations: string[];
  warnings: string[];
  selection_rationale: string;
  estimated_cost: number;
  can_execute: boolean;
  blocked_reason?: string | null;
  is_parallelizable: boolean;
}

export interface PlanningConstraints {
  max_budget?: number;
  allow_predictive_modeling?: boolean;
  require_stratification?: boolean;
  enforce_strict_quarantine?: boolean;
  max_feature_count?: number;
  alpha_significance?: number;
}

export interface AnalyticalPlanRequest {
  dataset_id: string;
  version_id?: string | null;
  question: string;
  constraints?: PlanningConstraints | null;
  force_refresh?: boolean;
}

export interface AnalyticalPlan {
  plan_id: string;
  dataset_id: string;
  dataset_version_id: string;
  question: string;
  normalized_question: string;
  overall_objective: string;
  primary_intent: string;
  secondary_intents: string[];
  plan_status: PlanStatus;
  execution_readiness: ExecutionReadinessStatus;
  summary: string;
  selected_methods: string[];
  rejected_methods: RejectedMethod[];
  steps: AnalyticalPlanStep[];
  dependency_graph: DependencyGraph;
  expected_evidence: string[];
  assumptions: string[];
  limitations: string[];
  warnings: string[];
  blocking_issues: string[];
  clarification_requirements: string[];
  validation_issues: ValidationIssue[];
  budget: number;
  estimated_complexity: string;
  deterministic_plan_fingerprint: string;
  created_at: string;
}

// =============================================================================
// Mission 6: Adaptive Investigation Engine Interfaces
// =============================================================================

export type ExecutionState =
  | 'PENDING'
  | 'RUNNING'
  | 'SUCCESS'
  | 'PARTIAL_SUCCESS'
  | 'FAILED'
  | 'BLOCKED'
  | 'SKIPPED'
  | 'CANCELLED';

export type EvidenceClassification =
  | 'DESCRIPTIVE'
  | 'EXPLORATORY'
  | 'ASSOCIATIONAL'
  | 'ROBUST_ASSOCIATION'
  | 'PREDICTIVE'
  | 'VALIDATED_PREDICTIVE'
  | 'CONTRADICTORY'
  | 'POTENTIAL_DIVERGENCE'
  | 'INCONCLUSIVE'
  | 'INSUFFICIENT'
  | 'INSUFFICIENT_EVIDENCE'
  | 'OBSERVED'
  | 'INVALID';

export type EvidenceDependencyType =
  | 'PRIMARY_DIRECT'
  | 'SUPPORTING_DEPENDENT'
  | 'INDEPENDENT_CONFIRMATORY'
  | 'ROBUSTNESS_CHECK'
  | 'CONTRADICTORY';

export type AdaptiveDecisionType =
  | 'EXECUTE_NEXT_PLANNED_STEP'
  | 'PRIORITIZE_STEP'
  | 'ADD_SUPPORTED_ANALYSIS'
  | 'REVISE_PLAN'
  | 'REFINE_HYPOTHESIS'
  | 'INVESTIGATE_CONTRADICTION'
  | 'REQUEST_CLARIFICATION'
  | 'DEFER_STEP'
  | 'STOP_SUFFICIENT_EVIDENCE'
  | 'STOP_BUDGET_EXHAUSTED'
  | 'STOP_NO_PROGRESS'
  | 'STOP_UNSUPPORTED'
  | 'STOP_EXECUTION_FAILURE'
  | 'STOP_USER_REQUEST';

export type StoppingReason =
  | 'SUFFICIENT_EVIDENCE'
  | 'BUDGET_EXHAUSTED'
  | 'NO_PROGRESS'
  | 'UNSUPPORTED_SCOPE'
  | 'CRITICAL_FAILURE'
  | 'CLARIFICATION_REQUIRED'
  | 'USER_CANCELLED';

export interface MethodExecutionRecord {
  execution_id: string;
  investigation_id: string;
  plan_id: string;
  step_id: string;
  method_id: string;
  method_name: string;
  category: MethodCategory;
  dataset_id: string;
  dataset_version_id: string;
  inputs: Record<string, any>;
  execution_state: ExecutionState;
  start_time: string;
  end_time?: string | null;
  duration_ms: number;
  output_result: Record<string, any>;
  result_schema: string;
  is_valid: boolean;
  errors: string[];
  warnings: string[];
  cost: number;
  seed?: number | null;
  evidence_ids: string[];
}

export interface EvidenceQualityScore {
  sample_size: number;
  sample_size_valid: boolean;
  assumptions_met: boolean;
  effect_size_observed?: number | null;
  confidence_interval?: [number, number] | null;
  uncertainty_quantified: boolean;
  uncertainty_notes: string[];
  quality_rating: string;
}

export interface EvaluatedEvidenceItem {
  evidence_id: string;
  investigation_id: string;
  source_step_id: string;
  source_method_id: string;
  claim: string;
  classification: EvidenceClassification;
  quality: EvidenceQualityScore;
  dependency_type?: EvidenceDependencyType;
  parent_evidence_id?: string | null;
  relevance_to_question: string;
  answered_objectives: string[];
  unresolved_objectives: string[];
  raw_values: Record<string, any>;
  limitations: string[];
  sha256_seal: string;
  created_at: string;
}

export interface AdaptiveDecision {
  decision_id: string;
  investigation_id: string;
  step_number: number;
  decision_type: AdaptiveDecisionType;
  trigger: string;
  decision_rationale: string;
  evidence_ids_considered: string[];
  candidate_actions: string[];
  selected_action: string;
  rejected_alternatives: Array<Record<string, string>>;
  budget_remaining: number;
  cost_delta: number;
  confidence: number;
  timestamp: string;
}

export interface PlanRevision {
  revision_id: string;
  plan_id: string;
  version: number;
  trigger_evidence_id?: string | null;
  trigger_rationale: string;
  added_steps: AnalyticalPlanStep[];
  removed_step_ids: string[];
  deferred_step_ids: string[];
  revised_dag: DependencyGraph;
  created_at: string;
}

export interface FindingProvenanceTrace {
  primary_evidence_id: string;
  robustness_evidence_ids: string[];
  dependent_evidence_ids: string[];
  source_opportunity_id?: string | null;
  subgroup_consistency?: string | null;
  multiplicity_adjusted: boolean;
  sample_limitation_warning?: string | null;
  calibrated_claim_status: string;
}

export interface SynthesisFinding {
  finding_id: string;
  claim: string;
  evidence_ids: string[];
  source_step_id: string;
  relevant_variables: string[];
  quantitative_metrics: Record<string, any>;
  evidence_classification: EvidenceClassification;
  calibrated_claim_status?: string;
  provenance_trace?: FindingProvenanceTrace;
  limitations: string[];
  uncertainty: string;
}

export interface InvestigationSynthesis {
  investigation_id: string;
  original_question: string;
  investigation_objective: string;
  executive_conclusion: string;
  key_findings: SynthesisFinding[];
  contradictory_evidence: string[];
  hypothesis_outcomes: Array<Record<string, any>>;
  investigation_history_summary: string[];
  adaptive_decision_summary: string[];
  unanswered_questions: string[];
  risks_and_limitations: string[];
  stopping_rationale: string;
  recommended_actions: string[];
  reproducibility_token: string;
  created_at: string;
}

// -------------------------------------------------------------
// Mission 7 — Six-Stage Canonical Investigation Workflow Types
// -------------------------------------------------------------
export type WorkflowStageId =
  | 'STAGE_01_DATA_INTELLIGENCE'
  | 'STAGE_02_DISCOVERY_EXPLORATION'
  | 'STAGE_03_INVESTIGATION_PLANNING'
  | 'STAGE_04_ANALYTICAL_INVESTIGATION'
  | 'STAGE_05_EVIDENCE_VALIDATION'
  | 'STAGE_06_INTELLIGENCE_SYNTHESIS';

export type WorkflowStageStatus =
  | 'NOT_STARTED'
  | 'QUEUED'
  | 'ACTIVE'
  | 'COMPLETED'
  | 'FAILED'
  | 'PAUSED'
  | 'SKIPPED';

export type OperationStatus =
  | 'QUEUED'
  | 'RUNNING'
  | 'COMPLETED'
  | 'FAILED'
  | 'REJECTED'
  | 'SKIPPED'
  | 'PRUNED'
  | 'SUPERSEDED';

export interface OperationRecord {
  operation_id: string;
  investigation_id: string;
  stage_id: WorkflowStageId;
  operation_name: string;
  operation_type: string;
  purpose: string;
  trigger: string;
  execution_status: OperationStatus;
  parent_operation_id?: string | null;
  dependency_ids?: string[];
  method?: string | null;
  inputs?: Record<string, any> | null;
  dataset_version_ref?: string | null;
  results?: Record<string, any> | null;
  metrics?: Record<string, any> | null;
  sql_query?: string | null;
  decision?: string | null;
  evidence_refs?: string[];
  error_details?: string | null;
  next_action?: string | null;
  start_time?: string | null;
  completion_time?: string | null;
  duration_ms?: number | null;
}

export interface StageSummary {
  stage_id: WorkflowStageId;
  title: string;
  description: string;
  status: WorkflowStageStatus;
  total_operations: number;
  completed_operations: number;
  failed_operations: number;
  skipped_operations: number;
  active_operation_id?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
  stage_summary_notes?: string | null;
  operations: OperationRecord[];
}

export interface GraphNode {
  id: string;
  label: string;
  stage_id: WorkflowStageId;
  operation_type: string;
  status: OperationStatus;
  method?: string | null;
  metrics_preview?: string | null;
  decision?: string | null;
}

export interface GraphEdge {
  source: string;
  target: string;
  edge_type: string;
  description?: string | null;
}

export interface AdaptiveInvestigationGraph {
  investigation_id: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  active_branches: string[];
  pruned_branches: string[];
}

export interface WorkflowInvestigationView {
  investigation_id: string;
  objective: string;
  dataset_id: string;
  dataset_version_id: string;
  dataset_name: string;
  overall_status: string;
  active_stage_id?: WorkflowStageId | null;
  stages: StageSummary[];
  graph: AdaptiveInvestigationGraph;
  total_duration_ms?: number | null;
  created_at: string;
  completed_at?: string | null;
  stopping_reason?: string | null;
  deterministic_replay_token?: string | null;
}

// -------------------------------------------------------------
// Mission 11: Enterprise SQL & Relational Intelligence Types
// -------------------------------------------------------------

export type RelationshipType = 'ONE_TO_ONE' | 'ONE_TO_MANY' | 'MANY_TO_ONE' | 'MANY_TO_MANY' | 'UNKNOWN';
export type RelationshipConfidence = 'HIGH' | 'MEDIUM' | 'LOW' | 'UNCERTAIN';
export type RelationshipValidationStatus = 'VALIDATED' | 'PLAUSIBLE' | 'UNCONFIRMED' | 'REJECTED';

export interface ColumnDefinition {
  name: string;
  data_type: string;
  nullable: boolean;
  null_rate: number;
  unique_count: number;
  unique_ratio: number;
  is_identifier: boolean;
  is_candidate_key: boolean;
  sample_values?: any[];
}

export interface TableSchema {
  table_name: string;
  dataset_id: string;
  dataset_version_id: string;
  columns: ColumnDefinition[];
  row_count: number;
  primary_key_candidates: string[];
  foreign_key_candidates: string[];
  identifier_columns: string[];
  quality_concerns: string[];
}

export interface InferredRelationship {
  relationship_id: string;
  source_table: string;
  source_column: string;
  target_table: string;
  target_column: string;
  relationship_type: RelationshipType;
  confidence_score: number;
  confidence_level: RelationshipConfidence;
  supporting_evidence: string[];
  validation_status: RelationshipValidationStatus;
  overlap_ratio: number;
  cardinality_ratio: number;
  has_null_keys: boolean;
  limitations: string[];
}

export interface RelationalCollection {
  collection_id: string;
  name: string;
  description?: string | null;
  tables: TableSchema[];
  inferred_relationships: InferredRelationship[];
  metadata?: Record<string, any>;
  created_at: string;
}

export interface GeneratedSQLQuery {
  query_id: string;
  collection_id: string;
  question: string;
  rationale: string;
  sql: string;
  parameters: Record<string, any>;
  referenced_tables: string[];
  referenced_columns: string[];
  join_relationships: string[];
  aggregation_type?: string | null;
  generated_at: string;
}

export interface SQLValidationResult {
  is_valid: boolean;
  query_type: string;
  validated_tables: string[];
  validated_columns: string[];
  join_validity: boolean;
  warnings: string[];
  errors: string[];
  estimated_complexity: string;
}

export interface SQLExecutionResult {
  execution_id: string;
  query_id: string;
  collection_id: string;
  sql: string;
  execution_time_ms: number;
  row_count: number;
  columns: string[];
  rows: Record<string, any>[];
  summary_statistics: Record<string, any>;
  limitations: string[];
  sha256_seal: string;
  executed_at: string;
}

export interface SQLResultInterpretation {
  question: string;
  key_findings: string[];
  significant_patterns: string[];
  cohort_comparisons: Record<string, any>[];
  suggested_follow_ups: string[];
  limitations: string[];
}

// ============================================================================
// CONTINUOUS INTELLIGENCE & CHANGE DETECTION (M12)
// ============================================================================

export type ChangeType =
  | 'COLUMN_ADDED'
  | 'COLUMN_REMOVED'
  | 'COLUMN_RENAMED_CANDIDATE'
  | 'DATA_TYPE_CHANGED'
  | 'NULLABILITY_CHANGED'
  | 'IDENTIFIER_CHANGED'
  | 'SEMANTIC_ROLE_CHANGED'
  | 'ROW_COUNT_CHANGED'
  | 'CARDINALITY_CHANGED'
  | 'DUPLICATE_RATE_CHANGED'
  | 'MISSINGNESS_RATE_CHANGED'
  | 'QUALITY_SCORE_CHANGED'
  | 'COMPLETENESS_CHANGED'
  | 'VALIDITY_CHANGED'
  | 'NUMERIC_DISTRIBUTION_DRIFT'
  | 'CATEGORICAL_DISTRIBUTION_DRIFT'
  | 'NEW_ANOMALY_DETECTED'
  | 'RELATIONAL_TABLE_ADDED'
  | 'RELATIONAL_TABLE_REMOVED'
  | 'RELATIONAL_CARDINALITY_CHANGED'
  | 'RELATIONAL_CONFIDENCE_CHANGED'
  | 'RELATIONAL_ORPHAN_EMERGENCE'
  | 'RELATIONAL_INTEGRITY_DEGRADED';

export type ChangePriority = 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW' | 'NEGLIGIBLE';

export type FindingLifecycleState =
  | 'NEW'
  | 'PERSISTING'
  | 'STRENGTHENED'
  | 'WEAKENED'
  | 'RESOLVED'
  | 'REVERSED'
  | 'INVALIDATED'
  | 'INSUFFICIENT_NEW_EVIDENCE'
  | 'NEEDS_REVALIDATION';

export type AlertCategory =
  | 'DATA_QUALITY_REGRESSION'
  | 'STRUCTURAL_CHANGE'
  | 'DISTRIBUTION_DRIFT'
  | 'NEW_SIGNAL'
  | 'FINDING_STRENGTHENED'
  | 'FINDING_WEAKENED'
  | 'FINDING_REVERSED'
  | 'FINDING_RESOLVED'
  | 'INVESTIGATION_RECOMMENDED'
  | 'INVESTIGATION_REOPEN_RECOMMENDED'
  | 'RELATIONAL_CHANGE';

export type AlertSeverity = 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';

export type AlertLifecycleState = 'ACTIVE' | 'ACKNOWLEDGED' | 'DISMISSED' | 'RESOLVED';

export type MonitoringStatus = 'ENABLED' | 'PAUSED';

export type TargetType = 'DATASET' | 'RELATIONAL_COLLECTION';

export interface DetectedChange {
  change_id: string;
  dataset_id: string;
  source_version_id: string;
  target_version_id: string;
  target_entity: string;
  change_type: ChangeType;
  actual_measurements: Record<string, any>;
  method_used: string;
  supporting_evidence: string[];
  limitations: string[];
  priority: ChangePriority;
  priority_reason: string;
  detected_at: string;
}

export interface StructuralDiff {
  added_columns: string[];
  removed_columns: string[];
  renamed_candidates: Array<{
    original_column: string;
    candidate_column: string;
    confidence_score: number;
    evidence: string[];
  }>;
  type_changes: Array<Record<string, any>>;
  nullable_changes: Array<Record<string, any>>;
  identifier_changes: Array<Record<string, any>>;
}

export interface VolumeDiff {
  source_rows: number;
  target_rows: number;
  row_count_delta: number;
  row_growth_pct: number;
  source_cols: number;
  target_cols: number;
  duplicate_rate_delta: number;
  column_missingness_deltas: Record<string, number>;
}

export interface QualityDiff {
  source_completeness: number;
  target_completeness: number;
  source_validity: number;
  target_validity: number;
  quality_score_delta: number;
  regressions_detected: string[];
}

export interface DriftMetric {
  column_name: string;
  data_type: string;
  method: string;
  statistic: number;
  p_value?: number | null;
  adjusted_p_value?: number | null;
  is_significant: boolean;
  practical_significance: boolean;
  cohens_d?: number | null;
  psi_score?: number | null;
  tvd_score?: number | null;
  summary_stats: Record<string, any>;
  limitations: string[];
}

export interface FindingEvaluation {
  evaluation_id: string;
  finding_id: string;
  investigation_id?: string | null;
  assertion: string;
  previous_state: string;
  new_state: FindingLifecycleState;
  variables_involved: string[];
  original_metric_value?: number | null;
  new_metric_value?: number | null;
  effect_size_delta?: number | null;
  direction_reversed: boolean;
  reasoning: string;
  evidence_references: string[];
  limitations: string[];
  evaluated_at: string;
}

export interface ReopeningDecision {
  decision_id: string;
  investigation_id: string;
  source_version_id: string;
  target_version_id: string;
  triggering_change_ids: string[];
  affected_finding_ids: string[];
  reason: string;
  priority: ChangePriority;
  recommended_scope: string[];
  execution_mode: 'AUTOMATIC_REOPEN' | 'REOPEN_RECOMMENDED';
  deduplication_fingerprint: string;
  executed_investigation_id?: string | null;
  created_at: string;
}

export interface IntelligenceAlert {
  alert_id: string;
  category: AlertCategory;
  target_id: string;
  source_version_id: string;
  target_version_id: string;
  severity: AlertSeverity;
  priority: ChangePriority;
  title: string;
  evidence_explanation: string;
  actual_measurements: Record<string, any>;
  relevant_change_ids: string[];
  relevant_finding_ids: string[];
  limitations: string[];
  recommended_action: string;
  deduplication_fingerprint: string;
  lifecycle_state: AlertLifecycleState;
  created_at: string;
}

export interface MonitoringTarget {
  monitoring_id: string;
  target_type: TargetType;
  target_id: string;
  name: string;
  baseline_version_id: string;
  last_evaluated_version_id?: string | null;
  status: MonitoringStatus;
  config: Record<string, any>;
  owner_id?: string | null;
  created_at: string;
  updated_at: string;
  last_evaluation_status?: string | null;
  last_evaluation_summary?: Record<string, any> | null;
}

export interface VersionComparisonResult {
  comparison_id: string;
  dataset_id: string;
  source_version_id: string;
  target_version_id: string;
  structural_diff: StructuralDiff;
  volume_diff: VolumeDiff;
  quality_diff: QualityDiff;
  drift_metrics: DriftMetric[];
  detected_changes: DetectedChange[];
  findings_evaluations: FindingEvaluation[];
  reopening_decisions: ReopeningDecision[];
  alerts: IntelligenceAlert[];
  summary: string;
  evaluated_at: string;
}





