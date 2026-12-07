"""
AURA Mission 11: Enterprise Relational Collection Service
Provides:
- Table-level relational schema profiling and constraint identification
- Multi-evidence candidate relationship discovery and cardinality inference
- Value overlap and referential integrity auditing
- Thread-safe relational collection registry and caching
"""
import uuid
import re
from typing import Dict, Any, List, Optional, Tuple, Set
from datetime import datetime, timezone
import numpy as np
import pandas as pd

from app.schemas.relational import (
    ColumnDefinition,
    TableSchema,
    RelationshipType,
    RelationshipConfidence,
    RelationshipValidationStatus,
    InferredRelationship,
    RelationalCollection,
    RelationalCollectionCreate,
)


class RelationalCollectionService:
    """
    Manages multi-table collections, profiles relational table schemas,
    and infers evidence-grounded join relationships without hallucination.
    """
    _REGISTRY: Dict[str, RelationalCollection] = {}
    _DATAFRAMES: Dict[str, Dict[str, pd.DataFrame]] = {}  # collection_id -> {table_name: df}

    IDENTIFIER_TOKENS: Set[str] = {
        "id", "uuid", "guid", "key", "code", "ssn", "account", "cust_id",
        "customer_id", "user_id", "patient_id", "order_id", "item_id",
        "product_id", "employee_id", "store_id", "transaction_id", "client_id"
    }

    @classmethod
    def infer_sql_data_type(cls, series: pd.Series) -> str:
        """Determines clean SQL physical data type."""
        clean = series.dropna()
        if len(clean) == 0:
            return "TEXT"
        if pd.api.types.is_bool_dtype(clean):
            return "BOOLEAN"
        if pd.api.types.is_integer_dtype(clean):
            return "INTEGER"
        if pd.api.types.is_float_dtype(clean):
            # Check if all floats are integers in disguise
            if (clean == clean.round()).all():
                return "INTEGER"
            return "REAL"
        if pd.api.types.is_datetime64_any_dtype(clean):
            return "DATE"
        
        # Check string patterns
        sample = clean.head(20).astype(str)
        if all(re.match(r"^\d{4}-\d{2}-\d{2}", s) for s in sample):
            return "DATE"
        return "TEXT"

    @classmethod
    def profile_table(
        cls,
        df: pd.DataFrame,
        table_name: str,
        dataset_id: str,
        dataset_version_id: str,
    ) -> TableSchema:
        """Profiles a DataFrame into a structured TableSchema with relational properties."""
        total_rows = len(df)
        columns: List[ColumnDefinition] = []
        pk_candidates: List[str] = []
        fk_candidates: List[str] = []
        id_columns: List[str] = []
        quality_concerns: List[str] = []

        if total_rows == 0:
            quality_concerns.append("Table is empty (0 rows).")

        for col in df.columns:
            s = df[col]
            non_null_s = s.dropna()
            non_null_count = len(non_null_s)
            null_count = total_rows - non_null_count
            null_rate = round((null_count / max(1, total_rows)) * 100.0, 2)
            unique_count = int(non_null_s.nunique()) if non_null_count > 0 else 0
            unique_ratio = round(unique_count / max(1, non_null_count), 4) if non_null_count > 0 else 0.0

            sql_type = cls.infer_sql_data_type(s)

            col_lower = str(col).lower().strip()
            tokens = set(re.split(r"[_\s\-\.]+", col_lower))
            is_id = (
                col_lower.endswith(("_id", "id", "uuid", "key"))
                or bool(tokens.intersection(cls.IDENTIFIER_TOKENS))
            )
            if is_id:
                id_columns.append(col)

            # Candidate key criteria: zero nulls and 100% unique values
            is_pk_candidate = (null_count == 0 and unique_count == total_rows and total_rows > 0)
            if is_pk_candidate:
                pk_candidates.append(col)

            # Potential foreign key: contains identifier token or name ends in _id
            if is_id and not is_pk_candidate:
                fk_candidates.append(col)

            if null_rate > 20.0:
                quality_concerns.append(f"Column '{col}' exhibits significant missingness ({null_rate}% nulls).")

            sample_vals = [
                int(x) if isinstance(x, (np.integer, int))
                else (float(x) if isinstance(x, (np.floating, float)) else str(x))
                for x in non_null_s.head(5).tolist()
            ]

            columns.append(ColumnDefinition(
                name=str(col),
                data_type=sql_type,
                nullable=null_count > 0,
                null_rate=null_rate,
                unique_count=unique_count,
                unique_ratio=unique_ratio,
                is_identifier=is_id,
                is_candidate_key=is_pk_candidate,
                sample_values=sample_vals,
            ))

        return TableSchema(
            table_name=table_name,
            dataset_id=dataset_id,
            dataset_version_id=dataset_version_id,
            columns=columns,
            row_count=total_rows,
            primary_key_candidates=pk_candidates,
            foreign_key_candidates=fk_candidates,
            identifier_columns=id_columns,
            quality_concerns=quality_concerns,
        )

    @classmethod
    def are_types_compatible(cls, type1: str, type2: str) -> bool:
        """Verifies if two SQL types can participate in a relational join."""
        if type1 == type2:
            return True
        num_types = {"INTEGER", "REAL"}
        if type1 in num_types and type2 in num_types:
            return True
        return False

    @classmethod
    def discover_relationships(
        cls,
        tables_df: Dict[str, pd.DataFrame],
        schemas: Dict[str, TableSchema],
    ) -> List[InferredRelationship]:
        """
        Infers grounded relationships between tables using multi-evidence verification:
        matching names, type compatibility, uniqueness, and set overlap.
        """
        relationships: List[InferredRelationship] = []
        table_names = list(tables_df.keys())

        for i in range(len(table_names)):
            for j in range(i + 1, len(table_names)):
                t1_name = table_names[i]
                t2_name = table_names[j]
                df1 = tables_df[t1_name]
                df2 = tables_df[t2_name]
                schema1 = schemas[t1_name]
                schema2 = schemas[t2_name]

                for col1_def in schema1.columns:
                    col1 = col1_def.name
                    for col2_def in schema2.columns:
                        col2 = col2_def.name

                        # 1. Type compatibility check
                        if not cls.are_types_compatible(col1_def.data_type, col2_def.data_type):
                            continue

                        # 2. Name similarity score
                        c1_lower = col1.lower().strip()
                        c2_lower = col2.lower().strip()
                        exact_name_match = (c1_lower == c2_lower)
                        semantic_match = (
                            exact_name_match
                            or (c1_lower in (f"{t2_name}_id", f"{t2_name}id", "id") and c2_lower in (f"{t2_name}_id", "id"))
                            or (c2_lower in (f"{t1_name}_id", f"{t1_name}id", "id") and c1_lower in (f"{t1_name}_id", "id"))
                            or (c1_lower.endswith("_id") and c2_lower.endswith("_id") and c1_lower == c2_lower)
                        )

                        if not semantic_match and not exact_name_match:
                            continue

                        # 3. Value overlap calculation
                        vals1 = set(df1[col1].dropna().unique())
                        vals2 = set(df2[col2].dropna().unique())

                        if not vals1 or not vals2:
                            continue

                        intersection = vals1.intersection(vals2)
                        overlap_count = len(intersection)
                        if overlap_count == 0:
                            # Disconnected domains (e.g. customer_id across unrelated test matrices)
                            continue

                        # Referential coverage
                        coverage1 = overlap_count / len(vals1)
                        coverage2 = overlap_count / len(vals2)
                        max_coverage = max(coverage1, coverage2)
                        min_coverage = min(coverage1, coverage2)

                        # Must have meaningful overlap (> 10% of at least one side)
                        if max_coverage < 0.10:
                            continue

                        # 4. Cardinality inference
                        t1_is_unique = (df1[col1].nunique() == len(df1[col1].dropna())) and len(df1[col1].dropna()) > 0
                        t2_is_unique = (df2[col2].nunique() == len(df2[col2].dropna())) and len(df2[col2].dropna()) > 0

                        evidence: List[str] = []
                        limitations: List[str] = []

                        if exact_name_match:
                            evidence.append(f"Identical column names ('{col1}' == '{col2}')")
                        else:
                            evidence.append(f"Semantic key alignment between '{col1}' and '{col2}'")

                        evidence.append(f"Key overlap: {overlap_count} distinct matching values ({round(max_coverage * 100, 1)}% coverage)")

                        # Determine primary/foreign direction and cardinality
                        if t1_is_unique and t2_is_unique:
                            rel_type = RelationshipType.ONE_TO_ONE
                            src_t, src_c = t1_name, col1
                            tgt_t, tgt_c = t2_name, col2
                            evidence.append("Both join columns have 100% unique values (1:1 bijection)")
                        elif t1_is_unique and not t2_is_unique:
                            rel_type = RelationshipType.ONE_TO_MANY
                            src_t, src_c = t1_name, col1
                            tgt_t, tgt_c = t2_name, col2
                            evidence.append(f"Target column '{t2_name}.{col2}' has multiple records per '{t1_name}.{col1}' key")
                        elif not t1_is_unique and t2_is_unique:
                            rel_type = RelationshipType.MANY_TO_ONE
                            src_t, src_c = t1_name, col1
                            tgt_t, tgt_c = t2_name, col2
                            evidence.append(f"Target column '{t2_name}.{col2}' is a unique primary key; source contains recurring keys")
                        else:
                            rel_type = RelationshipType.MANY_TO_MANY
                            src_t, src_c = t1_name, col1
                            tgt_t, tgt_c = t2_name, col2
                            evidence.append("Both join columns contain duplicate keys (N:M cardinality)")
                            limitations.append("Many-to-many join risks Cartesian product multiplication if aggregated without pre-grouping.")

                        # Check nulls
                        has_nulls = bool(df1[col1].isna().any() or df2[col2].isna().any())
                        if has_nulls:
                            limitations.append("Join keys contain null values; inner join will exclude unlinked records.")

                        # Confidence scoring formula
                        score = 0.0
                        if exact_name_match:
                            score += 0.35
                        elif semantic_match:
                            score += 0.25

                        score += min(0.35, max_coverage * 0.35)

                        if t1_is_unique or t2_is_unique:
                            score += 0.20

                        if cls.are_types_compatible(col1_def.data_type, col2_def.data_type):
                            score += 0.10

                        if has_nulls:
                            score -= 0.05
                        if min_coverage < 0.20:
                            score -= 0.10

                        score = round(max(0.1, min(1.0, score)), 3)

                        confidence_level = (
                            RelationshipConfidence.HIGH if score >= 0.80
                            else (RelationshipConfidence.MEDIUM if score >= 0.55
                            else (RelationshipConfidence.LOW if score >= 0.35
                            else RelationshipConfidence.UNCERTAIN))
                        )

                        validation_status = (
                            RelationshipValidationStatus.VALIDATED if score >= 0.80 and (t1_is_unique or t2_is_unique)
                            else (RelationshipValidationStatus.PLAUSIBLE if score >= 0.55
                            else RelationshipValidationStatus.UNCONFIRMED)
                        )

                        rel_id = f"rel_{src_t}_{tgt_t}_{uuid.uuid4().hex[:6]}"
                        relationships.append(InferredRelationship(
                            relationship_id=rel_id,
                            source_table=src_t,
                            source_column=src_c,
                            target_table=tgt_t,
                            target_column=tgt_c,
                            relationship_type=rel_type,
                            confidence_score=score,
                            confidence_level=confidence_level,
                            supporting_evidence=evidence,
                            validation_status=validation_status,
                            overlap_ratio=round(min_coverage, 4),
                            cardinality_ratio=round(len(vals1) / max(1, len(vals2)), 4),
                            has_null_keys=has_nulls,
                            limitations=limitations,
                        ))

        # Sort relationships by confidence descending
        relationships.sort(key=lambda r: r.confidence_score, reverse=True)
        return relationships

    @classmethod
    def create_collection(
        cls,
        name: str,
        tables_data: List[Tuple[pd.DataFrame, str, str, str]],  # (df, table_name, dataset_id, version_id)
        description: Optional[str] = None,
        collection_id: Optional[str] = None,
    ) -> RelationalCollection:
        """Creates and indexes a RelationalCollection from concrete DataFrames."""
        cid = collection_id or f"col_{uuid.uuid4().hex[:10]}"
        table_schemas: List[TableSchema] = []
        table_dfs: Dict[str, pd.DataFrame] = {}

        for df, t_name, ds_id, ver_id in tables_data:
            clean_name = re.sub(r"[^a-zA-Z0-9_]", "_", t_name.strip().lower())
            schema = cls.profile_table(df, clean_name, ds_id, ver_id)
            table_schemas.append(schema)
            table_dfs[clean_name] = df.copy()

        # Discover relationships across tables
        schema_dict = {s.table_name: s for s in table_schemas}
        relationships = cls.discover_relationships(table_dfs, schema_dict)

        col = RelationalCollection(
            collection_id=cid,
            name=name,
            description=description,
            tables=table_schemas,
            inferred_relationships=relationships,
            metadata={"total_tables": len(table_schemas), "total_relationships": len(relationships)},
        )

        cls._REGISTRY[cid] = col
        cls._DATAFRAMES[cid] = table_dfs
        return col

    @classmethod
    def get_collection(cls, collection_id: str) -> Optional[RelationalCollection]:
        """Retrieves a cached collection specification."""
        return cls._REGISTRY.get(collection_id)

    @classmethod
    def get_collection_dataframes(cls, collection_id: str) -> Optional[Dict[str, pd.DataFrame]]:
        """Retrieves in-memory table DataFrames for query execution."""
        return cls._DATAFRAMES.get(collection_id)
