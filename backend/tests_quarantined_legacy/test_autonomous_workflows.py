import pytest
import io
from fastapi.testclient import TestClient
from app.main import app
from app.schemas.agent import AgentExecutionIntent, AgentType, ToolName, ExecutionStepPlan

client = TestClient(app)

@pytest.fixture
def session_and_dataset():
    sess_res = client.post("/api/v1/sessions", json={"name": "Autonomous Workflow Session"})
    session_id = sess_res.json()["session_id"]
    
    csv_content = (
        "feature_1,feature_2,feature_3,target\n"
        "10.5,2.1,100,0\n"
        "20.2,4.5,150,1\n"
        "15.8,3.2,120,0\n"
        "30.1,6.8,200,1\n"
        "12.4,2.5,110,0\n"
        "25.0,5.2,180,1\n"
        "18.9,3.9,130,0\n"
        "35.2,7.5,220,1\n"
    )
    files = {"file": ("data.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")}
    upload_res = client.post(f"/api/v1/sessions/{session_id}/datasets/upload", files=files, data={"name": "Auto Dataset"})
    version_id = upload_res.json()["dataset_version_id"]
    return session_id, version_id

def test_autonomous_investigation_full_dag(session_and_dataset):
    session_id, version_id = session_and_dataset
    
    resp = client.post(
        f"/api/v1/agents/execute?session_id={session_id}&version_id={version_id}",
        json={
            "intent": AgentExecutionIntent.AUTONOMOUS_INVESTIGATION.value,
            "goal_description": "Perform comprehensive end-to-end investigation to predict target and train machine learning models"
        }
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["overall_status"] == "COMPLETED"
    assert len(data["runs"]) == 10
    
    executed_agents = [r["agent_type"] for r in data["runs"]]
    for ag in executed_agents:
        assert ag in ["ORCHESTRATOR", "REASONING_DECISION"]
    assert "ORCHESTRATOR" in executed_agents
    assert "REASONING_DECISION" in executed_agents
    for run in data["runs"]:
        assert run["status"] == "COMPLETED"

def test_custom_workflow_execution(session_and_dataset):
    session_id, version_id = session_and_dataset
    
    custom_steps = [
        {
            "step_id": "c_step_1",
            "agent_type": "ORCHESTRATOR",
            "tool_name": "PROFILE_DATASET",
            "rationale": "Custom profile step",
            "parameters": {},
            "dependencies": []
        },
        {
            "step_id": "c_step_2",
            "agent_type": "ORCHESTRATOR",
            "tool_name": "COMPUTE_CORRELATIONS",
            "rationale": "Custom correlation analysis",
            "parameters": {"method": "pearson"},
            "dependencies": ["c_step_1"]
        }
    ]
    
    resp = client.post(
        f"/api/v1/agents/execute?session_id={session_id}&version_id={version_id}",
        json={
            "intent": AgentExecutionIntent.CUSTOM_WORKFLOW.value,
            "goal_description": "Execute user tailored custom multi-agent workflow",
            "custom_steps": custom_steps
        }
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["overall_status"] == "COMPLETED"
    assert len(data["runs"]) == 2
    assert data["runs"][0]["agent_type"] == "ORCHESTRATOR"
    assert data["runs"][0]["status"] == "COMPLETED"
    assert data["runs"][1]["agent_type"] == "ORCHESTRATOR"
    assert data["runs"][1]["status"] == "COMPLETED"

