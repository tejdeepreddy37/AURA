import pytest
import pandas as pd
import numpy as np
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.database import Base
from app.models.session import Session as SessionModel
from app.models.dataset import Dataset, DatasetVersion
from app.schemas.features import FeatureTransformation, FeaturePipeline
from app.services.feature_service import FeatureService
from app.services.session_service import SessionService
from app.core.config import settings

@pytest.fixture
def test_db(tmp_path):
    db_file = tmp_path / "test_features.db"
    engine = create_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    yield db
    db.close()

def test_numeric_scaling_and_log_transform():
    df = pd.DataFrame({
        "income": [1000.0, 2000.0, 3000.0, 4000.0, 5000.0],
        "growth": [-5.0, 0.0, 5.0, 10.0, 15.0]
    })

    pipeline = FeaturePipeline(transformations=[
        FeatureTransformation(
            transform_type="STANDARD_SCALER",
            columns=["income"]
        ),
        FeatureTransformation(
            transform_type="MINMAX_SCALER",
            columns=["income"]
        ),
        FeatureTransformation(
            transform_type="LOG_TRANSFORM",
            columns=["growth"]
        )
    ])

    preview = FeatureService.preview_pipeline(df, pipeline)
    assert "income_std_scaled" in preview.generated_columns
    assert "income_minmax_scaled" in preview.generated_columns
    assert "growth_log1p" in preview.generated_columns
    assert len(preview.lineage) == 3

    transformed_df, gen_cols, lineage, stats, warnings = FeatureService._execute_pipeline_on_df(df, pipeline)
    assert np.isclose(transformed_df["income_std_scaled"].mean(), 0.0, atol=1e-5)
    assert transformed_df["income_minmax_scaled"].min() == 0.0
    assert transformed_df["income_minmax_scaled"].max() == 1.0
    assert not transformed_df["growth_log1p"].isna().any()

def test_datetime_decomposition():
    df = pd.DataFrame({
        "signup_date": ["2024-01-15 08:30:00", "2024-06-20 14:45:00", "2024-12-31 23:59:00"]
    })

    pipeline = FeaturePipeline(transformations=[
        FeatureTransformation(
            transform_type="DATETIME_DECOMPOSITION",
            columns=["signup_date"]
        )
    ])

    preview = FeatureService.preview_pipeline(df, pipeline)
    assert "signup_date_year" in preview.generated_columns
    assert "signup_date_month" in preview.generated_columns
    assert "signup_date_day" in preview.generated_columns
    assert "signup_date_dayofweek" in preview.generated_columns
    assert "signup_date_quarter" in preview.generated_columns
    assert "signup_date_is_weekend" in preview.generated_columns

    transformed_df, _, _, _, _ = FeatureService._execute_pipeline_on_df(df, pipeline)
    assert transformed_df["signup_date_year"].iloc[0] == 2024
    assert transformed_df["signup_date_month"].iloc[0] == 1
    assert transformed_df["signup_date_day"].iloc[0] == 15
    assert transformed_df["signup_date_quarter"].iloc[1] == 2

def test_categorical_encoding_and_guards():
    df = pd.DataFrame({
        "category": ["A", "B", "A", "C", "B"],
        "user_id": ["usr_001", "usr_002", "usr_003", "usr_004", "usr_005"]
    })

    pipeline = FeaturePipeline(transformations=[
        FeatureTransformation(
            transform_type="ONE_HOT_ENCODING",
            columns=["category", "user_id"]
        ),
        FeatureTransformation(
            transform_type="FREQUENCY_ENCODING",
            columns=["category"]
        ),
        FeatureTransformation(
            transform_type="TARGET_ENCODING",
            columns=["category"]
        )
    ])

    preview = FeatureService.preview_pipeline(df, pipeline)
    
    # 1. One-hot created for category
    assert "category_a" in preview.generated_columns
    assert "category_b" in preview.generated_columns
    assert "category_c" in preview.generated_columns

    # 2. Frequency encoding created
    assert "category_freq_encoded" in preview.generated_columns

    # 3. User ID is guarded (near-unique identifier)
    assert not any("user_id" in col for col in preview.generated_columns if col != "user_id")

    # 4. Target encoding warning / guard
    assert any("NOT_APPLICABLE" in w for w in preview.warnings)

def test_apply_feature_pipeline_and_lineage_retrieval(test_db, tmp_path):
    session = SessionService.create_session(test_db)
    
    dataset_id = "ds_feat_test"
    version_id = "ver_feat_test_1"
    version_dir = settings.VAULT_DIR / dataset_id / "versions" / version_id
    version_dir.mkdir(parents=True, exist_ok=True)
    parquet_path = version_dir / "raw.parquet"

    df_orig = pd.DataFrame({
        "score": [10.0, 20.0, 30.0, 40.0],
        "tier": ["Gold", "Silver", "Gold", "Bronze"]
    })
    df_orig.to_parquet(parquet_path, index=False)

    dataset = Dataset(id=dataset_id, session_id=session.id, name="Test Features Dataset")
    test_db.add(dataset)
    version = DatasetVersion(
        id=version_id,
        dataset_id=dataset_id,
        version_number=1,
        original_filename="test_feat.csv",
        storage_path=str(parquet_path),
        file_hash_sha256="fake_sha256_feat_hash",
        row_count=4,
        col_count=2,
        file_size_bytes=100
    )
    test_db.add(version)
    session.active_dataset_id = dataset_id
    session.active_dataset_version_id = version_id
    test_db.commit()

    pipeline = FeaturePipeline(transformations=[
        FeatureTransformation(
            transform_type="STANDARD_SCALER",
            columns=["score"]
        ),
        FeatureTransformation(
            transform_type="ONE_HOT_ENCODING",
            columns=["tier"]
        )
    ])

    response = FeatureService.apply_pipeline(
        db=test_db,
        session_id=session.id,
        dataset_version_id=version_id,
        pipeline=pipeline
    )

    assert response.dataset_version.version_number == 2
    assert response.dataset_version.derivation_type == "FEATURE_ENGINEERED"
    assert response.dataset_version.parent_version_id == version_id

    # Lineage endpoint retrieval
    lineage = FeatureService.get_lineage(test_db, response.dataset_version.dataset_version_id)
    assert len(lineage) > 0
    assert any(l.derived_column == "score_std_scaled" for l in lineage)
