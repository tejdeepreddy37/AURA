"""
AURA Machine Learning & Explainability Service
Trains, evaluates, and explains scikit-learn models with strict train/test isolation,
stratified partitioning, and zero-leakage pipeline preprocessing.
"""
from typing import Dict, Any, List, Optional, Tuple
import logging
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split, cross_val_score, KFold, StratifiedKFold
from sklearn.ensemble import (
    RandomForestClassifier, RandomForestRegressor,
    GradientBoostingClassifier, GradientBoostingRegressor
)
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.cluster import KMeans
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OrdinalEncoder, LabelEncoder
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    confusion_matrix, mean_squared_error, r2_score, mean_absolute_error
)

logger = logging.getLogger("aura.ml_service")


class MLService:

    @classmethod
    def prepare_data(
        cls,
        df: pd.DataFrame,
        target_col: str,
        feature_cols: Optional[List[str]] = None
    ) -> Tuple[pd.DataFrame, np.ndarray, bool, List[str], List[str], List[str], List[str]]:
        """
        Extracts raw feature matrix X and target vector y without fitting global preprocessors.
        Guarantees that train/test isolation is preserved by returning un-imputed features.
        
        Returns:
            (X_df, y, is_classification, target_classes, avail_features, num_features, cat_features)
        """
        if target_col not in df.columns:
            raise KeyError(f"Target column '{target_col}' not found in dataset.")

        clean_df = df.dropna(subset=[target_col]).copy()
        if len(clean_df) < 10:
            raise ValueError("Dataset has fewer than 10 valid rows for predictive modeling.")

        y_raw = clean_df[target_col]

        # Determine task type
        is_classification = False
        if pd.api.types.is_bool_dtype(y_raw) or pd.api.types.is_object_dtype(y_raw) or y_raw.nunique() <= 10:
            is_classification = True

        if is_classification:
            if y_raw.nunique() < 2:
                raise ValueError(
                    f"Target column '{target_col}' contains only a single unique class. "
                    "Classification requires at least 2 distinct classes."
                )
            le = LabelEncoder()
            y = le.fit_transform(y_raw.astype(str))
            target_classes = [str(c) for c in le.classes_]
        else:
            y = pd.to_numeric(y_raw, errors="coerce").fillna(y_raw.mean()).values
            target_classes = []

        # Feature selection: quarantine entity IDs and target column
        id_tokens = {"id", "uuid", "guid", "ssn", "account", "key"}
        def is_id_column(col: str) -> bool:
            cl = col.lower()
            return cl.endswith(("_id", "id", "uuid")) or any(t in cl.split("_") for t in id_tokens)

        if feature_cols:
            avail_features = [c for c in feature_cols if c in clean_df.columns and c != target_col]
        else:
            avail_features = [
                c for c in clean_df.columns
                if c != target_col
                and not is_id_column(c)
                and clean_df[c].nunique() > 1
                and (pd.api.types.is_numeric_dtype(clean_df[c]) or clean_df[c].nunique() < len(clean_df))
            ]

        if not avail_features:
            avail_features = [
                c for c in clean_df.columns
                if c != target_col and not is_id_column(c) and clean_df[c].nunique() > 1
            ]

        # Deterministic feature ordering
        avail_features.sort()
        X_df = clean_df[avail_features].copy()

        num_features = [c for c in avail_features if pd.api.types.is_numeric_dtype(X_df[c])]
        cat_features = [c for c in avail_features if c not in num_features]

        return X_df, y, is_classification, target_classes, avail_features, num_features, cat_features

    @classmethod
    def build_preprocessor(
        cls,
        num_features: List[str],
        cat_features: List[str]
    ) -> ColumnTransformer:
        """
        Constructs an isolated ColumnTransformer to fit ONLY on training data.
        Numeric columns: median imputation.
        Categorical columns: constant imputation ('missing') + ordinal encoding with unknown handling.
        """
        transformers = []
        if num_features:
            transformers.append(
                ("num", SimpleImputer(strategy="median"), num_features)
            )
        if cat_features:
            cat_pipe = Pipeline([
                ("imputer", SimpleImputer(strategy="constant", fill_value="missing")),
                ("encoder", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1))
            ])
            transformers.append(("cat", cat_pipe, cat_features))

        return ColumnTransformer(transformers=transformers, remainder="drop")

    @classmethod
    def train_and_evaluate(
        cls,
        df: pd.DataFrame,
        target_col: str,
        algorithm: str = "auto",
        feature_cols: Optional[List[str]] = None,
        test_size: float = 0.2,
    ) -> Dict[str, Any]:
        """
        Trains and evaluates an ML model with strict train/test isolation:
        1. Raw train/test split (stratified for classification when feasible).
        2. Preprocessing is fitted ONLY on training data.
        3. Cross-validation runs strictly inside training partition with per-fold preprocessing.
        4. Final evaluation is conducted on the untouched holdout test partition.
        """
        (
            X, y, is_classification, target_classes,
            feature_names, num_features, cat_features
        ) = cls.prepare_data(df, target_col, feature_cols)

        # 1. Stratified train/test split for classification (with graceful fallback)
        stratify_y = None
        stratification_applied = False
        stratification_status = "NOT_APPLICABLE_REGRESSION"

        if is_classification:
            # Check if all classes have at least 2 instances for stratification
            class_counts = pd.Series(y).value_counts()
            min_count = class_counts.min()
            n_classes = len(class_counts)
            min_test_needed = n_classes

            if min_count >= 2 and int(len(y) * test_size) >= min_test_needed:
                stratify_y = y
                stratification_applied = True
                stratification_status = "STRATIFIED_CLASSIFICATION"
            else:
                stratify_y = None
                stratification_applied = False
                stratification_status = f"FALLBACK_UNSTRATIFIED (min_class_count={min_count} < 2 or test_size too small)"

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=test_size, random_state=42, shuffle=True, stratify=stratify_y
        )

        algo_lower = algorithm.lower()
        if is_classification:
            task_type = "CLASSIFICATION"
            if "gradient" in algo_lower:
                base_estimator = GradientBoostingClassifier(n_estimators=100, random_state=42)
                selected_algo = "GradientBoostingClassifier"
            elif "logistic" in algo_lower:
                base_estimator = LogisticRegression(max_iter=500, random_state=42)
                selected_algo = "LogisticRegression"
            else:
                base_estimator = RandomForestClassifier(n_estimators=100, random_state=42)
                selected_algo = "RandomForestClassifier"
        else:
            task_type = "REGRESSION"
            if "gradient" in algo_lower:
                base_estimator = GradientBoostingRegressor(n_estimators=100, random_state=42)
                selected_algo = "GradientBoostingRegressor"
            elif "ridge" in algo_lower:
                base_estimator = Ridge(random_state=42)
                selected_algo = "Ridge"
            else:
                base_estimator = RandomForestRegressor(n_estimators=100, random_state=42)
                selected_algo = "RandomForestRegressor"

        # 2. Build full pipeline with preprocessing
        preprocessor = cls.build_preprocessor(num_features, cat_features)
        pipeline = Pipeline(steps=[
            ("preprocessor", preprocessor),
            ("model", base_estimator)
        ])

        # 3. Cross-Validation: Evaluated STRICTLY on X_train (holdout X_test is never touched)
        # Per-fold preprocessing is ensured by the Pipeline inside cross_val_score
        n_train = len(X_train)
        cv_splits = min(5, max(2, n_train // 5))

        if is_classification and stratification_applied:
            train_class_counts = pd.Series(y_train).value_counts()
            if train_class_counts.min() >= cv_splits:
                cv_scheme = StratifiedKFold(n_splits=cv_splits, shuffle=True, random_state=42)
            else:
                cv_scheme = KFold(n_splits=cv_splits, shuffle=True, random_state=42)
        else:
            cv_scheme = KFold(n_splits=cv_splits, shuffle=True, random_state=42)

        try:
            cv_scores = cross_val_score(pipeline, X_train, y_train, cv=cv_scheme)
            cv_mean = float(np.mean(cv_scores))
            cv_std = float(np.std(cv_scores))
        except Exception as e:
            logger.warning(f"Cross-validation warning: {e}")
            cv_scores = np.array([])
            cv_mean = 0.0
            cv_std = 0.0

        # 4. Fit pipeline strictly on X_train
        pipeline.fit(X_train, y_train)

        # 5. Evaluate strictly on unseen holdout X_test
        y_pred = pipeline.predict(X_test)

        if is_classification:
            acc = float(accuracy_score(y_test, y_pred))
            prec = float(precision_score(y_test, y_pred, average="weighted", zero_division=0))
            rec = float(recall_score(y_test, y_pred, average="weighted", zero_division=0))
            f1 = float(f1_score(y_test, y_pred, average="weighted", zero_division=0))
            cm = confusion_matrix(y_test, y_pred).tolist()

            metrics = {
                "accuracy": round(acc, 4),
                "precision": round(prec, 4),
                "recall": round(rec, 4),
                "f1_score": round(f1, 4),
                "cv_score_mean": round(cv_mean, 4),
                "cv_score_std": round(cv_std, 4),
                "cv_scores": [round(float(s), 4) for s in cv_scores],
                "confusion_matrix": cm,
                "classes": target_classes,
                "test_sample_size": len(y_test),
                "stratification_status": stratification_status,
                "data_leakage_prevented": True,
                "cv_isolated_to_train": True,
            }
        else:
            mse = float(mean_squared_error(y_test, y_pred))
            rmse = float(np.sqrt(mse))
            mae = float(mean_absolute_error(y_test, y_pred))
            r2 = float(r2_score(y_test, y_pred))

            metrics = {
                "r2_score": round(r2, 4),
                "rmse": round(rmse, 4),
                "mae": round(mae, 4),
                "mse": round(mse, 4),
                "cv_score_mean": round(cv_mean, 4),
                "cv_score_std": round(cv_std, 4),
                "cv_scores": [round(float(s), 4) for s in cv_scores],
                "test_sample_size": len(y_test),
                "stratification_status": stratification_status,
                "data_leakage_prevented": True,
                "cv_isolated_to_train": True,
            }

        # 6. Extract Feature Importances from fitted pipeline model
        fitted_model = pipeline.named_steps["model"]
        transformed_feature_names = num_features + cat_features

        feature_importances = []
        if hasattr(fitted_model, "feature_importances_"):
            importances = fitted_model.feature_importances_
            for name, imp in sorted(zip(transformed_feature_names, importances), key=lambda x: x[1], reverse=True):
                feature_importances.append({
                    "feature": name,
                    "importance": round(float(imp), 4),
                    "importance_pct": round(float(imp) * 100, 2),
                })
        elif hasattr(fitted_model, "coef_"):
            coefs = np.abs(fitted_model.coef_).flatten() if hasattr(fitted_model.coef_, "flatten") else np.abs(fitted_model.coef_)
            total_coef = sum(coefs) if sum(coefs) > 0 else 1.0
            for name, imp in sorted(zip(transformed_feature_names, coefs), key=lambda x: x[1], reverse=True):
                feature_importances.append({
                    "feature": name,
                    "importance": round(float(imp), 4),
                    "importance_pct": round(float(imp / total_coef) * 100, 2),
                })

        return {
            "target_column": target_col,
            "task_type": task_type,
            "algorithm": selected_algo,
            "train_samples": len(X_train),
            "test_samples": len(X_test),
            "random_state": 42,
            "train_indices": [int(idx) for idx in X_train.index.tolist()],
            "test_indices": [int(idx) for idx in X_test.index.tolist()],
            "test_predictions": [
                {
                    "row_index": int(idx),
                    "actual": int(yt) if is_classification else float(yt),
                    "predicted": int(yp) if is_classification else float(yp),
                }
                for idx, yt, yp in zip(X_test.index, y_test, y_pred)
            ],
            "features_used": feature_names,
            "metrics": metrics,
            "feature_importances": feature_importances,
            "provenance": (
                f"Trained {selected_algo} inside zero-leakage Pipeline on {len(X_train)} samples with "
                f"{round(test_size*100)}% holdout test validation ({stratification_status}, Seed 42)"
            ),
        }
