import io
import pytest
import pandas as pd
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import get_db, Base, engine
from app.schemas.chat import ChatIntent
from app.services.email_service import EmailService

client = TestClient(app)

@pytest.fixture(scope="module")
def setup_dataset():
    Base.metadata.create_all(bind=engine)
    db = next(get_db())
    EmailService.clear_captured_emails()

    # Create session
    resp = client.post("/api/v1/sessions")
    assert resp.status_code == 200
    session_id = resp.json()["session_id"]

    # Ingest Dataset with Cost column
    df = pd.DataFrame({
        "TransactionID": [f"TX-{100 + i}" for i in range(20)],
        "Cost": [15.0 * (i + 1) for i in range(20)],  # mean: 157.5, median: 157.5
        "Department": ["Sales" if i % 2 == 0 else "Eng" for i in range(20)]
    })
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    up_resp = client.post(
        f"/api/v1/sessions/{session_id}/datasets/upload",
        files={"file": ("expenses.csv", io.BytesIO(csv_bytes), "text/csv")}
    )
    assert up_resp.status_code == 200
    version_id = up_resp.json()["dataset_version_id"]

    yield {
        "session_id": session_id,
        "version_id": version_id,
        "mean_cost": round(float(df["Cost"].mean()), 4),
        "median_cost": round(float(df["Cost"].median()), 4)
    }
    db.close()


def test_q01_what_is_aura(setup_dataset):
    s_id, v_id = setup_dataset["session_id"], setup_dataset["version_id"]
    resp = client.post(f"/api/v1/sessions/{s_id}/datasets/{v_id}/chat", json={"message": "What is AURA?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == ChatIntent.PLATFORM_KNOWLEDGE.value
    assert data["grounded"] is True
    assert "Decision Intelligence Platform" in data["answer"]
    assert "13 Conceptual Product Stages" in data["answer"]
    assert "Core Operating Principle" in data["answer"]
    assert "EvidenceObjects" in data["answer"]


def test_q02_how_many_runtime_agents(setup_dataset):
    s_id, v_id = setup_dataset["session_id"], setup_dataset["version_id"]
    resp = client.post(f"/api/v1/sessions/{s_id}/datasets/{v_id}/chat", json={"message": "How many runtime agents does AURA have?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == ChatIntent.PLATFORM_KNOWLEDGE.value
    assert data["grounded"] is True
    assert "architecture-neutral foundation" in data["answer"] or "clean reset" in data["answer"]
    assert "deterministic computational capabilities" in data["answer"]
    assert "backend services" in data["answer"]


def test_q03_what_are_the_canonical_agents(setup_dataset):
    s_id, v_id = setup_dataset["session_id"], setup_dataset["version_id"]
    resp = client.post(f"/api/v1/sessions/{s_id}/datasets/{v_id}/chat", json={"message": "What are the agents?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == ChatIntent.PLATFORM_KNOWLEDGE.value
    assert data["grounded"] is True
    # Verify response grounds the clean reset and deterministic capabilities
    assert "architecture-neutral foundation" in data["answer"] or "clean reset" in data["answer"]
    assert "deterministic computational capabilities" in data["answer"]
    # Ensure retired and decommissioned agents are NOT present
    assert "Central Orchestrator Agent" not in data["answer"]
    assert "Reasoning & Decision Agent" not in data["answer"]
    assert "Data Intelligence Agent" not in data["answer"]
    assert "Analysis & Model Intelligence Agent" not in data["answer"]
    assert "Evidence & Outcome Agent" not in data["answer"]
    assert "Fairness" not in data["answer"]
    assert "Stress Testing" not in data["answer"]
    assert "Regulatory Compliance" not in data["answer"]
    assert "Anomaly Detection Agent" not in data["answer"]
    assert "CleaningAgent" not in data["answer"]


def test_q04_what_does_the_analytics_agent_do(setup_dataset):
    s_id, v_id = setup_dataset["session_id"], setup_dataset["version_id"]
    resp = client.post(f"/api/v1/sessions/{s_id}/datasets/{v_id}/chat", json={"message": "What does the Analytics Agent do?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == ChatIntent.PLATFORM_KNOWLEDGE.value
    assert data["grounded"] is True
    assert "Analysis & Model Intelligence" in data["answer"]
    assert "AnalyticsService" in data["answer"]
    assert "Deterministic Computational Capability" in data["answer"] or "deterministic computational capabilities" in data["answer"]


def test_q05_what_does_the_evidence_validation_agent_do(setup_dataset):
    s_id, v_id = setup_dataset["session_id"], setup_dataset["version_id"]
    resp = client.post(f"/api/v1/sessions/{s_id}/datasets/{v_id}/chat", json={"message": "What does the Evidence Validation Agent do?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == ChatIntent.PLATFORM_KNOWLEDGE.value
    assert data["grounded"] is True
    assert "Evidence & Outcome" in data["answer"]
    assert "SHA-256" in data["answer"]
    assert "EvidenceService" in data["answer"]



def test_q06_why_does_aura_use_evidenceobjects(setup_dataset):
    s_id, v_id = setup_dataset["session_id"], setup_dataset["version_id"]
    resp = client.post(f"/api/v1/sessions/{s_id}/datasets/{v_id}/chat", json={"message": "Why does AURA use EvidenceObjects?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == ChatIntent.PLATFORM_KNOWLEDGE.value
    assert data["grounded"] is True
    assert "EvidenceObject" in data["answer"]
    assert "SHA-256" in data["answer"]


def test_q07_why_doesnt_aura_let_llm_calculate(setup_dataset):
    s_id, v_id = setup_dataset["session_id"], setup_dataset["version_id"]
    resp = client.post(f"/api/v1/sessions/{s_id}/datasets/{v_id}/chat", json={"message": "Why doesn't AURA let the LLM calculate dataset numbers?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == ChatIntent.PLATFORM_KNOWLEDGE.value
    assert data["grounded"] is True
    assert "arithmetic hallucination" in data["answer"] or "hallucination" in data["answer"]
    assert "deterministic backend services" in data["answer"]


def test_q08_what_is_shap(setup_dataset):
    s_id, v_id = setup_dataset["session_id"], setup_dataset["version_id"]
    resp = client.post(f"/api/v1/sessions/{s_id}/datasets/{v_id}/chat", json={"message": "What is SHAP?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == ChatIntent.PLATFORM_KNOWLEDGE.value
    assert data["grounded"] is True
    assert "SHAP" in data["answer"]
    assert "TreeSHAP" in data["answer"]


def test_q09_does_shap_prove_causality(setup_dataset):
    s_id, v_id = setup_dataset["session_id"], setup_dataset["version_id"]
    resp = client.post(f"/api/v1/sessions/{s_id}/datasets/{v_id}/chat", json={"message": "Does SHAP prove causality?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == ChatIntent.PLATFORM_KNOWLEDGE.value
    assert data["grounded"] is True
    assert "does NOT establish physical, real-world causality" in data["answer"]


def test_q10_how_does_the_adaptive_planner_work(setup_dataset):
    s_id, v_id = setup_dataset["session_id"], setup_dataset["version_id"]
    resp = client.post(f"/api/v1/sessions/{s_id}/datasets/{v_id}/chat", json={"message": "How does the adaptive planner work?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == ChatIntent.PLATFORM_KNOWLEDGE.value
    assert data["grounded"] is True
    assert "Minimum-Sufficient DAG" in data["answer"]
    assert "Dynamic Branching" in data["answer"]


def test_q11_what_is_a_minimum_sufficient_dag(setup_dataset):
    s_id, v_id = setup_dataset["session_id"], setup_dataset["version_id"]
    resp = client.post(f"/api/v1/sessions/{s_id}/datasets/{v_id}/chat", json={"message": "What is a minimum-sufficient DAG?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == ChatIntent.PLATFORM_KNOWLEDGE.value
    assert data["grounded"] is True
    assert "Minimum-Sufficient DAG" in data["answer"]


def test_q12_what_is_auras_data_health_score(setup_dataset):
    s_id, v_id = setup_dataset["session_id"], setup_dataset["version_id"]
    resp = client.post(f"/api/v1/sessions/{s_id}/datasets/{v_id}/chat", json={"message": "What is AURA's Data Health Score?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == ChatIntent.PLATFORM_KNOWLEDGE.value
    assert data["grounded"] is True
    assert "Data Health Score" in data["answer"]
    assert "0 to 100" in data["answer"]


def test_q13_difference_platform_vs_dataset_question(setup_dataset):
    s_id, v_id = setup_dataset["session_id"], setup_dataset["version_id"]
    resp = client.post(f"/api/v1/sessions/{s_id}/datasets/{v_id}/chat", json={"message": "What is the difference between an AURA platform question and a dataset question?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == ChatIntent.PLATFORM_KNOWLEDGE.value
    assert data["grounded"] is True
    assert "Platform Questions" in data["answer"]
    assert "Dataset Questions" in data["answer"]


def test_q14_what_is_the_average_cost(setup_dataset):
    s_id, v_id = setup_dataset["session_id"], setup_dataset["version_id"]
    resp = client.post(f"/api/v1/sessions/{s_id}/datasets/{v_id}/chat", json={"message": "What is the average Cost in the current dataset?"})
    assert resp.status_code == 200
    data = resp.json()
    # Must be recognized as dataset descriptive statistics
    assert data["intent"] == ChatIntent.DESCRIPTIVE_STATS.value
    assert data["grounded"] is True
    assert str(setup_dataset["mean_cost"]) in data["answer"]
    assert str(setup_dataset["median_cost"]) in data["answer"]


def test_q15_why_did_aura_skip_ml(setup_dataset):
    s_id, v_id = setup_dataset["session_id"], setup_dataset["version_id"]
    resp = client.post(f"/api/v1/sessions/{s_id}/datasets/{v_id}/chat", json={"message": "Why did AURA skip ML in this investigation?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == ChatIntent.PLATFORM_KNOWLEDGE.value
    assert data["grounded"] is True
    assert "ML Invocation Barrier" in data["answer"]
    assert "NEVER automatically triggered merely because a high statistical correlation" in data["answer"]
