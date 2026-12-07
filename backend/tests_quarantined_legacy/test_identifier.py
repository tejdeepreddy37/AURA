import uuid
import pandas as pd
from app.services.identifier_service import IdentifierService

def test_uuid_identifier_detection():
    uuids = [str(uuid.uuid4()) for _ in range(50)]
    series = pd.Series(uuids)
    is_id, reason = IdentifierService.detect_identifier(series, "record_key", len(series))
    assert is_id is True
    assert "UUID" in reason

def test_sequential_id_detection():
    series = pd.Series(list(range(1, 101)))
    is_id, reason = IdentifierService.detect_identifier(series, "employee_id", len(series))
    assert is_id is True
    assert "integer" in reason

def test_non_identifier_numeric_feature():
    series = pd.Series([25, 30, 45, 22, 50, 31, 28, 40, 25, 30, 45, 22] * 5)
    is_id, reason = IdentifierService.detect_identifier(series, "age", len(series))
    assert is_id is False
    assert reason is None

def test_email_identifier_detection():
    emails = [f"user_{i:04d}@aura-ai-domain.com" for i in range(50)]
    series = pd.Series(emails)
    is_id, reason = IdentifierService.detect_identifier(series, "user_email", len(series))
    assert is_id is True
    assert "email" in reason
