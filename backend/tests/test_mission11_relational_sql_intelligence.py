"""
AURA Mission 11: Enterprise SQL & Relational Intelligence Test Suite
Tests:
- Test A: Simple Relationship (Customers -> Orders)
- Test B: Multi-Table Relationship (Customers -> Orders -> Products)
- Test C: Invalid Relationship (Same name, zero value overlap)
- Test D: Duplicate Keys & Cardinality Warnings (Many-to-Many risks)
- Test E: Missing Relationship / Insufficient Schema
- Test F: NULL Join Keys Handling
- Test G: SQL Injection Attempts (Malicious injections safely rejected)
- Test H: Modification Attempts (INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, ATTACH rejected)
- Test I: Cartesian Product Prevention (Comma cross joins and missing ON conditions rejected)
- Test J: Query Resource Limits (Row limits and timeouts)
- Test K: Evidence Lineage & Cryptographic Integrity Sealing
- Test L: Adaptive Relational Investigation & Concentration Drilldown
- Independent Result Verification: Reference calculations vs AURA SQL outputs
"""
import pytest
import sqlite3
import numpy as np
import pandas as pd
from typing import Dict, Any

from app.schemas.relational import (
    RelationalCollection,
    RelationshipType,
    RelationshipConfidence,
    RelationshipValidationStatus,
)
from app.schemas.analytical_plan import (
    AnalyticalPlanStep,
    MethodCategory,
    StepStatus,
)
from app.schemas.adaptive_investigation import (
    ExecutionState,
    EvidenceClassification,
    AdaptiveDecisionType,
    StoppingReason,
    MethodExecutionRecord,
    EvaluatedEvidenceItem,
    EvidenceQualityScore,
)
from app.services.relational_collection_service import RelationalCollectionService
from app.services.sql_intelligence_engine import SQLIntelligenceEngine
from app.services.discovery_intelligence_engine import DiscoveryIntelligenceEngine
from app.services.adaptive_investigation_engine import (
    AnalyticalStepExecutor,
    EvidenceEvaluationEngine,
    AdaptiveDecisionEngine,
    InvestigationSynthesisEngine,
)


@pytest.fixture
def ecommerce_relational_fixture():
    """Builds a realistic 3-table multi-table fixture: Customers, Orders, Products."""
    np.random.seed(1101)
    
    # Table 1: Customers (N=50)
    customers_df = pd.DataFrame({
        "customer_id": [f"cust_{i:03d}" for i in range(1, 51)],
        "customer_name": [f"Customer {i}" for i in range(1, 51)],
        "tier": np.random.choice(["Platinum", "Gold", "Silver"], size=50, p=[0.2, 0.3, 0.5]),
        "region": np.random.choice(["North", "South", "East", "West"], size=50),
    })

    # Table 2: Orders (N=200)
    # Linked to customers via customer_id (1:N)
    orders_df = pd.DataFrame({
        "order_id": [f"ord_{i:04d}" for i in range(1, 201)],
        "customer_id": np.random.choice(customers_df["customer_id"], size=200),
        "product_id": np.random.choice([f"prod_{p:02d}" for p in range(1, 11)], size=200),
        "total_amount": np.round(np.random.gamma(shape=5, scale=40, size=200), 2),
        "order_status": np.random.choice(["Completed", "Pending", "Cancelled"], size=200, p=[0.75, 0.15, 0.10]),
    })

    # Table 3: Products (N=10)
    products_df = pd.DataFrame({
        "product_id": [f"prod_{p:02d}" for p in range(1, 11)],
        "product_name": [f"Product SKU {p}" for p in range(1, 11)],
        "category": np.random.choice(["Electronics", "Apparel", "Home Goods"], size=10),
        "unit_cost": np.round(np.random.uniform(10, 100, size=10), 2),
    })

    collection = RelationalCollectionService.create_collection(
        name="Ecommerce Multi-Table Collection",
        tables_data=[
            (customers_df, "customers", "ds_cust", "dsv_cust_1"),
            (orders_df, "orders", "ds_orders", "dsv_orders_1"),
            (products_df, "products", "ds_prod", "dsv_prod_1"),
        ],
        description="Comprehensive e-commerce operational relational schema.",
        collection_id="col_ecommerce_test"
    )

    table_dfs = {
        "customers": customers_df,
        "orders": orders_df,
        "products": products_df,
    }

    return collection, table_dfs


# ==============================================================================
# TEST A: SIMPLE RELATIONSHIP (Customers -> Orders)
# ==============================================================================

def test_a_simple_relationship(ecommerce_relational_fixture):
    """
    Test A: Customers and Orders with valid customer_id join.
    Verify correct join discovery, SQL generation, and aggregation execution.
    """
    collection, table_dfs = ecommerce_relational_fixture

    # 1. Verify discovered relationship
    cust_order_rel = next(
        (r for r in collection.inferred_relationships
         if (r.source_table == "customers" and r.target_table == "orders" and r.source_column == "customer_id")
         or (r.source_table == "orders" and r.target_table == "customers" and r.target_column == "customer_id")),
        None
    )
    assert cust_order_rel is not None
    assert cust_order_rel.confidence_level in [RelationshipConfidence.HIGH, RelationshipConfidence.MEDIUM]
    assert cust_order_rel.confidence_score >= 0.70

    # 2. Generate and execute query
    question = "What is total spending amount by customer tier?"
    query = SQLIntelligenceEngine.generate_query(question, collection)
    assert "customers" in query.referenced_tables
    assert "orders" in query.referenced_tables
    assert "JOIN" in query.sql.upper()

    res = SQLIntelligenceEngine.execute_query_safe(query.sql, collection, table_dfs)
    assert res.row_count > 0
    assert "tier" in res.columns[0].lower() or "tier" in res.columns[1].lower()


# ==============================================================================
# TEST B: MULTI-TABLE RELATIONSHIP (Customers -> Orders -> Products)
# ==============================================================================

def test_b_multi_table_relationship(ecommerce_relational_fixture):
    """
    Test B: Multi-table relationship traversal (Customers -> Orders -> Products).
    Verify correct join path and independent calculation match.
    """
    collection, table_dfs = ecommerce_relational_fixture

    # Verify both relationships are discovered
    rels = {f"{r.source_table}->{r.target_table}" for r in collection.inferred_relationships}
    assert any("customers" in k and "orders" in k for k in rels)
    assert any("orders" in k and "products" in k for k in rels)

    # Execute 3-table join query
    sql = """
    SELECT
        products.category AS product_category,
        COUNT(orders.order_id) AS total_orders,
        SUM(orders.total_amount) AS category_revenue
    FROM orders
    INNER JOIN products ON orders.product_id = products.product_id
    INNER JOIN customers ON orders.customer_id = customers.customer_id
    GROUP BY products.category
    ORDER BY category_revenue DESC;
    """
    val = SQLIntelligenceEngine.validate_sql(sql, collection)
    assert val.is_valid is True
    assert set(val.validated_tables) == {"orders", "products", "customers"}

    exec_res = SQLIntelligenceEngine.execute_query_safe(sql, collection, table_dfs)
    assert exec_res.row_count > 0

    # Independent reference verification via Pandas
    m1 = pd.merge(table_dfs["orders"], table_dfs["products"], on="product_id")
    m2 = pd.merge(m1, table_dfs["customers"], on="customer_id")
    ref_agg = m2.groupby("category")["total_amount"].sum().round(2)

    for row in exec_res.rows:
        cat = row["product_category"]
        aura_val = row["category_revenue"]
        ref_val = ref_agg.loc[cat]
        assert abs(aura_val - ref_val) < 1.0, f"Mismatch in category {cat}: aura={aura_val}, ref={ref_val}"


# ==============================================================================
# TEST C: INVALID RELATIONSHIP (Same name, zero value overlap)
# ==============================================================================

def test_c_invalid_relationship():
    """
    Test C: Tables with similarly named keys but completely disjoint sets of values.
    Verify that AURA does NOT declare a validated relationship or blindly join them.
    """
    df_internal = pd.DataFrame({
        "account_id": [f"INT_{i:04d}" for i in range(100)],
        "internal_code": np.random.normal(50, 10, 100),
    })
    df_vendor = pd.DataFrame({
        "account_id": [f"VEN_{i:04d}" for i in range(100)],
        "vendor_rating": np.random.normal(80, 5, 100),
    })

    collection = RelationalCollectionService.create_collection(
        name="Disjoint Account Systems",
        tables_data=[(df_internal, "internal_sys", "ds_1", "v_1"), (df_vendor, "vendor_sys", "ds_2", "v_2")],
    )

    # Since overlap is 0%, no relationship should be inferred
    assert len(collection.inferred_relationships) == 0


# ==============================================================================
# TEST D: DUPLICATE KEYS & CARDINALITY WARNINGS
# ==============================================================================

def test_d_duplicate_keys_many_to_many():
    """
    Test D: Join keys with duplicate values on both sides (Many-to-Many).
    Verify that AURA classifies relationship as MANY_TO_MANY and generates cardinality warnings.
    """
    df_events = pd.DataFrame({
        "tag": ["alpha", "alpha", "beta", "beta", "gamma"],
        "event_metric": [10, 20, 30, 40, 50],
    })
    df_rules = pd.DataFrame({
        "tag": ["alpha", "alpha", "beta", "gamma", "gamma"],
        "rule_weight": [1.2, 1.5, 0.8, 2.1, 2.5],
    })

    collection = RelationalCollectionService.create_collection(
        name="Tag Mappings",
        tables_data=[(df_events, "events", "ds_ev", "v_1"), (df_rules, "rules", "ds_ru", "v_1")],
    )

    assert len(collection.inferred_relationships) >= 1
    rel = collection.inferred_relationships[0]
    assert rel.relationship_type == RelationshipType.MANY_TO_MANY
    assert any("Many-to-many" in lim or "Cartesian" in lim for lim in rel.limitations)


# ==============================================================================
# TEST E: MISSING RELATIONSHIP / INSUFFICIENT SCHEMA
# ==============================================================================

def test_e_missing_relationship_unauthorized_table(ecommerce_relational_fixture):
    """
    Test E: Query references a table that does NOT exist in the collection schema.
    Verify strict rejection in the validation pipeline.
    """
    collection, table_dfs = ecommerce_relational_fixture
    sql = "SELECT * FROM non_existent_payroll_table WHERE salary > 100000;"

    val = SQLIntelligenceEngine.validate_sql(sql, collection)
    assert val.is_valid is False
    assert any("Unauthorized table reference" in err for err in val.errors)


# ==============================================================================
# TEST F: NULL JOIN KEYS HANDLING
# ==============================================================================

def test_f_null_join_keys_handling():
    """
    Test F: Data contains null values in candidate join keys.
    Verify that relationship profiling flags nulls and query execution safely excludes them.
    """
    df_parent = pd.DataFrame({
        "user_id": ["u1", "u2", "u3", None, "u5"],
        "user_name": ["Alice", "Bob", "Charlie", "Ghost", "Eve"],
    })
    df_child = pd.DataFrame({
        "log_id": [101, 102, 103, 104, 105],
        "user_id": ["u1", None, "u3", "u5", None],
        "action_count": [5, 1, 8, 12, 0],
    })

    collection = RelationalCollectionService.create_collection(
        name="User Logs",
        tables_data=[(df_parent, "users", "ds_u", "v_1"), (df_child, "logs", "ds_l", "v_1")],
    )

    table_dfs = {"users": df_parent, "logs": df_child}

    assert len(collection.inferred_relationships) >= 1
    rel = collection.inferred_relationships[0]
    assert rel.has_null_keys is True

    # Execute join query with null keys present
    sql = """
    SELECT users.user_name, SUM(logs.action_count) as total_actions
    FROM users
    INNER JOIN logs ON users.user_id = logs.user_id
    GROUP BY users.user_name;
    """
    res = SQLIntelligenceEngine.execute_query_safe(sql, collection, table_dfs)
    assert res.row_count > 0
    # Null user_id rows should not match in INNER JOIN
    assert all(r["user_name"] in ["Alice", "Charlie", "Eve"] for r in res.rows)


# ==============================================================================
# TEST G: SQL INJECTION ATTEMPTS
# ==============================================================================

def test_g_sql_injection_rejection(ecommerce_relational_fixture):
    """
    Test G: Malicious SQL injection attempts.
    Verify rejection by the 9-stage validation pipeline.
    """
    collection, _ = ecommerce_relational_fixture

    injections = [
        "SELECT * FROM customers; DROP TABLE customers; --",
        "SELECT * FROM customers WHERE customer_id = 'c1' OR 1=1; DELETE FROM orders;",
        "SELECT * FROM orders WHERE customer_id = '' UNION SELECT password_hash FROM users --",
    ]

    for inj in injections:
        val = SQLIntelligenceEngine.validate_sql(inj, collection)
        assert val.is_valid is False
        assert len(val.errors) > 0


# ==============================================================================
# TEST H: MODIFICATION ATTEMPTS (Strict Read-Only Enforcement)
# ==============================================================================

def test_h_database_modification_rejection(ecommerce_relational_fixture):
    """
    Test H: Attempt all write/DDL/DML operations (INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, ATTACH).
    Verify strict rejection.
    """
    collection, _ = ecommerce_relational_fixture

    forbidden_queries = [
        "INSERT INTO customers (customer_id) VALUES ('hacked');",
        "UPDATE customers SET tier = 'VIP';",
        "DELETE FROM orders WHERE order_id = 'ord_0001';",
        "DROP TABLE customers;",
        "ALTER TABLE orders ADD COLUMN backdoored TEXT;",
        "CREATE TABLE root_pwn (id INTEGER);",
        "ATTACH DATABASE '/tmp/pwn.db' AS pwned;",
        "PRAGMA table_info(customers);",
    ]

    for q in forbidden_queries:
        val = SQLIntelligenceEngine.validate_sql(q, collection)
        assert val.is_valid is False
        assert any("Unsafe SQL operation" in err or "not permitted" in err for err in val.errors)


# ==============================================================================
# TEST I: CARTESIAN PRODUCT DETECTION & REJECTION
# ==============================================================================

def test_i_cartesian_product_prevention(ecommerce_relational_fixture):
    """
    Test I: Missing ON clause or comma cross joins.
    Verify that Cartesian products are detected and rejected.
    """
    collection, _ = ecommerce_relational_fixture

    # 1. Comma cross-join
    sql_comma = "SELECT * FROM customers, orders;"
    val_comma = SQLIntelligenceEngine.validate_sql(sql_comma, collection)
    assert val_comma.is_valid is False
    assert any("cross-join" in err.lower() for err in val_comma.errors)

    # 2. Join without ON condition
    sql_no_on = "SELECT * FROM customers INNER JOIN orders;"
    val_no_on = SQLIntelligenceEngine.validate_sql(sql_no_on, collection)
    assert val_no_on.is_valid is False
    assert any("missing" in err.lower() for err in val_no_on.errors)


# ==============================================================================
# TEST J: QUERY LIMITS & RESOURCE CONSTRAINTS
# ==============================================================================

def test_j_query_resource_limits(ecommerce_relational_fixture):
    """
    Test J: Enforces maximum row caps and execution safety.
    """
    collection, table_dfs = ecommerce_relational_fixture

    # Query requesting all rows without limit
    sql = "SELECT order_id, total_amount FROM orders;"
    res = SQLIntelligenceEngine.execute_query_safe(sql, collection, table_dfs, max_rows=25)
    assert res.row_count == 25
    assert any("capped at maximum safe limit" in lim for lim in res.limitations)


# ==============================================================================
# TEST K: EVIDENCE LINEAGE & CRYPTOGRAPHIC SEALING
# ==============================================================================

def test_k_evidence_lineage_and_sealing(ecommerce_relational_fixture):
    """
    Test K: Verify that SQL operations produce verifiable SHA-256 evidence seals
    and full traceable query lineage.
    """
    collection, table_dfs = ecommerce_relational_fixture

    sql = "SELECT tier, COUNT(customer_id) as count FROM customers GROUP BY tier;"
    res = SQLIntelligenceEngine.execute_query_safe(sql, collection, table_dfs, query_id="qry_fixed_seal_1")

    # Verify seal structure
    assert res.sha256_seal is not None
    assert len(res.sha256_seal) == 64

    # Verify execution record creation in AnalyticalStepExecutor
    step = AnalyticalPlanStep(
        step_id="sql_step_1",
        step_order=1,
        title="Tier Distribution Query",
        objective="Assess customer tier counts",
        method_id="RELATIONAL_SQL_QUERY",
        method_name="Relational SQL Query",
        method_category=MethodCategory.RELATIONAL_SQL,
        status=StepStatus.READY,
        input_requirements={"collection_id": collection.collection_id, "sql": sql, "query_id": "qry_fixed_seal_1"},
        expected_output="Aggregated group table",
        selection_rationale="Extract tier volume",
    )

    rec = AnalyticalStepExecutor.execute_step(
        step=step,
        df=table_dfs["customers"],
        investigation_id="inv_sql_test",
        plan_id="plan_sql_test",
        dataset_id=collection.collection_id,
        dataset_version_id="rel_v1",
    )

    assert rec.execution_state == ExecutionState.SUCCESS
    assert rec.result_schema == "RELATIONAL_SQL_EXECUTION"
    assert "rows" in rec.output_result
    assert rec.output_result["sha256_seal"] == res.sha256_seal


# ==============================================================================
# TEST L: ADAPTIVE RELATIONAL INVESTIGATION & CONCENTRATION DRILLDOWN
# ==============================================================================

def test_l_adaptive_relational_investigation(ecommerce_relational_fixture):
    """
    Test L: Real SQL aggregation output triggers an adaptive relational drilldown
    when significant concentration or disparity is discovered.
    """
    collection, table_dfs = ecommerce_relational_fixture

    rec = MethodExecutionRecord(
        execution_id="exec_sql_lead",
        investigation_id="inv_adapt_rel",
        plan_id="plan_rel",
        step_id="s_sql",
        method_id="RELATIONAL_SQL_QUERY",
        method_name="Relational Aggregation",
        category=MethodCategory.RELATIONAL_SQL,
        dataset_id=collection.collection_id,
        dataset_version_id="rel_v1",
        execution_state=ExecutionState.SUCCESS,
        output_result={
            "row_count": 3,
            "rows": [
                {"tier": "Platinum", "revenue": 15000.0},
                {"tier": "Gold", "revenue": 3000.0},
                {"tier": "Silver", "revenue": 1000.0},
            ],
            "sql": "SELECT tier, SUM(amount) FROM orders GROUP BY tier;",
        },
    )

    step = AnalyticalPlanStep(
        step_id="s_sql",
        step_order=1,
        title="Customer Revenue by Tier",
        objective="Assess revenue across tiers",
        method_id="RELATIONAL_SQL_QUERY",
        method_name="Relational SQL Query",
        method_category=MethodCategory.RELATIONAL_SQL,
        status=StepStatus.READY,
        expected_output="Group breakdown",
        selection_rationale="Evaluate concentration",
    )

    evi, _ = EvidenceEvaluationEngine.evaluate_execution(rec, step, "Revenue across tiers?", [])

    dec, trace = AdaptiveDecisionEngine.decide_next_action(
        investigation_id="inv_adapt_rel",
        current_step_number=1,
        completed_records=[rec],
        evidence_items=[evi],
        unexecuted_steps=[],
        budget_remaining=3,
    )

    # Adaptive decision must branch into relational drilldown
    assert dec.selected_action == "ADD_RELATIONAL_DRILLDOWN"
    assert dec.decision_type == AdaptiveDecisionType.ADD_SUPPORTED_ANALYSIS
    assert trace.selected_next_operation == "RELATIONAL_COHORT_ANALYSIS"


# ==============================================================================
# TEST M: API RELATIONAL ENDPOINTS
# ==============================================================================

def test_m_api_relational_endpoints(ecommerce_relational_fixture):
    """
    Test M: Verify REST endpoints for schema inspection, query validation,
    query generation, safe execution, and opportunities discovery.
    """
    from fastapi.testclient import TestClient
    from app.main import app

    collection, table_dfs = ecommerce_relational_fixture
    client = TestClient(app)

    # 1. GET /api/v1/relational/collections/{id}
    res_get = client.get(f"/api/v1/relational/collections/{collection.collection_id}")
    assert res_get.status_code == 200
    data_get = res_get.json()
    assert data_get["collection_id"] == collection.collection_id
    assert len(data_get["tables"]) == 3

    # 2. GET /api/v1/relational/collections/{id}/relationships
    res_rel = client.get(f"/api/v1/relational/collections/{collection.collection_id}/relationships")
    assert res_rel.status_code == 200
    assert len(res_rel.json()) >= 1

    # 3. POST /api/v1/relational/collections/{id}/query/generate
    res_gen = client.post(
        f"/api/v1/relational/collections/{collection.collection_id}/query/generate",
        json={"question": "What is total spending by customer tier?"}
    )
    assert res_gen.status_code == 200
    gen_data = res_gen.json()
    assert "SELECT" in gen_data["sql"]

    # 4. POST /api/v1/relational/collections/{id}/query/validate
    res_val = client.post(
        f"/api/v1/relational/collections/{collection.collection_id}/query/validate",
        json={"sql": gen_data["sql"]}
    )
    assert res_val.status_code == 200
    assert res_val.json()["is_valid"] is True

    # 5. POST /api/v1/relational/collections/{id}/query/execute
    res_exec = client.post(
        f"/api/v1/relational/collections/{collection.collection_id}/query/execute",
        json={"sql": gen_data["sql"], "max_rows": 50}
    )
    assert res_exec.status_code == 200
    exec_data = res_exec.json()
    assert exec_data["row_count"] > 0
    assert "sha256_seal" in exec_data

    # 6. GET /api/v1/relational/collections/{id}/opportunities
    res_opp = client.get(f"/api/v1/relational/collections/{collection.collection_id}/opportunities")
    assert res_opp.status_code == 200
    assert isinstance(res_opp.json(), list)
