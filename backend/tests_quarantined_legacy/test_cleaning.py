import pytest
import pandas as pd
import numpy as np
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.database import Base
from app.models.session import Session as SessionModel
from app.models.dataset import Dataset, DatasetVersion
from app.schemas.cleaning import CleaningOperation, CleaningRecipe
from app.services.cleaning_service import CleaningService
from app.services.session_service import SessionService
from app.core.config import settings

@pytest.fixture
def test_db(tmp_path):
    db_file = tmp_path / "test_cleaning.db"
    engine = create_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    yield db
    db.close()

def test_missing_value_imputation_and_preview():
    df = pd.DataFrame({
        "num_a": [1.0, 2.0, np.nan, 4.0, 5.0],
        "num_b": [10.0, np.nan, np.nan, 40.0, 50.0],
        "cat_a": ["cat", "dog", None, "cat", "cat"],
        "text_b": ["apple", None, "cherry", "banana", None]
    })

    recipe = CleaningRecipe(operations=[
        CleaningOperation(
            operation_type="IMPUTE_MISSING",
            columns=["num_a"],
            parameters={"strategy": "mean"}
        ),
        CleaningOperation(
            operation_type="IMPUTE_MISSING",
            columns=["num_b"],
            parameters={"strategy": "median"}
        ),
        CleaningOperation(
            operation_type="IMPUTE_MISSING",
            columns=["cat_a"],
            parameters={"strategy": "mode"}
        ),
        CleaningOperation(
            operation_type="IMPUTE_MISSING",
            columns=["text_b"],
            parameters={"strategy": "constant", "fill_value": "Unknown"}
        )
    ])

    preview = CleaningService.preview_recipe(df, recipe)
    assert preview.original_null_count == 6
    assert preview.cleaned_null_count == 0
    assert preview.column_diffs["num_a"].null_count_after == 0
    assert preview.column_diffs["num_b"].null_count_after == 0
    assert preview.column_diffs["cat_a"].null_count_after == 0
    assert preview.column_diffs["text_b"].null_count_after == 0
    # Imputed mean of [1,2,4,5] is 3.0
    cleaned_df, _ = CleaningService._execute_operations_on_df(df, recipe.operations)
    assert cleaned_df["num_a"].iloc[2] == 3.0
    # Imputed median of [10, 40, 50] is 40.0
    assert cleaned_df["num_b"].iloc[1] == 40.0
    # Imputed mode of cat_a is "cat"
    assert cleaned_df["cat_a"].iloc[2] == "cat"
    # Imputed constant for text_b is "Unknown"
    assert cleaned_df["text_b"].iloc[1] == "Unknown"

def test_duplicate_removal_and_whitespace_normalization():
    df = pd.DataFrame({
        "id": [1, 2, 2, 3],
        "name": [" Alice ", " Bob", " Bob", "Charlie  "]
    })

    recipe = CleaningRecipe(operations=[
        CleaningOperation(
            operation_type="NORMALIZE_WHITESPACE",
            columns=["name"],
            parameters={"strip": True, "collapse_spaces": True}
        ),
        CleaningOperation(
            operation_type="DROP_DUPLICATES",
            parameters={"keep": "first"}
        )
    ])

    preview = CleaningService.preview_recipe(df, recipe)
    assert preview.original_rows == 4
    assert preview.cleaned_rows == 3
    assert preview.duplicate_rows_removed == 1

    cleaned_df, meta = CleaningService._execute_operations_on_df(df, recipe.operations)
    assert len(cleaned_df) == 3
    assert cleaned_df["name"].tolist() == ["Alice", "Bob", "Charlie"]

def test_outlier_handling_iqr_cap_and_remove():
    df = pd.DataFrame({
        "value": [10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 1000.0]  # 1000 is an extreme outlier
    })

    recipe_cap = CleaningRecipe(operations=[
        CleaningOperation(
            operation_type="HANDLE_OUTLIERS",
            columns=["value"],
            parameters={"method": "iqr", "threshold": 1.5, "action": "cap"}
        )
    ])
    preview_cap = CleaningService.preview_recipe(df, recipe_cap)
    assert preview_cap.outliers_affected_count == 1
    cleaned_cap, _ = CleaningService._execute_operations_on_df(df, recipe_cap.operations)
    assert cleaned_cap["value"].max() < 100.0  # Capped

    recipe_remove = CleaningRecipe(operations=[
        CleaningOperation(
            operation_type="HANDLE_OUTLIERS",
            columns=["value"],
            parameters={"method": "iqr", "threshold": 1.5, "action": "remove"}
        )
    ])
    cleaned_remove, _ = CleaningService._execute_operations_on_df(df, recipe_remove.operations)
    assert len(cleaned_remove) == 6
    assert 1000.0 not in cleaned_remove["value"].values

def test_apply_recipe_immutability_and_evidence(test_db, tmp_path):
    session = SessionService.create_session(test_db)
    
    dataset_id = "ds_clean_test"
    version_id = "ver_clean_test_1"
    version_dir = settings.VAULT_DIR / dataset_id / "versions" / version_id
    version_dir.mkdir(parents=True, exist_ok=True)
    parquet_path = version_dir / "raw.parquet"

    df_orig = pd.DataFrame({
        "age": [25.0, np.nan, 35.0, 40.0],
        "city": ["New York", "London", None, "Paris"]
    })
    df_orig.to_parquet(parquet_path, index=False)

    dataset = Dataset(id=dataset_id, session_id=session.id, name="Test Immutability Dataset")
    test_db.add(dataset)
    version = DatasetVersion(
        id=version_id,
        dataset_id=dataset_id,
        version_number=1,
        original_filename="test.csv",
        storage_path=str(parquet_path),
        file_hash_sha256="fake_sha256_hash",
        row_count=4,
        col_count=2,
        file_size_bytes=100
    )
    test_db.add(version)
    session.active_dataset_id = dataset_id
    session.active_dataset_version_id = version_id
    test_db.commit()

    recipe = CleaningRecipe(operations=[
        CleaningOperation(
            operation_type="IMPUTE_MISSING",
            columns=["age"],
            parameters={"strategy": "mean"}
        ),
        CleaningOperation(
            operation_type="IMPUTE_MISSING",
            columns=["city"],
            parameters={"strategy": "constant", "fill_value": "Unknown"}
        )
    ])

    response = CleaningService.apply_recipe(
        db=test_db,
        session_id=session.id,
        dataset_version_id=version_id,
        recipe=recipe
    )

    # 1. New version created
    assert response.dataset_version.version_number == 2
    assert response.dataset_version.parent_version_id == version_id
    assert response.dataset_version.derivation_type == "CLEANED"
    
    # 2. Raw parquet is unmodified
    raw_df = pd.read_parquet(parquet_path)
    assert raw_df["age"].isna().sum() == 1
    assert raw_df["city"].isna().sum() == 1

    # 3. New transformed parquet is cleaned
    new_ver = test_db.query(DatasetVersion).filter(DatasetVersion.id == response.dataset_version.dataset_version_id).first()
    cleaned_df = pd.read_parquet(new_ver.storage_path)
    assert cleaned_df["age"].isna().sum() == 0
    assert cleaned_df["city"].isna().sum() == 0

    # 4. Evidence objects recorded with cryptographic hashes
    assert len(response.evidence_hashes) == 2
    assert len(new_ver.evidence_objects) == 2
