import pandas as pd
from app.services.target_service import TargetService

def test_binary_target_detection():
    df = pd.DataFrame({
        "Age": [25, 30, 45, 22, 50, 31, 28, 40, 33, 41],
        "Salary": [50000, 60000, 90000, 45000, 110000, 70000, 55000, 85000, 65000, 80000],
        "Attrition": ["Yes", "No", "No", "Yes", "No", "No", "Yes", "No", "No", "No"]
    })
    candidates = TargetService.detect_target_candidates(df, identifier_cols=set())
    assert len(candidates) > 0
    top_candidate = candidates[0]
    assert top_candidate.column_name == "Attrition"
    assert top_candidate.task_type == "BINARY_CLASSIFICATION"
    assert top_candidate.confidence >= 0.70

def test_regression_target_detection():
    df = pd.DataFrame({
        "SquareFeet": [1000, 1500, 2000, 2500, 3000, 1200, 1800, 2200, 2800, 3200],
        "Bedrooms": [2, 3, 3, 4, 5, 2, 3, 4, 4, 5],
        "HousePrice": [250000.0, 350000.0, 450000.0, 550000.0, 650000.0, 290000.0, 410000.0, 490000.0, 590000.0, 710000.0]
    })
    candidates = TargetService.detect_target_candidates(df, identifier_cols=set())
    assert len(candidates) > 0
    target_names = [c.column_name for c in candidates]
    assert "HousePrice" in target_names
    house_price_cand = next(c for c in candidates if c.column_name == "HousePrice")
    assert house_price_cand.task_type == "REGRESSION"

def test_constant_column_exclusion_from_targets():
    df = pd.DataFrame({
        "Feature1": [10, 20, 30, 40, 50],
        "ConstantTarget": ["A", "A", "A", "A", "A"]
    })
    candidates = TargetService.detect_target_candidates(df, identifier_cols=set())
    target_names = [c.column_name for c in candidates]
    assert "ConstantTarget" not in target_names
