"""
AURA Dataset Management Service
Handles CSV and Excel (.xlsx, .xls) uploads, validation, versioning, SHA-256 calculation,
and deterministic DataFrame access.
"""
import io
import os
import uuid
import hashlib
import json
import zipfile
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timezone
import pandas as pd
from sqlalchemy.orm import Session as DbSession

from app.models.dataset import Dataset, DatasetVersion
from app.models.auth import User
from app.core.config import settings
from app.core.json_utils import normalize_for_json, strict_json_dumps


class DatasetService:
    MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB safe limit
    _DATAFRAME_CACHE: Dict[str, pd.DataFrame] = {}

    @classmethod
    def compute_sha256(cls, content_bytes: bytes) -> str:
        return hashlib.sha256(content_bytes).hexdigest()

    @classmethod
    def load_content_to_dataframe(cls, content_bytes: bytes, filename: str) -> pd.DataFrame:
        """Parses CSV or Excel bytes into a clean Pandas DataFrame."""
        if len(content_bytes) > cls.MAX_FILE_SIZE_BYTES:
            raise ValueError(f"File size exceeds maximum allowed limit of {cls.MAX_FILE_SIZE_BYTES // (1024*1024)}MB.")

        safe_filename = os.path.basename(filename or "dataset.csv")
        lower_name = safe_filename.lower()
        if lower_name.endswith(".csv"):
            try:
                decoded = content_bytes.decode("utf-8-sig")
            except UnicodeDecodeError:
                try:
                    decoded = content_bytes.decode("utf-8")
                except UnicodeDecodeError:
                    decoded = content_bytes.decode("latin-1", errors="replace")
            decoded = decoded.replace("\x00", "")
            df = pd.read_csv(io.StringIO(decoded))
        elif lower_name.endswith((".xlsx", ".xls")):
            if lower_name.endswith(".xlsx"):
                if not content_bytes.startswith(b"PK\x03\x04"):
                    raise ValueError("Invalid .xlsx file: missing ZIP container header.")
                try:
                    with zipfile.ZipFile(io.BytesIO(content_bytes)) as zf:
                        total_uncompressed = sum(info.file_size for info in zf.infolist())
                        if total_uncompressed > 150 * 1024 * 1024:
                            raise ValueError("Excel archive exceeds safe uncompressed size limit (150MB).")
                except zipfile.BadZipFile as exc:
                    raise ValueError("Corrupted or invalid .xlsx archive.") from exc
            df = pd.read_excel(io.BytesIO(content_bytes), engine="openpyxl" if lower_name.endswith(".xlsx") else None)
        else:
            raise ValueError("Unsupported file format. Please upload a .csv or .xlsx / .xls file.")

        # Clean column names (strip whitespace)
        df.columns = [str(c).strip() for c in df.columns]
        return df

    @classmethod
    def register_dataset(
        cls,
        db: DbSession,
        content_bytes: bytes,
        filename: str,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        dataset_name: Optional[str] = None,
    ) -> Tuple[Dataset, DatasetVersion, pd.DataFrame]:
        """Registers a raw dataset upload, computes SHA-256, creates Version 1, and caches DataFrame."""
        safe_filename = os.path.basename(filename or "dataset.csv")
        df = cls.load_content_to_dataframe(content_bytes, safe_filename)
        file_hash = cls.compute_sha256(content_bytes)
        file_size = len(content_bytes)
        file_type = "EXCEL" if safe_filename.lower().endswith((".xlsx", ".xls")) else "CSV"

        name = dataset_name or safe_filename.rsplit(".", 1)[0].replace("_", " ").title()

        try:
            ds = Dataset(
                session_id=session_id,
                user_id=user_id,
                name=name,
                filename=safe_filename,
                file_type=file_type,
                file_size_bytes=file_size,
                sha256_hash=file_hash,
            )
            db.add(ds)
            db.flush()

            # Build initial column schema
            cols = []
            for col in df.columns:
                dtype_str = str(df[col].dtype)
                cols.append({
                    "name": col,
                    "dtype": dtype_str,
                    "non_null_count": int(df[col].count()),
                    "null_count": int(df[col].isna().sum()),
                    "unique_count": int(df[col].nunique(dropna=True)),
                })

            # Normalize full records, summary, columns, and lineage for strict JSON persistence
            full_rows = normalize_for_json(df.to_dict(orient="records"))
            cols_normalized = normalize_for_json(cols)

            # Save to parquet vault
            vault_dir = str(settings.effective_vault_datasets_dir)
            os.makedirs(vault_dir, exist_ok=True)
            parquet_path = os.path.join(vault_dir, f"{ds.id}.parquet")
            try:
                df.to_parquet(parquet_path, index=False)
            except Exception:
                pass

            summary_normalized = normalize_for_json({
                "total_rows": len(df),
                "total_columns": len(df.columns),
                "memory_usage_bytes": int(df.memory_usage(deep=True).sum()),
            })
            lineage_normalized = normalize_for_json({
                "source": "upload",
                "filename": safe_filename,
                "parquet_path": parquet_path,
            })

            # Validate strict JSON compliance prior to SQLAlchemy flush
            strict_json_dumps(full_rows)
            strict_json_dumps(summary_normalized)
            strict_json_dumps(lineage_normalized)

            version = DatasetVersion(
                dataset_id=ds.id,
                version_number=1,
                derivation_type="RAW",
                parent_version_id=None,
                row_count=len(df),
                column_count=len(df.columns),
                columns_json=cols_normalized,
                data_json=full_rows,
                summary_json=summary_normalized,
                lineage_metadata_json=lineage_normalized,
                sha256_hash=file_hash,
            )
            db.add(version)
            db.flush()

            ds.current_version_id = version.id
            db.commit()
            db.refresh(ds)
            db.refresh(version)
        except Exception:
            db.rollback()
            raise

        # Cache in memory
        cache_key = f"{ds.id}:{version.id}"
        cls._DATAFRAME_CACHE[cache_key] = df
        cls._DATAFRAME_CACHE[ds.id] = df

        return ds, version, df

    @classmethod
    def get_dataframe(cls, dataset_id: str, version_id: Optional[str] = None, db: Optional[DbSession] = None) -> pd.DataFrame:
        """Retrieves the cached or reconstructed DataFrame for a dataset version."""
        key = f"{dataset_id}:{version_id}" if version_id else dataset_id
        if key in cls._DATAFRAME_CACHE:
            return cls._DATAFRAME_CACHE[key]
        if not version_id and dataset_id in cls._DATAFRAME_CACHE:
            return cls._DATAFRAME_CACHE[dataset_id]

        if db:
            # Reconstruct from DB or Parquet Vault
            v_query = db.query(DatasetVersion).filter(DatasetVersion.dataset_id == dataset_id)
            if version_id:
                v = v_query.filter(DatasetVersion.id == version_id).first()
            else:
                v = v_query.order_by(DatasetVersion.version_number.desc()).first()

            if v:
                parquet_path = (v.lineage_metadata_json or {}).get("parquet_path")
                if parquet_path and os.path.exists(parquet_path):
                    try:
                        df = pd.read_parquet(parquet_path)
                        cls._DATAFRAME_CACHE[key] = df
                        return df
                    except Exception:
                        pass
                if v.data_json:
                    df = pd.DataFrame(v.data_json)
                    cls._DATAFRAME_CACHE[key] = df
                    return df

        raise KeyError(f"Dataset '{dataset_id}' (version '{version_id}') not found in active session memory.")

    @classmethod
    def get_version_completeness(
        cls,
        version: Optional[DatasetVersion],
        df: Optional[pd.DataFrame] = None,
    ) -> Dict[str, Any]:
        """
        Computes explicit dataset completeness metadata comparing recorded
        version row_count against actually available rows (never fabricating missing rows).
        """
        if version is None:
            avail = len(df) if df is not None else 0
            return {
                "expected_row_count": avail,
                "available_row_count": avail,
                "missing_row_count": 0,
                "completeness_ratio": 1.0,
                "is_partial_dataset": False,
                "completeness_status": "COMPLETE",
                "completeness_warning": None,
            }

        expected = int(version.row_count or 0)
        if df is not None:
            available = int(len(df))
        else:
            parquet_path = (version.lineage_metadata_json or {}).get("parquet_path")
            if parquet_path and os.path.exists(parquet_path):
                available = expected
            elif version.data_json is not None:
                available = int(len(version.data_json))
            else:
                available = 0

        is_partial = bool(expected > 0 and available < expected)
        missing = max(0, expected - available) if is_partial else 0
        ratio = round(available / expected, 4) if expected > 0 else 1.0
        warning = (
            f"Partial dataset: only {available} of {expected} recorded rows are available "
            f"({missing} rows missing; no source Parquet file). Analytical findings reflect only the available subset "
            f"and do not represent full-dataset coverage."
            if is_partial
            else None
        )
        return {
            "expected_row_count": expected,
            "available_row_count": available,
            "missing_row_count": missing,
            "completeness_ratio": ratio,
            "is_partial_dataset": is_partial,
            "completeness_status": "PARTIAL" if is_partial else "COMPLETE",
            "completeness_warning": warning,
        }

    @classmethod
    def save_derived_version(
        cls,
        db: DbSession,
        dataset_id: str,
        parent_version_id: str,
        df_transformed: pd.DataFrame,
        derivation_type: str = "CLEANED",
        transformation_summary: Optional[Dict[str, Any]] = None,
    ) -> DatasetVersion:
        """Saves a new reproducible derived version without mutating the parent version."""
        ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if not ds:
            raise KeyError(f"Dataset {dataset_id} not found")

        try:
            max_v = db.query(DatasetVersion).filter(DatasetVersion.dataset_id == dataset_id).count()
            new_version_num = max_v + 1

            cols = []
            for col in df_transformed.columns:
                cols.append({
                    "name": col,
                    "dtype": str(df_transformed[col].dtype),
                    "non_null_count": int(df_transformed[col].count()),
                    "null_count": int(df_transformed[col].isna().sum()),
                    "unique_count": int(df_transformed[col].nunique(dropna=True)),
                })

            full_rows = normalize_for_json(df_transformed.to_dict(orient="records"))
            cols_normalized = normalize_for_json(cols)
            derived_bytes = df_transformed.to_csv(index=False).encode("utf-8")
            derived_hash = cls.compute_sha256(derived_bytes)

            # Save derived parquet to vault
            vault_dir = str(settings.effective_vault_datasets_dir)
            os.makedirs(vault_dir, exist_ok=True)
            parquet_path = os.path.join(vault_dir, f"{dataset_id}_v{new_version_num}.parquet")
            try:
                df_transformed.to_parquet(parquet_path, index=False)
            except Exception:
                pass

            meta = dict(transformation_summary) if transformation_summary else {}
            meta["parquet_path"] = parquet_path
            meta_normalized = normalize_for_json(meta)
            summary_normalized = normalize_for_json({
                "total_rows": len(df_transformed),
                "total_columns": len(df_transformed.columns),
            })

            strict_json_dumps(full_rows)
            strict_json_dumps(summary_normalized)
            strict_json_dumps(meta_normalized)

            new_version = DatasetVersion(
                dataset_id=dataset_id,
                version_number=new_version_num,
                derivation_type=derivation_type,
                parent_version_id=parent_version_id,
                row_count=len(df_transformed),
                column_count=len(df_transformed.columns),
                columns_json=cols_normalized,
                data_json=full_rows,
                summary_json=summary_normalized,
                lineage_metadata_json=meta_normalized,
                sha256_hash=derived_hash,
            )
            db.add(new_version)
            db.flush()

            ds.current_version_id = new_version.id
            db.commit()
            db.refresh(new_version)
        except Exception:
            db.rollback()
            raise

        # Cache in memory
        cls._DATAFRAME_CACHE[f"{dataset_id}:{new_version.id}"] = df_transformed
        cls._DATAFRAME_CACHE[dataset_id] = df_transformed

        return new_version
