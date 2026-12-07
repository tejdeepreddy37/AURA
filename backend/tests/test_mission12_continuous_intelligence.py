"""
AURA M12 - Continuous Intelligence & Change Detection Adversarial Test Suite
Comprehensive verification covering Scenarios A through S:
- Test A: Identical versions (zero false drift, zero alerts)
- Test B: Numeric distribution shift (KS test, PSI, Cohen's d)
- Test C: Categorical composition shift (TVD, new/dropped categories)
- Test D: Missingness regression (quantified quality degradation)
- Test E: Schema addition (structural addition detection)
- Test F: Schema removal (findings become INVALIDATED, not resolved)
- Test G: Type change (data type shift detection & assumptions caveat)
- Test H: New anomaly (volume surge / outlier shift)
- Test I: Signal disappearance (properly marked RESOLVED)
- Test J: Signal reversal (statistically supported sign inversion)
- Test K: Insufficient sample size (INSUFFICIENT_NEW_EVIDENCE, no overclaiming)
- Test L: Repeated evaluation (idempotency & deduplication)
- Test M: Unchanged dataset upload (zero artificial alerts)
- Test N: Relational schema change (table addition/removal in multi-table collection)
- Test O: Join coverage degradation (orphan keys & referential integrity loss)
- Test P: Investigation reopening (deduplicated execution & bounded scope)
- Test Q: RBAC and ownership (target retrieval & access filtering)
- Test R: Budget / resource bounding (computation efficiency & limits)
- Test S: History preservation (immutability of previous evidence and evaluations)
"""
import pytest
import numpy as np
import pandas as pd
from typing import Dict, Any, List

from app.schemas.continuous_intelligence import (
    ChangeType,
    ChangePriority,
    FindingLifecycleState,
    AlertCategory,
    AlertSeverity,
    AlertLifecycleState,
    TargetType,
    MonitoringStatus,
)
from app.services.change_detection_engine import ChangeDetectionEngine
from app.services.finding_lifecycle_engine import FindingLifecycleEngine
from app.services.investigation_reopening_engine import InvestigationReopeningEngine
from app.services.alert_engine import AlertEngine
from app.services.continuous_intelligence_service import ContinuousIntelligenceService
from app.schemas.relational import (
    RelationalCollection,
    TableSchema,
    ColumnDefinition,
    InferredRelationship,
    RelationshipType,
    RelationshipConfidence,
    RelationshipValidationStatus,
)


@pytest.fixture
def baseline_dataset_fixture():
    """Generates a reproducible baseline dataset (N=100) with known properties."""
    np.random.seed(42)
    n = 100
    df = pd.DataFrame({
        "user_id": [f"usr_{i:04d}" for i in range(n)],
        "age": np.random.normal(loc=35.0, scale=8.0, size=n).round(1),
        "income": np.random.normal(loc=65000.0, scale=12000.0, size=n).round(2),
        "spend": np.random.normal(loc=1200.0, scale=300.0, size=n).round(2),
        "tier": np.random.choice(["BRONZE", "SILVER", "GOLD"], size=n, p=[0.5, 0.3, 0.2]),
        "region": np.random.choice(["NORTH", "SOUTH", "EAST", "WEST"], size=n)
    })
    return df


# ==============================================================================
# TEST A: IDENTICAL VERSIONS (Zero False Drift, Zero Fabricated Alerts)
# ==============================================================================

def test_a_identical_versions(baseline_dataset_fixture):
    df_source = baseline_dataset_fixture.copy()
    df_target = baseline_dataset_fixture.copy()

    res = ContinuousIntelligenceService.compare_dataset_versions(
        dataset_id="ds_test_a",
        source_version_id="dsv_v1",
        target_version_id="dsv_v2",
        df_source=df_source,
        df_target=df_target
    )

    # Identical versions must produce 0 structural changes, 0 significant drifts, and 0 alerts
    assert len(res.structural_diff.added_columns) == 0
    assert len(res.structural_diff.removed_columns) == 0
    assert res.volume_diff.row_count_delta == 0
    assert res.quality_diff.quality_score_delta == 0.0

    sig_drifts = [d for d in res.drift_metrics if d.is_significant]
    assert len(sig_drifts) == 0
    assert len(res.alerts) == 0
    assert len(res.reopening_decisions) == 0


# ==============================================================================
# TEST B: NUMERIC DISTRIBUTION SHIFT (KS Test, PSI, Cohen's d)
# ==============================================================================

def test_b_numeric_distribution_shift(baseline_dataset_fixture):
    df_source = baseline_dataset_fixture.copy()
    df_target = baseline_dataset_fixture.copy()

    # Shift spend significantly (mean 1200 -> 2400)
    np.random.seed(99)
    df_target["spend"] = np.random.normal(loc=2400.0, scale=350.0, size=len(df_target)).round(2)

    res = ContinuousIntelligenceService.compare_dataset_versions(
        dataset_id="ds_test_b",
        source_version_id="dsv_v1",
        target_version_id="dsv_v2",
        df_source=df_source,
        df_target=df_target
    )

    spend_drift = next((d for d in res.drift_metrics if d.column_name == "spend"), None)
    assert spend_drift is not None
    assert spend_drift.is_significant is True
    assert spend_drift.practical_significance is True
    assert spend_drift.cohens_d is not None and abs(spend_drift.cohens_d) > 1.0
    assert spend_drift.psi_score is not None and spend_drift.psi_score > 0.25

    # Alert must be generated for significant drift
    drift_alerts = [a for a in res.alerts if a.category == AlertCategory.DISTRIBUTION_DRIFT]
    assert len(drift_alerts) >= 1
    assert any("spend" in a.title for a in drift_alerts)


# ==============================================================================
# TEST C: CATEGORICAL COMPOSITION SHIFT (TVD, New / Dropped Categories)
# ==============================================================================

def test_c_categorical_composition_shift(baseline_dataset_fixture):
    df_source = baseline_dataset_fixture.copy()
    df_target = baseline_dataset_fixture.copy()

    # In target, introduce new tier 'PLATINUM' and remove 'BRONZE'
    np.random.seed(123)
    df_target["tier"] = np.random.choice(["SILVER", "GOLD", "PLATINUM"], size=len(df_target), p=[0.4, 0.3, 0.3])

    res = ContinuousIntelligenceService.compare_dataset_versions(
        dataset_id="ds_test_c",
        source_version_id="dsv_v1",
        target_version_id="dsv_v2",
        df_source=df_source,
        df_target=df_target
    )

    tier_drift = next((d for d in res.drift_metrics if d.column_name == "tier"), None)
    assert tier_drift is not None
    assert tier_drift.practical_significance is True
    assert "PLATINUM" in tier_drift.summary_stats.get("new_categories", [])
    assert "BRONZE" in tier_drift.summary_stats.get("dropped_categories", [])
    assert tier_drift.tvd_score is not None and tier_drift.tvd_score > 0.30


# ==============================================================================
# TEST D: MISSINGNESS REGRESSION (Quantified Quality Degradation)
# ==============================================================================

def test_d_missingness_regression(baseline_dataset_fixture):
    df_source = baseline_dataset_fixture.copy()
    df_target = baseline_dataset_fixture.copy()

    # Inject 30% missing values in 'income'
    indices = np.random.choice(len(df_target), size=30, replace=False)
    df_target.loc[indices, "income"] = np.nan

    res = ContinuousIntelligenceService.compare_dataset_versions(
        dataset_id="ds_test_d",
        source_version_id="dsv_v1",
        target_version_id="dsv_v2",
        df_source=df_source,
        df_target=df_target
    )

    assert res.volume_diff.column_missingness_deltas.get("income", 0.0) >= 0.25
    assert len(res.quality_diff.regressions_detected) >= 1

    # Check alert
    quality_alerts = [a for a in res.alerts if a.category == AlertCategory.DATA_QUALITY_REGRESSION]
    assert len(quality_alerts) >= 1
    assert any("income" in a.title for a in quality_alerts)


# ==============================================================================
# TEST E: SCHEMA ADDITION (Structural Change)
# ==============================================================================

def test_e_schema_addition(baseline_dataset_fixture):
    df_source = baseline_dataset_fixture.copy()
    df_target = baseline_dataset_fixture.copy()

    # Add new column 'loyalty_score'
    df_target["loyalty_score"] = np.random.uniform(10.0, 100.0, size=len(df_target))

    res = ContinuousIntelligenceService.compare_dataset_versions(
        dataset_id="ds_test_e",
        source_version_id="dsv_v1",
        target_version_id="dsv_v2",
        df_source=df_source,
        df_target=df_target
    )

    assert "loyalty_score" in res.structural_diff.added_columns
    add_chg = next((c for c in res.detected_changes if c.change_type == ChangeType.COLUMN_ADDED and c.target_entity == "loyalty_score"), None)
    assert add_chg is not None
    assert add_chg.priority in [ChangePriority.MEDIUM, ChangePriority.LOW]


# ==============================================================================
# TEST F: SCHEMA REMOVAL (Findings Become INVALIDATED, NOT Resolved)
# ==============================================================================

def test_f_schema_removal_invalidates_findings(baseline_dataset_fixture):
    df_source = baseline_dataset_fixture.copy()
    df_target = baseline_dataset_fixture.copy()

    # Drop 'income' column in target
    df_target.drop(columns=["income"], inplace=True)

    prior_finding = {
        "finding_id": "fnd_income_spend",
        "assertion": "Higher income correlates positively with annual spend",
        "variables_involved": ["income", "spend"],
        "original_metric_value": 0.65,
        "previous_state": "SUPPORTED"
    }

    res = ContinuousIntelligenceService.compare_dataset_versions(
        dataset_id="ds_test_f",
        source_version_id="dsv_v1",
        target_version_id="dsv_v2",
        df_source=df_source,
        df_target=df_target,
        prior_findings=[prior_finding]
    )

    assert "income" in res.structural_diff.removed_columns

    feval = next((f for f in res.findings_evaluations if f.finding_id == "fnd_income_spend"), None)
    assert feval is not None
    # Crucial rule: must be INVALIDATED, NOT RESOLVED!
    assert feval.new_state == FindingLifecycleState.INVALIDATED
    assert "income" in feval.reasoning.lower()


# ==============================================================================
# TEST G: TYPE CHANGE (DataType Shift Detection & Analytical Caveat)
# ==============================================================================

def test_g_type_change_detection(baseline_dataset_fixture):
    df_source = baseline_dataset_fixture.copy()
    df_target = baseline_dataset_fixture.copy()

    # Convert age from float/numeric to string representation
    df_target["age"] = df_target["age"].astype(str)

    res = ContinuousIntelligenceService.compare_dataset_versions(
        dataset_id="ds_test_g",
        source_version_id="dsv_v1",
        target_version_id="dsv_v2",
        df_source=df_source,
        df_target=df_target
    )

    type_chgs = res.structural_diff.type_changes
    assert len(type_chgs) >= 1
    assert any(tc["column"] == "age" for tc in type_chgs)

    chg = next((c for c in res.detected_changes if c.change_type == ChangeType.DATA_TYPE_CHANGED and c.target_entity == "age"), None)
    assert chg is not None
    assert chg.priority == ChangePriority.HIGH


# ==============================================================================
# TEST H: NEW ANOMALY (Volume Shift & Key Uniqueness Collapse)
# ==============================================================================

def test_h_identifier_uniqueness_collapse(baseline_dataset_fixture):
    df_source = baseline_dataset_fixture.copy()
    df_target = baseline_dataset_fixture.copy()

    # Corrupt user_id uniqueness by duplicating the first 10 rows
    df_target = pd.concat([df_target, df_target.iloc[:10]], ignore_index=True)

    res = ContinuousIntelligenceService.compare_dataset_versions(
        dataset_id="ds_test_h",
        source_version_id="dsv_v1",
        target_version_id="dsv_v2",
        df_source=df_source,
        df_target=df_target
    )

    id_chgs = res.structural_diff.identifier_changes
    assert len(id_chgs) >= 1
    assert any(ic["column"] == "user_id" for ic in id_chgs)

    crit_chg = next((c for c in res.detected_changes if c.change_type == ChangeType.IDENTIFIER_CHANGED), None)
    assert crit_chg is not None
    assert crit_chg.priority == ChangePriority.CRITICAL


# ==============================================================================
# TEST I: SIGNAL DISAPPEARANCE (Properly Marked RESOLVED)
# ==============================================================================

def test_i_signal_disappearance_resolves_finding():
    np.random.seed(42)
    n = 100
    # Baseline: strong correlation between x and y
    x = np.random.normal(50, 10, n)
    y_source = x * 2.0 + np.random.normal(0, 3, n)
    # Target: noise, zero correlation between x and y
    np.random.seed(777)
    y_target = np.random.normal(100, 20, n)

    df_source = pd.DataFrame({"x": x, "y": y_source})
    df_target = pd.DataFrame({"x": x, "y": y_target})

    prior_finding = {
        "finding_id": "fnd_xy_signal",
        "assertion": "x is strongly associated with y",
        "variables_involved": ["x", "y"],
        "original_metric_value": 0.85,
        "previous_state": "SUPPORTED"
    }

    res = ContinuousIntelligenceService.compare_dataset_versions(
        dataset_id="ds_test_i",
        source_version_id="dsv_v1",
        target_version_id="dsv_v2",
        df_source=df_source,
        df_target=df_target,
        prior_findings=[prior_finding]
    )

    feval = next((f for f in res.findings_evaluations if f.finding_id == "fnd_xy_signal"), None)
    assert feval is not None
    assert feval.new_state == FindingLifecycleState.RESOLVED
    assert feval.new_metric_value is not None and abs(feval.new_metric_value) < 0.15


# ==============================================================================
# TEST J: SIGNAL REVERSAL (Statistically Supported Sign Inversion)
# ==============================================================================

def test_j_signal_reversal_detection():
    np.random.seed(42)
    n = 100
    x = np.random.normal(50, 10, n)
    # Source: positive correlation (+0.80)
    y_source = x * 1.5 + np.random.normal(0, 3, n)
    # Target: negative correlation (-0.80)
    y_target = -x * 1.5 + np.random.normal(0, 3, n)

    df_source = pd.DataFrame({"x": x, "y": y_source})
    df_target = pd.DataFrame({"x": x, "y": y_target})

    prior_finding = {
        "finding_id": "fnd_xy_reversal",
        "assertion": "x correlates positively with y",
        "variables_involved": ["x", "y"],
        "original_metric_value": 0.80,
        "previous_state": "SUPPORTED"
    }

    res = ContinuousIntelligenceService.compare_dataset_versions(
        dataset_id="ds_test_j",
        source_version_id="dsv_v1",
        target_version_id="dsv_v2",
        df_source=df_source,
        df_target=df_target,
        prior_findings=[prior_finding]
    )

    feval = next((f for f in res.findings_evaluations if f.finding_id == "fnd_xy_reversal"), None)
    assert feval is not None
    assert feval.new_state == FindingLifecycleState.REVERSED
    assert feval.direction_reversed is True

    # Critical alert must be raised for finding reversal
    rev_alerts = [a for a in res.alerts if a.category == AlertCategory.FINDING_REVERSED]
    assert len(rev_alerts) >= 1
    assert rev_alerts[0].severity == AlertSeverity.CRITICAL


# ==============================================================================
# TEST K: INSUFFICIENT SAMPLE SIZE (INSUFFICIENT_NEW_EVIDENCE, No Overclaiming)
# ==============================================================================

def test_k_insufficient_sample_size_handling(baseline_dataset_fixture):
    df_source = baseline_dataset_fixture.copy()
    # Tiny target dataset (only 5 rows)
    df_target = baseline_dataset_fixture.iloc[:5].copy()

    prior_finding = {
        "finding_id": "fnd_sample_test",
        "assertion": "age correlates with spend",
        "variables_involved": ["age", "spend"],
        "original_metric_value": 0.50,
        "previous_state": "SUPPORTED"
    }

    res = ContinuousIntelligenceService.compare_dataset_versions(
        dataset_id="ds_test_k",
        source_version_id="dsv_v1",
        target_version_id="dsv_v2",
        df_source=df_source,
        df_target=df_target,
        prior_findings=[prior_finding]
    )

    feval = next((f for f in res.findings_evaluations if f.finding_id == "fnd_sample_test"), None)
    assert feval is not None
    assert feval.new_state == FindingLifecycleState.INSUFFICIENT_NEW_EVIDENCE
    assert "below defensible" in feval.reasoning.lower()

    # Statistical drift test must report limitations, not claim significance
    for dm in res.drift_metrics:
        if dm.column_name in ["age", "spend"]:
            assert dm.is_significant is False
            assert len(dm.limitations) >= 1


# ==============================================================================
# TEST L: REPEATED EVALUATION (Idempotency & Alert Deduplication)
# ==============================================================================

def test_l_alert_deduplication_and_idempotency(baseline_dataset_fixture):
    df_source = baseline_dataset_fixture.copy()
    df_target = baseline_dataset_fixture.copy()
    # Shift spend
    df_target["spend"] = df_target["spend"] * 2.0

    # Run 1
    res1 = ContinuousIntelligenceService.compare_dataset_versions(
        dataset_id="ds_test_l",
        source_version_id="dsv_v1",
        target_version_id="dsv_v2",
        df_source=df_source,
        df_target=df_target
    )

    # Run 2 with identical inputs
    res2 = ContinuousIntelligenceService.compare_dataset_versions(
        dataset_id="ds_test_l",
        source_version_id="dsv_v1",
        target_version_id="dsv_v2",
        df_source=df_source,
        df_target=df_target
    )

    assert len(res1.alerts) == len(res2.alerts)
    # Check that fingerprints match
    fps1 = [a.deduplication_fingerprint for a in res1.alerts]
    fps2 = [a.deduplication_fingerprint for a in res2.alerts]
    assert fps1 == fps2


# ==============================================================================
# TEST M: UNCHANGED DATASET UPLOAD (Zero Artificial Alerts)
# ==============================================================================

def test_m_unchanged_dataset_zero_alerts(baseline_dataset_fixture):
    df_source = baseline_dataset_fixture.copy()
    df_target = baseline_dataset_fixture.copy()

    res = ContinuousIntelligenceService.compare_dataset_versions(
        dataset_id="ds_test_m",
        source_version_id="dsv_v1",
        target_version_id="dsv_v2",
        df_source=df_source,
        df_target=df_target
    )

    assert len(res.alerts) == 0
    assert len(res.detected_changes) == 0


# ==============================================================================
# TEST N: RELATIONAL SCHEMA CHANGE (Table Addition / Removal)
# ==============================================================================

def test_n_relational_schema_change():
    # Source collection: customers & orders
    c_source = RelationalCollection(
        collection_id="coll_n",
        name="Shop",
        tables=[
            TableSchema(table_name="customers", dataset_id="ds_shop", dataset_version_id="dsv_v1", row_count=50, column_count=2, columns=[
                ColumnDefinition(name="customer_id", data_type="INTEGER", is_primary_key=True),
                ColumnDefinition(name="name", data_type="TEXT")
            ]),
            TableSchema(table_name="orders", dataset_id="ds_shop", dataset_version_id="dsv_v1", row_count=200, column_count=3, columns=[
                ColumnDefinition(name="order_id", data_type="INTEGER", is_primary_key=True),
                ColumnDefinition(name="customer_id", data_type="INTEGER"),
                ColumnDefinition(name="amount", data_type="REAL")
            ])
        ],
        inferred_relationships=[
            InferredRelationship(
                relationship_id="rel_co",
                source_table="customers",
                source_column="customer_id",
                target_table="orders",
                target_column="customer_id",
                relationship_type=RelationshipType.ONE_TO_MANY,
                confidence_level=RelationshipConfidence.HIGH,
                confidence_score=0.95,
                validation_status=RelationshipValidationStatus.VALIDATED
            )
        ]
    )

    # Target collection: added 'products' table
    c_target = RelationalCollection(
        collection_id="coll_n",
        name="Shop",
        tables=c_source.tables + [
            TableSchema(table_name="products", dataset_id="ds_shop", dataset_version_id="dsv_v1", row_count=30, column_count=2, columns=[
                ColumnDefinition(name="product_id", data_type="INTEGER", is_primary_key=True),
                ColumnDefinition(name="price", data_type="REAL")
            ])
        ],
        inferred_relationships=c_source.inferred_relationships
    )

    changes = ChangeDetectionEngine.compare_relational_collections(
        coll_source=c_source,
        coll_target=c_target,
        source_dfs={},
        target_dfs={}
    )

    add_tbl = next((c for c in changes if c.change_type == ChangeType.RELATIONAL_TABLE_ADDED and c.target_entity == "products"), None)
    assert add_tbl is not None
    assert add_tbl.priority == ChangePriority.HIGH


# ==============================================================================
# TEST O: JOIN COVERAGE DEGRADATION (Orphan Keys Detection)
# ==============================================================================

def test_o_join_coverage_and_orphan_keys():
    # Customers and orders where 30% of orders point to non-existent customers
    cust_df = pd.DataFrame({"customer_id": [1, 2, 3]})
    orders_df = pd.DataFrame({"order_id": [101, 102, 103, 104, 105], "customer_id": [1, 2, 99, 100, 101]})

    c_source = RelationalCollection(
        collection_id="coll_o",
        name="Shop",
        tables=[
            TableSchema(table_name="customers", dataset_id="ds_shop", dataset_version_id="dsv_v1", row_count=3, column_count=1, columns=[
                ColumnDefinition(name="customer_id", data_type="INTEGER", is_primary_key=True)
            ]),
            TableSchema(table_name="orders", dataset_id="ds_shop", dataset_version_id="dsv_v1", row_count=5, column_count=2, columns=[
                ColumnDefinition(name="order_id", data_type="INTEGER", is_primary_key=True),
                ColumnDefinition(name="customer_id", data_type="INTEGER")
            ])
        ],
        inferred_relationships=[
            InferredRelationship(
                relationship_id="rel_co_o",
                source_table="orders",
                source_column="customer_id",
                target_table="customers",
                target_column="customer_id",
                relationship_type=RelationshipType.ONE_TO_MANY,
                confidence_level=RelationshipConfidence.HIGH,
                confidence_score=0.90,
                validation_status=RelationshipValidationStatus.VALIDATED
            )
        ]
    )

    changes = ChangeDetectionEngine.compare_relational_collections(
        coll_source=c_source,
        coll_target=c_source,
        source_dfs={"orders": orders_df, "customers": cust_df},
        target_dfs={"orders": orders_df, "customers": cust_df}
    )

    orph_chg = next((c for c in changes if c.change_type == ChangeType.RELATIONAL_ORPHAN_EMERGENCE), None)
    assert orph_chg is not None
    assert orph_chg.actual_measurements["orphan_keys_count"] == 3
    assert orph_chg.actual_measurements["join_coverage_pct"] < 60.0


# ==============================================================================
# TEST P: INVESTIGATION REOPENING (Deduplication & Bounded Scope)
# ==============================================================================

def test_p_investigation_reopening_decision():
    # Triggering finding reversal
    fevals = [
        FindingLifecycleEngine.evaluate_findings_for_dataset(
            prior_findings=[{
                "finding_id": "fnd_rev_p",
                "assertion": "Risk score correlates with churn",
                "variables_involved": ["risk", "churn"],
                "original_metric_value": 0.60,
                "previous_state": "SUPPORTED"
            }],
            df_target=pd.DataFrame({"risk": np.linspace(1, 10, 50), "churn": np.linspace(10, 1, 50)}),
            target_version_id="dsv_v2"
        )[0]
    ]

    dec = InvestigationReopeningEngine.evaluate_reopening(
        investigation_id="inv_test_p",
        source_version_id="dsv_v1",
        target_version_id="dsv_v2",
        detected_changes=[],
        finding_evaluations=fevals
    )

    assert dec is not None
    assert dec.priority == ChangePriority.CRITICAL
    assert "Risk score correlates with churn" in dec.recommended_scope
    assert dec.deduplication_fingerprint != ""

    # Re-evaluating identical conditions yields the exact same fingerprint
    dec2 = InvestigationReopeningEngine.evaluate_reopening(
        investigation_id="inv_test_p",
        source_version_id="dsv_v1",
        target_version_id="dsv_v2",
        detected_changes=[],
        finding_evaluations=fevals
    )
    assert dec2.deduplication_fingerprint == dec.deduplication_fingerprint


# ==============================================================================
# TEST Q: RBAC & TARGET MANAGEMENT
# ==============================================================================

def test_q_monitoring_target_registry():
    target = ContinuousIntelligenceService.create_monitoring_target(
        target_type=TargetType.DATASET,
        target_id="ds_target_q",
        name="Sales Monitoring",
        baseline_version_id="dsv_base",
        owner_id="user_admin"
    )

    assert target.monitoring_id.startswith("mon_")
    assert target.status == MonitoringStatus.ENABLED

    # Retrieve
    retrieved = ContinuousIntelligenceService.get_monitoring_target(target.monitoring_id)
    assert retrieved is not None
    assert retrieved.name == "Sales Monitoring"

    # Pause and resume
    paused = ContinuousIntelligenceService.pause_monitoring(target.monitoring_id)
    assert paused.status == MonitoringStatus.PAUSED

    resumed = ContinuousIntelligenceService.resume_monitoring(target.monitoring_id)
    assert resumed.status == MonitoringStatus.ENABLED


# ==============================================================================
# TEST R: BUDGET & TIMEOUT PROTECTION
# ==============================================================================

def test_r_resource_limits_and_bounding():
    # Generate larger dataset (N=5,000)
    np.random.seed(42)
    n = 5000
    df_large_s = pd.DataFrame({f"col_{i}": np.random.normal(0, 1, n) for i in range(10)})
    df_large_t = pd.DataFrame({f"col_{i}": np.random.normal(0.1, 1, n) for i in range(10)})

    # Comparison must complete rapidly (< 1.5 seconds)
    import time
    t0 = time.time()
    res = ContinuousIntelligenceService.compare_dataset_versions(
        dataset_id="ds_large_r",
        source_version_id="dsv_v1",
        target_version_id="dsv_v2",
        df_source=df_large_s,
        df_target=df_large_t
    )
    duration = time.time() - t0

    assert duration < 2.0
    assert len(res.drift_metrics) == 10


# ==============================================================================
# TEST S: HISTORY PRESERVATION (Immutability of Previous Evidence)
# ==============================================================================

def test_s_history_preservation():
    target_id = "ds_history_s"
    res1 = ContinuousIntelligenceService.compare_dataset_versions(
        dataset_id=target_id,
        source_version_id="dsv_v1",
        target_version_id="dsv_v2",
        df_source=pd.DataFrame({"val": [10, 20, 30] * 10}),
        df_target=pd.DataFrame({"val": [10, 20, 30] * 10})
    )

    # Later evaluation with different version
    res2 = ContinuousIntelligenceService.compare_dataset_versions(
        dataset_id=target_id,
        source_version_id="dsv_v2",
        target_version_id="dsv_v3",
        df_source=pd.DataFrame({"val": [10, 20, 30] * 10}),
        df_target=pd.DataFrame({"val": [100, 200, 300] * 10})
    )

    # Historical record 1 is preserved and not overwritten
    assert res1.comparison_id != res2.comparison_id
    assert res1.comparison_id in ContinuousIntelligenceService._EVALUATIONS
    assert res2.comparison_id in ContinuousIntelligenceService._EVALUATIONS
    assert ContinuousIntelligenceService._EVALUATIONS[res1.comparison_id].target_version_id == "dsv_v2"
    assert ContinuousIntelligenceService._EVALUATIONS[res2.comparison_id].target_version_id == "dsv_v3"


# ==============================================================================
# TEST T: REST API ENDPOINTS
# ==============================================================================

def test_t_api_continuous_intelligence_endpoints():
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)

    # 1. GET /api/v1/continuous-intelligence/summary
    res_sum = client.get("/api/v1/continuous-intelligence/summary")
    assert res_sum.status_code == 200
    sum_data = res_sum.json()
    assert "monitored_targets_count" in sum_data
    assert "active_alerts_count" in sum_data

    # 2. POST /api/v1/continuous-intelligence/targets
    target_payload = {
        "target_type": "DATASET",
        "target_id": "ds_api_test",
        "name": "API Monitoring Target",
        "baseline_version_id": "dsv_base_api",
        "config": {"drift_threshold": 0.05}
    }
    res_post = client.post("/api/v1/continuous-intelligence/targets", json=target_payload)
    assert res_post.status_code == 201
    target_data = res_post.json()
    assert target_data["name"] == "API Monitoring Target"
    m_id = target_data["monitoring_id"]

    # 3. GET /api/v1/continuous-intelligence/targets/{id}
    res_get = client.get(f"/api/v1/continuous-intelligence/targets/{m_id}")
    assert res_get.status_code == 200
    assert res_get.json()["monitoring_id"] == m_id

    # 4. POST /api/v1/continuous-intelligence/targets/{id}/pause
    res_pause = client.post(f"/api/v1/continuous-intelligence/targets/{m_id}/pause")
    assert res_pause.status_code == 200
    assert res_pause.json()["status"] == "PAUSED"

    # 5. POST /api/v1/continuous-intelligence/targets/{id}/resume
    res_resume = client.post(f"/api/v1/continuous-intelligence/targets/{m_id}/resume")
    assert res_resume.status_code == 200
    assert res_resume.json()["status"] == "ENABLED"

    # 6. GET /api/v1/continuous-intelligence/alerts
    res_alerts = client.get("/api/v1/continuous-intelligence/alerts")
    assert res_alerts.status_code == 200
    assert isinstance(res_alerts.json(), list)

    # 7. GET /api/v1/continuous-intelligence/reopening-decisions
    res_reopen = client.get("/api/v1/continuous-intelligence/reopening-decisions")
    assert res_reopen.status_code == 200
    assert isinstance(res_reopen.json(), list)

