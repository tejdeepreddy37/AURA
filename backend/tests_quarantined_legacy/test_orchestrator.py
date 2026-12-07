import pytest
import io
from fastapi.testclient import TestClient
from app.main import app
from app.schemas.agent import AgentExecutionIntent, AgentType

client = TestClient(app)

@pytest.fixture
def session_with_dataset():
    # 1. Create session
    sess_res = client.post("/api/v1/sessions", json={"name": "Orchestrator Test Session"})
    session_id = sess_res.json()["session_id"]
    
    # 2. Upload dataset
    csv_content = (
        "hub_id,freight_cost,weight_kg,delay_hours,delivery_status\n"
        "Hub_A,120.5,50,2.1,ON_TIME\n"
        "Hub_B,230.0,95,5.4,DELAYED\n"
        "Hub_A,115.2,45,1.8,ON_TIME\n"
        "Hub_C,340.8,150,12.0,DELAYED\n"
        "Hub_B,210.0,85,4.2,DELAYED\n"
        "Hub_A,135.0,60,3.0,ON_TIME\n"
        "Hub_C,310.0,140,8.5,DELAYED\n"
    )
    files = {"file": ("freight_data.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    upload_res = client.post(f"/api/v1/sessions/{session_id}/datasets/upload", files=files, data={"name": "Freight Data"})
    assert upload_res.status_code == 200
    dataset_version_id = upload_res.json()["dataset_version_id"]
    
    return session_id, dataset_version_id

def test_minimum_sufficient_analytics_dag(session_with_dataset):
    session_id, version_id = session_with_dataset
    
    # User asks: "What is the average freight cost by hub?" -> ANALYTICS_QUERY intent
    resp = client.post(
        f"/api/v1/agents/execute?session_id={session_id}&version_id={version_id}",
        json={
            "intent": AgentExecutionIntent.ANALYTICS_QUERY.value,
            "goal_description": "What is the average freight cost by hub?",
            "parameters": {"columns": ["freight_cost", "weight_kg"]}
        }
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["overall_status"] == "COMPLETED"
    assert len(data["runs"]) == 3
    
    # Must invoke computational tools via Orchestrator -> Reasoning & Decision
    invoked_agents = [r["agent_type"] for r in data["runs"]]
    assert invoked_agents == ["ORCHESTRATOR", "ORCHESTRATOR", "REASONING_DECISION"]

def test_independent_report_dag_does_not_invoke_reasoning(session_with_dataset):
    session_id, version_id = session_with_dataset
    
    # Executive report intent
    resp = client.post(
        f"/api/v1/agents/execute?session_id={session_id}&version_id={version_id}",
        json={
            "intent": AgentExecutionIntent.EXECUTIVE_REPORT.value,
            "goal_description": "Compile freight performance executive report",
            "parameters": {"title": "Freight Logistics Report"}
        }
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["overall_status"] == "COMPLETED"
    
    invoked_agents = [r["agent_type"] for r in data["runs"]]
    assert invoked_agents == ["ORCHESTRATOR"]
    assert "REASONING_DECISION" not in invoked_agents


def test_execution_trace_explainability_and_audit(session_with_dataset):
    session_id, version_id = session_with_dataset
    
    resp = client.post(
        f"/api/v1/agents/execute?session_id={session_id}&version_id={version_id}",
        json={
            "intent": AgentExecutionIntent.DATA_PROFILE.value,
            "goal_description": "Understand schema and column profiles"
        }
    )
    assert resp.status_code == 200
    exec_id = resp.json()["id"]
    
    # Fetch execution details
    trace_resp = client.get(f"/api/v1/agents/executions/{exec_id}")
    assert trace_resp.status_code == 200
    trace_data = trace_resp.json()
    
    # Verify every step has an explicit human rationale
    for run in trace_data["runs"]:
        assert len(run["rationale"]) > 5
        assert run["status"] == "COMPLETED"
        assert run["duration_ms"] is not None
