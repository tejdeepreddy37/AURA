"""
AURA Mission 11: Enterprise SQL & Relational Intelligence API Router
Provides REST endpoints for:
1. POST /collections - Register a relational multi-table collection
2. GET /collections/{collection_id} - Inspect collection schema and tables
3. GET /collections/{collection_id}/relationships - Retrieve discovered relationships
4. POST /collections/{collection_id}/query/generate - Generate explainable SQL for a question
5. POST /collections/{collection_id}/query/validate - Validate SQL through 9-stage pipeline
6. POST /collections/{collection_id}/query/execute - Safe read-only execution in isolated sandbox
7. GET /collections/{collection_id}/opportunities - Discover cross-table investigation opportunities
"""
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Body
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session as DbSession

from app.core.database import get_db
from app.core.auth_deps import get_optional_current_user
from app.models.auth import User
from app.schemas.relational import (
    RelationalCollection,
    RelationalCollectionCreate,
    InferredRelationship,
    GeneratedSQLQuery,
    SQLValidationResult,
    SQLExecutionResult,
    SQLResultInterpretation,
)
from app.schemas.discovery import InvestigationOpportunity
from app.services.relational_collection_service import RelationalCollectionService
from app.services.sql_intelligence_engine import SQLIntelligenceEngine
from app.services.discovery_intelligence_engine import DiscoveryIntelligenceEngine
from app.services.dataset_service import DatasetService

router = APIRouter()


class QueryGenerateRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=500)
    preferred_tables: Optional[List[str]] = None
    aggregation_intent: Optional[str] = None


class QueryValidateRequest(BaseModel):
    sql: str = Field(..., min_length=5, max_length=5000)


class QueryExecuteRequest(BaseModel):
    sql: str = Field(..., min_length=5, max_length=5000)
    query_id: Optional[str] = None
    max_rows: Optional[int] = Field(500, ge=1, le=1000)


@router.post("/collections", response_model=RelationalCollection, status_code=status.HTTP_201_CREATED)
def create_relational_collection_endpoint(
    payload: RelationalCollectionCreate,
    db: DbSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """Creates and indexes a multi-table relational collection from existing datasets."""
    tables_data = []
    overrides = payload.table_name_overrides or {}

    for ds_id in payload.dataset_ids:
        # Load active dataframe and dataset version
        try:
            ver = DatasetService.get_active_version(db, ds_id)
            if not ver:
                raise HTTPException(status_code=404, detail=f"Dataset '{ds_id}' has no active version.")
            df = DatasetService.get_dataframe_by_version_id(db, ver.id)
            t_name = overrides.get(ds_id) or ver.filename.rsplit(".", 1)[0].replace("-", "_").replace(" ", "_")
            tables_data.append((df, t_name, ds_id, ver.id))
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed loading dataset '{ds_id}': {e}")

    collection = RelationalCollectionService.create_collection(
        name=payload.name,
        tables_data=tables_data,
        description=payload.description,
    )
    return collection


@router.get("/collections/{collection_id}", response_model=RelationalCollection)
def get_collection_endpoint(
    collection_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """Retrieves schema definitions, column profiles, and discovered relationships for a collection."""
    col = RelationalCollectionService.get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail=f"Relational collection '{collection_id}' not found.")
    return col


@router.get("/collections/{collection_id}/relationships", response_model=List[InferredRelationship])
def get_collection_relationships_endpoint(
    collection_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """Returns candidate relationships discovered across tables with empirical evidence and confidence scores."""
    col = RelationalCollectionService.get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail=f"Relational collection '{collection_id}' not found.")
    return col.inferred_relationships


@router.post("/collections/{collection_id}/query/generate", response_model=GeneratedSQLQuery)
def generate_query_endpoint(
    collection_id: str,
    payload: QueryGenerateRequest,
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """Generates an explainable, read-only SQL query grounded in collection schema and relationships."""
    col = RelationalCollectionService.get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail=f"Relational collection '{collection_id}' not found.")

    return SQLIntelligenceEngine.generate_query(
        question=payload.question,
        collection=col,
        preferred_tables=payload.preferred_tables,
        aggregation_intent=payload.aggregation_intent,
    )


@router.post("/collections/{collection_id}/query/validate", response_model=SQLValidationResult)
def validate_query_endpoint(
    collection_id: str,
    payload: QueryValidateRequest,
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """Evaluates an SQL query against the strict 9-stage read-only security and structural pipeline."""
    col = RelationalCollectionService.get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail=f"Relational collection '{collection_id}' not found.")

    return SQLIntelligenceEngine.validate_sql(payload.sql, col)


@router.post("/collections/{collection_id}/query/execute", response_model=SQLExecutionResult)
def execute_query_endpoint(
    collection_id: str,
    payload: QueryExecuteRequest,
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """
    Safely executes a read-only SQL query inside an isolated in-memory sandbox.
    100% isolated from aura.db. Returns execution rows, summary, and SHA-256 seal.
    """
    col = RelationalCollectionService.get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail=f"Relational collection '{collection_id}' not found.")

    table_dfs = RelationalCollectionService.get_collection_dataframes(collection_id)
    if not table_dfs:
        raise HTTPException(status_code=400, detail="Table dataframes for collection are unavailable.")

    try:
        return SQLIntelligenceEngine.execute_query_safe(
            sql=payload.sql,
            collection=col,
            table_dfs=table_dfs,
            query_id=payload.query_id,
            max_rows=payload.max_rows or 500,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except TimeoutError as e:
        raise HTTPException(status_code=408, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/collections/{collection_id}/opportunities", response_model=List[InvestigationOpportunity])
def get_relational_opportunities_endpoint(
    collection_id: str,
    max_opportunities: int = 5,
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """Discovers empirical cross-table investigation opportunities across inferred relationships."""
    col = RelationalCollectionService.get_collection(collection_id)
    if not col:
        raise HTTPException(status_code=404, detail=f"Relational collection '{collection_id}' not found.")

    table_dfs = RelationalCollectionService.get_collection_dataframes(collection_id)
    if not table_dfs:
        return []

    return DiscoveryIntelligenceEngine.generate_relational_opportunities(
        collection=col,
        table_dfs=table_dfs,
        max_opportunities=max_opportunities,
    )
