"""
AURA Analytics & Power BI Data Services API Router
Provides dataset upload (CSV/Excel), interactive profiling, aggregations,
cleaning workflows, predictive modeling, and natural-language multi-agent orchestration.
"""
import os
import re
import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status, Query, Body
from sqlalchemy.orm import Session as DbSession

from app.core.database import get_db
from app.core.auth_deps import get_current_user, get_optional_current_user, assert_resource_owner_or_superadmin
from app.core.config import settings
from app.core.json_utils import normalize_for_json
from app.models.auth import User
from app.models.dataset import Dataset, DatasetVersion
from app.services.dataset_service import DatasetService
from app.services.profiler_service import ProfilerService
from app.services.cleaning_service import CleaningService
from app.services.analytics_service import AnalyticsService
from app.services.ml_service import MLService
from app.services.dataset_intelligence_service import DatasetIntelligenceService
from app.services.agents.orchestrator_agent import OrchestratorAgent
from app.services.evaluation_harness import EvaluationHarness
from app.schemas.agent_execution import NaturalLanguageQueryRequest, QueryResponse

router = APIRouter()
orchestrator = OrchestratorAgent()


@router.post("/upload", response_model=Dict[str, Any])
@router.post("/datasets/upload", response_model=Dict[str, Any])
@router.post("/csv-upload", response_model=Dict[str, Any])
async def upload_dataset(
    file: UploadFile = File(...),
    session_id: Optional[str] = Query(None),
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> Dict[str, Any]:
    """Uploads CSV or Excel file, registers version 1, computes diagnostics, and caches DataFrame."""
    filename = file.filename or "dataset.csv"
    lower_name = filename.lower()
    if not (lower_name.endswith(".csv") or lower_name.endswith((".xlsx", ".xls"))):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported format. Please upload a .csv, .xlsx, or .xls file."
        )

    content_bytes = await file.read()
    if not content_bytes or len(content_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty."
        )

    if len(content_bytes) > DatasetService.MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {DatasetService.MAX_FILE_SIZE_BYTES // (1024*1024)}MB."
        )

    try:
        user_id = current_user.id if current_user else None
        ds, version, df = DatasetService.register_dataset(
            db, content_bytes, filename, user_id=user_id, session_id=session_id
        )
        profile = ProfilerService.profile_dataframe(df)
        kpis = AnalyticsService.compute_kpis(df)
        charts = AnalyticsService.recommend_visualizations(df)

        return {
            "id": ds.id,
            "dataset_id": ds.id,
            "dataset_version_id": version.id,
            "current_version_id": version.id,
            "current_version_number": version.version_number,
            "name": ds.name,
            "filename": ds.filename,
            "file_type": ds.file_type,
            "file_format": ds.file_type.lower() if ds.file_type else "csv",
            "file_size_bytes": ds.file_size_bytes,
            "sha256_hash": ds.sha256_hash,
            "versions": [
                {
                    "id": version.id,
                    "version_number": version.version_number,
                    "derivation_type": version.derivation_type,
                    "parent_version_id": version.parent_version_id,
                    "row_count": version.row_count,
                    "column_count": version.column_count,
                    "sha256_hash": version.sha256_hash,
                    "description": "Initial raw upload",
                    "created_at": version.created_at.isoformat() if version.created_at else None,
                }
            ],
            "profile": normalize_for_json(profile),
            "kpis": normalize_for_json(kpis),
            "recommended_charts": normalize_for_json(charts),
            "preview": normalize_for_json(df.head(50).to_dict(orient="records")),
            "sample_data": normalize_for_json(df.head(50).to_dict(orient="records")),
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Failed to process dataset: {str(e)}"
        )


@router.get("/datasets", response_model=List[Dict[str, Any]])
def list_datasets(
    session_id: Optional[str] = Query(None),
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> List[Dict[str, Any]]:
    """Lists registered datasets."""
    query = db.query(Dataset)
    if current_user:
        from app.models.auth import RoleName
        from app.services.auth_service import AuthService
        roles = AuthService.get_user_roles(db, current_user.id)
        if RoleName.SUPER_ADMIN.value not in roles:
            if session_id:
                query = query.filter((Dataset.user_id == current_user.id) | (Dataset.user_id.is_(None)) | (Dataset.session_id == session_id))
            else:
                query = query.filter((Dataset.user_id == current_user.id) | (Dataset.user_id.is_(None)))
    elif session_id:
        query = query.filter(Dataset.session_id == session_id)

    datasets = query.order_by(Dataset.created_at.desc()).all()
    results = []
    for ds in datasets:
        cur_v = next((v for v in ds.versions if v.id == ds.current_version_id), ds.versions[-1] if ds.versions else None)
        row_count = cur_v.row_count if cur_v else 0
        column_count = cur_v.column_count if cur_v else 0
        ver_num = cur_v.version_number if cur_v else 1
        comp = DatasetService.get_version_completeness(cur_v)
        results.append({
            "id": ds.id,
            "name": ds.name,
            "filename": ds.filename,
            "file_type": ds.file_type,
            "file_format": ds.file_type.lower() if ds.file_type else "csv",
            "file_size_bytes": ds.file_size_bytes,
            "current_version_id": ds.current_version_id,
            "current_version_number": ver_num,
            "version_count": len(ds.versions),
            "row_count": row_count,
            "available_row_count": comp["available_row_count"],
            "is_partial_dataset": comp["is_partial_dataset"],
            "completeness_status": comp["completeness_status"],
            "completeness_warning": comp["completeness_warning"],
            "column_count": column_count,
            "quality_score_pct": 100,
            "created_at": ds.created_at.isoformat() if ds.created_at else None,
            "updated_at": ds.updated_at.isoformat() if ds.updated_at else None,
        })
    return results


@router.get("/datasets/{dataset_id}", response_model=Dict[str, Any])
def get_dataset_detail(
    dataset_id: str,
    version_id: Optional[str] = Query(None),
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> Dict[str, Any]:
    """Returns dataset metadata, version history, active profile, and sample records."""
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
    assert_resource_owner_or_superadmin(db, ds.user_id, current_user, "dataset")

    try:
        df = DatasetService.get_dataframe(dataset_id, version_id=version_id, db=db)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset version data not available")

    profile = ProfilerService.profile_dataframe(df)
    kpis = AnalyticsService.compute_kpis(df)
    charts = AnalyticsService.recommend_visualizations(df)

    cur_ver_id = version_id or ds.current_version_id
    cur_ver = next((v for v in ds.versions if v.id == cur_ver_id), ds.versions[-1] if ds.versions else None)
    cur_ver_num = cur_ver.version_number if cur_ver else 1
    comp = DatasetService.get_version_completeness(cur_ver, df=df)
    if comp["is_partial_dataset"] and comp["completeness_warning"]:
        profile.setdefault("warnings", []).append(comp["completeness_warning"])

    versions = [
        {
            "id": v.id,
            "version_number": v.version_number,
            "derivation_type": v.derivation_type,
            "parent_version_id": v.parent_version_id,
            "row_count": v.row_count,
            "column_count": v.column_count,
            "sha256_hash": v.sha256_hash,
            "description": f"Version {v.version_number} ({v.derivation_type})",
            "created_at": v.created_at.isoformat() if v.created_at else None,
        }
        for v in ds.versions
    ]
    versions.sort(key=lambda x: x["version_number"], reverse=True)

    # Compute universal dataset intelligence
    intel_profile = DatasetIntelligenceService.generate_intelligence_profile(
        df=df,
        dataset_id=ds.id,
        version_id=cur_ver_id,
        dataset_name=ds.name,
        sha256_hash=cur_ver.sha256_hash if cur_ver else None,
        use_cache=True
    )
    intel_dict = intel_profile.model_dump()

    return {
        "id": ds.id,
        "dataset_id": ds.id,
        "name": ds.name,
        "filename": ds.filename,
        "file_type": ds.file_type,
        "file_format": ds.file_type.lower() if ds.file_type else "csv",
        "current_version_id": cur_ver_id,
        "current_version_number": cur_ver_num,
        "versions": versions,
        "dataset_completeness": comp,
        "profile": normalize_for_json(profile),
        "intelligence": normalize_for_json(intel_dict),
        "dataset_intelligence": normalize_for_json(intel_dict),
        "kpis": normalize_for_json(kpis),
        "recommended_charts": normalize_for_json(charts),
        "preview": normalize_for_json(df.head(100).to_dict(orient="records")),
        "sample_data": normalize_for_json(df.head(100).to_dict(orient="records")),
    }


@router.get("/datasets/{dataset_id}/intelligence", response_model=Dict[str, Any])
def get_dataset_intelligence(
    dataset_id: str,
    version_id: Optional[str] = Query(None),
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> Dict[str, Any]:
    """
    Computes and returns the complete Universal Dataset Intelligence profile for a dataset version:
    semantic variable roles, confidence levels, structural morphology, data quality dimensions,
    analytical capability map, target/feature candidates, and grounded analytical opportunities.
    """
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
    assert_resource_owner_or_superadmin(db, ds.user_id, current_user, "dataset")

    try:
        df = DatasetService.get_dataframe(dataset_id, version_id=version_id, db=db)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset version data not available")

    cur_ver_id = version_id or ds.current_version_id
    cur_ver = next((v for v in ds.versions if v.id == cur_ver_id), ds.versions[-1] if ds.versions else None)

    intel_profile = DatasetIntelligenceService.generate_intelligence_profile(
        df=df,
        dataset_id=ds.id,
        version_id=cur_ver_id,
        dataset_name=ds.name,
        sha256_hash=cur_ver.sha256_hash if cur_ver else None,
        use_cache=True
    )
    return intel_profile.model_dump()


@router.get("/datasets/{dataset_id}/kpis", response_model=Dict[str, Any])
def get_dataset_kpis(
    dataset_id: str,
    version_id: Optional[str] = Query(None),
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> Dict[str, Any]:
    """Computes and returns executive KPI cards for a dataset."""
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if ds:
        assert_resource_owner_or_superadmin(db, ds.user_id, current_user, "dataset")
    try:
        df = DatasetService.get_dataframe(dataset_id, version_id=version_id, db=db)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
    kpi_cards = AnalyticsService.compute_kpis(df)
    return {"dataset_id": dataset_id, "kpi_cards": kpi_cards}


@router.get("/datasets/{dataset_id}/recommendations", response_model=List[Dict[str, Any]])
def get_dataset_recommendations(
    dataset_id: str,
    version_id: Optional[str] = Query(None),
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> List[Dict[str, Any]]:
    """Recommends charts and visualizations for a dataset."""
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if ds:
        assert_resource_owner_or_superadmin(db, ds.user_id, current_user, "dataset")
    try:
        df = DatasetService.get_dataframe(dataset_id, version_id=version_id, db=db)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
    return AnalyticsService.recommend_visualizations(df)


@router.post("/datasets/{dataset_id}/aggregate", response_model=Dict[str, Any])
def compute_aggregation(
    dataset_id: str,
    payload: Dict[str, Any] = Body(...),
    version_id: Optional[str] = Query(None),
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> Dict[str, Any]:
    """Calculates aggregated chart data with optional global filters."""
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if ds:
        assert_resource_owner_or_superadmin(db, ds.user_id, current_user, "dataset")
    try:
        df = DatasetService.get_dataframe(dataset_id, version_id=version_id, db=db)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    x_col = payload.get("x_column") or payload.get("x_col")
    y_col = payload.get("y_column") or payload.get("y_col")
    agg = payload.get("aggregation") or payload.get("agg_func", "sum")
    filters = payload.get("filters", {})
    top_n = payload.get("top_n", 20)

    if not x_col:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing required 'x_column'")

    try:
        return AnalyticsService.compute_aggregation(df, x_col, y_col, agg_func=agg, filters=filters, top_n=top_n)
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/datasets/{dataset_id}/correlations", response_model=Dict[str, Any])
def compute_correlations(
    dataset_id: str,
    columns: Optional[str] = Query(None),
    version_id: Optional[str] = Query(None),
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> Dict[str, Any]:
    """Calculates Pearson correlation matrix."""
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if ds:
        assert_resource_owner_or_superadmin(db, ds.user_id, current_user, "dataset")
    try:
        df = DatasetService.get_dataframe(dataset_id, version_id=version_id, db=db)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    col_list = [c.strip() for c in columns.split(",")] if columns else None
    return AnalyticsService.compute_correlations(df, col_list)


@router.get("/datasets/{dataset_id}/distribution", response_model=Dict[str, Any])
def compute_distribution(
    dataset_id: str,
    column: str = Query(..., description="Column name to compute distribution for"),
    version_id: Optional[str] = Query(None),
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> Dict[str, Any]:
    """Calculates rich distribution parameters (median, IQR, std dev, skewness, histogram bins)."""
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if ds:
        assert_resource_owner_or_superadmin(db, ds.user_id, current_user, "dataset")
    try:
        df = DatasetService.get_dataframe(dataset_id, version_id=version_id, db=db)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    try:
        return AnalyticsService.compute_distribution_metrics(df, column)
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/datasets/{dataset_id}/clean/preview", response_model=Dict[str, Any])
@router.post("/datasets/{dataset_id}/cleaning/preview", response_model=Dict[str, Any])
def preview_cleaning(
    dataset_id: str,
    payload: Dict[str, Any] = Body(...),
    version_id: Optional[str] = Query(None),
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> Dict[str, Any]:
    """Previews cleaning transformations with before-and-after rows."""
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if ds:
        assert_resource_owner_or_superadmin(db, ds.user_id, current_user, "dataset")
    try:
        df = DatasetService.get_dataframe(dataset_id, version_id=version_id, db=db)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    raw_ops = payload.get("operations") or payload.get("recipe", [])
    operations = []
    for op in raw_ops:
        action = op.get("action") or op.get("operation", "")
        action_upper = action.upper()
        if "DUPLICATE" in action_upper:
            operations.append({"operation": "DROP_DUPLICATES"})
        elif "IMPUTE" in action_upper or action == "impute_missing":
            strat = (op.get("strategy") or "median").upper()
            operations.append({"operation": f"IMPUTE_{strat}", "target_column": op.get("column") or op.get("target_column")})
        elif "OUTLIER" in action_upper or action == "cap_outliers":
            operations.append({"operation": "CAP_OUTLIERS_IQR", "target_column": op.get("column") or op.get("target_column")})
        else:
            operations.append(op)

    preview_data = CleaningService.preview_cleaning(df, operations)
    summary = preview_data.get("summary", {})
    init_rows = summary.get("initial_rows", len(df))
    final_rows = summary.get("final_rows", len(df))
    dups_before = int(df.duplicated().sum())
    applied_ops = summary.get("applied_operations", [])
    changes = [op.get("effect") or op.get("operation") for op in applied_ops if op.get("effect") or op.get("operation")]
    if not changes:
        changes = [f"Transform recipe ({len(raw_ops)} operations)"]

    return {
        "recipe": raw_ops,
        "before": {
            "total_rows": init_rows,
            "duplicate_rows": dups_before,
            "quality_score_pct": 85.0 if dups_before > 0 else 98.0,
        },
        "after": {
            "total_rows": final_rows,
            "duplicate_rows": 0,
            "quality_score_pct": 100.0,
        },
        "changes_summary": changes,
        "sample_before": preview_data.get("before_sample", []),
        "sample_after": preview_data.get("after_sample", []),
        "summary": summary,
        "before_sample": preview_data.get("before_sample", []),
        "after_sample": preview_data.get("after_sample", []),
    }


@router.post("/datasets/{dataset_id}/clean/apply", response_model=Dict[str, Any])
@router.post("/datasets/{dataset_id}/cleaning/apply", response_model=Dict[str, Any])
def apply_cleaning(
    dataset_id: str,
    payload: Dict[str, Any] = Body(...),
    version_id: Optional[str] = Query(None),
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> Dict[str, Any]:
    """Applies cleaning transformations non-destructively and commits a new version."""
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if ds:
        assert_resource_owner_or_superadmin(db, ds.user_id, current_user, "dataset")
    try:
        df = DatasetService.get_dataframe(dataset_id, version_id=version_id, db=db)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    raw_ops = payload.get("operations") or payload.get("recipe", [])
    operations = []
    for op in raw_ops:
        action = op.get("action") or op.get("operation", "")
        action_upper = action.upper()
        if "DUPLICATE" in action_upper:
            operations.append({"operation": "DROP_DUPLICATES"})
        elif "IMPUTE" in action_upper or action == "impute_missing":
            strat = (op.get("strategy") or "median").upper()
            operations.append({"operation": f"IMPUTE_{strat}", "target_column": op.get("column") or op.get("target_column")})
        elif "OUTLIER" in action_upper or action == "cap_outliers":
            operations.append({"operation": "CAP_OUTLIERS_IQR", "target_column": op.get("column") or op.get("target_column")})
        else:
            operations.append(op)

    df_clean, summary = CleaningService.apply_operations(df, operations)

    parent_v_id = version_id or payload.get("parent_version_id", "v1")
    new_v = DatasetService.save_derived_version(
        db, dataset_id, parent_v_id, df_clean, derivation_type="CLEANED", transformation_summary=summary
    )

    detail = get_dataset_detail(dataset_id, version_id=new_v.id, db=db, current_user=current_user)
    detail["new_version_id"] = new_v.id
    detail["version_number"] = new_v.version_number
    detail["summary"] = summary
    return detail


@router.post("/datasets/{dataset_id}/train-model", response_model=Dict[str, Any])
@router.post("/datasets/{dataset_id}/models/train", response_model=Dict[str, Any])
def train_model(
    dataset_id: str,
    payload: Dict[str, Any] = Body(...),
    version_id: Optional[str] = Query(None),
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> Dict[str, Any]:
    """Trains and evaluates predictive model with feature importance."""
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if ds:
        assert_resource_owner_or_superadmin(db, ds.user_id, current_user, "dataset")
    try:
        df = DatasetService.get_dataframe(dataset_id, version_id=version_id, db=db)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    target = payload.get("target_column")
    algo = payload.get("algorithm", "auto")
    features = payload.get("features")

    if not target:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing required 'target_column'")

    try:
        return MLService.train_and_evaluate(df, target, algorithm=algo, feature_cols=features)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.post("/query", response_model=QueryResponse)
@router.post("/datasets/{dataset_id}/query", response_model=QueryResponse)
def execute_natural_language_query(
    payload: NaturalLanguageQueryRequest,
    dataset_id: Optional[str] = None,
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> QueryResponse:
    """Executes an autonomous multi-agent natural-language analytical investigation."""
    ds_id = dataset_id or payload.dataset_id
    if not ds_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="dataset_id required")
    ds = db.query(Dataset).filter(Dataset.id == ds_id).first()
    if ds:
        assert_resource_owner_or_superadmin(db, ds.user_id, current_user, "dataset")
    try:
        df = DatasetService.get_dataframe(ds_id, version_id=payload.dataset_version_id, db=db)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    ds = db.query(Dataset).filter(Dataset.id == ds_id).first()
    ds_name = ds.name if ds else "Dataset"
    v_id = payload.dataset_version_id or (ds.current_version_id if ds else "v1")

    return orchestrator.execute_workflow(
        df=df,
        objective=payload.query,
        dataset_id=ds_id,
        version_id=v_id,
        dataset_name=ds_name,
        auto_all=payload.auto_execute_all,
    )


@router.get("/evaluation", response_model=Dict[str, Any])
@router.get("/benchmarks/evaluate", response_model=Dict[str, Any])
@router.get("/benchmark", response_model=Dict[str, Any])
def run_evaluation_benchmark(
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> Dict[str, Any]:
    """Runs the empirical benchmark evaluation harness comparing AURA vs Baseline."""
    return EvaluationHarness.run_benchmark_suite()


@router.get("/reports", response_model=List[Dict[str, Any]])
def list_reports(
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> List[Dict[str, Any]]:
    """Lists all sealed executive analytics reports in the vault."""
    vault_reports_dir = str(settings.effective_vault_reports_dir)
    if not os.path.exists(vault_reports_dir):
        return []

    reports = []
    for fname in os.listdir(vault_reports_dir):
        if fname.endswith(".json"):
            report_path = os.path.join(vault_reports_dir, fname)
            try:
                with open(report_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    reports.append({
                        "report_id": data.get("report_id", fname.replace(".json", "")),
                        "title": data.get("title", "Executive Analytics Report"),
                        "generated_at": data.get("generated_at"),
                        "objective": data.get("objective", ""),
                        "data_health": data.get("data_health", {}),
                        "document_sha256_seal": data.get("document_sha256_seal", ""),
                        "download_url": data.get("download_url", f"/api/v1/analytics/reports/{fname.replace('.json', '')}/download"),
                    })
            except Exception:
                continue

    # Sort descending by generated_at
    reports.sort(key=lambda r: r.get("generated_at") or "", reverse=True)
    return reports


_SAFE_REPORT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def _resolve_safe_report_path(report_id: str, ext: str) -> Path:
    if not _SAFE_REPORT_ID_RE.match(report_id or ""):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid report identifier")
    base_dir = Path(str(settings.effective_vault_reports_dir)).resolve()
    target = (base_dir / f"{report_id}.{ext}").resolve()
    if not target.is_relative_to(base_dir):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid report path")
    return target


@router.get("/reports/{report_id}")
def get_report_artifact(
    report_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user),
) -> Dict[str, Any]:
    """Fetches a sealed executive report artifact by ID."""
    json_path = _resolve_safe_report_path(report_id, "json")
    if not json_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report artifact not found")

    with open(json_path, "r", encoding="utf-8") as f:
        return json.load(f)


@router.get("/reports/{report_id}/download")
def download_report_markdown(
    report_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """Downloads sealed executive report artifact as Markdown."""
    from fastapi.responses import FileResponse
    md_path = _resolve_safe_report_path(report_id, "md")
    if not md_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report artifact not found")

    return FileResponse(md_path, media_type="text/markdown", filename=f"{report_id}.md")

