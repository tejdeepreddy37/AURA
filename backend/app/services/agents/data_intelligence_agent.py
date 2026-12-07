"""
Agent 2: DATA_INTELLIGENCE
Responsible for data understanding, profiling, validation, quality auditing,
universal dataset intelligence evaluation, and transformation versioning.
"""
from typing import Dict, Any, List, Optional, Tuple
import pandas as pd
from app.services.profiler_service import ProfilerService
from app.services.cleaning_service import CleaningService
from app.services.dataset_intelligence_service import DatasetIntelligenceService
from app.schemas.dataset_intelligence import DatasetIntelligenceProfile
from app.schemas.agent_execution import AgentIdentifier


class DataIntelligenceAgent:
    name: str = AgentIdentifier.DATA_INTELLIGENCE.value
    description: str = "Understands, validates, profiles data quality, evaluates universal dataset intelligence, and generates reproducible transformations."

    def profile_data(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Profiles dataset, calculates quality score %, detects missing values and outliers."""
        return ProfilerService.profile_dataframe(df)

    def evaluate_universal_intelligence(
        self,
        df: pd.DataFrame,
        dataset_id: str,
        version_id: Optional[str] = None,
        dataset_name: Optional[str] = None,
        sha256_hash: Optional[str] = None
    ) -> DatasetIntelligenceProfile:
        """
        Executes comprehensive multi-evidence dataset intelligence:
        semantic variable roles, structural morphology, data quality dimensions,
        analytical capabilities, target/feature candidates, and analytical opportunities.
        """
        return DatasetIntelligenceService.generate_intelligence_profile(
            df=df,
            dataset_id=dataset_id,
            version_id=version_id,
            dataset_name=dataset_name,
            sha256_hash=sha256_hash
        )

    def recommend_cleaning(self, profile: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Recommends actionable cleaning operations based on profiling diagnostics."""
        return CleaningService.recommend_cleaning_operations(profile)

    def preview_transformations(self, df: pd.DataFrame, operations: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generates before-and-after sample rows for interactive review."""
        return CleaningService.preview_cleaning(df, operations)

    def execute_cleaning(self, df: pd.DataFrame, operations: List[Dict[str, Any]]) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """Applies cleaning operations non-destructively, returning new DataFrame and audit log."""
        return CleaningService.apply_operations(df, operations)
