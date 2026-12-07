"""
Agent 3: ANALYSIS_MODEL_INTELLIGENCE
Responsible for analytical computations, Power BI chart specs, correlations, and ML model training.
"""
from typing import Dict, Any, List, Optional
import pandas as pd
from app.services.analytics_service import AnalyticsService
from app.services.ml_service import MLService
from app.schemas.agent_execution import AgentIdentifier


class AnalysisModelIntelligenceAgent:
    name: str = AgentIdentifier.ANALYSIS_MODEL_INTELLIGENCE.value
    description: str = "Computes analytical aggregations, KPIs, correlations, and builds predictive models."

    def calculate_kpis(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Calculates headline business KPIs."""
        return AnalyticsService.compute_kpis(df)

    def calculate_aggregation(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: Optional[str] = None,
        agg_func: str = "sum",
        filters: Optional[Dict[str, Any]] = None,
        top_n: int = 20,
    ) -> Dict[str, Any]:
        """Calculates aggregated slice for visual inspection."""
        return AnalyticsService.compute_aggregation(df, x_col, y_col, agg_func, filters, top_n)

    def calculate_correlations(self, df: pd.DataFrame, columns: Optional[List[str]] = None) -> Dict[str, Any]:
        """Calculates Pearson correlation matrix."""
        return AnalyticsService.compute_correlations(df, columns)

    def recommend_charts(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Recommends suitable charts for the dataset."""
        return AnalyticsService.recommend_visualizations(df)

    def train_model(
        self,
        df: pd.DataFrame,
        target_col: str,
        algorithm: str = "auto",
        feature_cols: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Trains and evaluates predictive model with feature importance."""
        return MLService.train_and_evaluate(df, target_col, algorithm=algorithm, feature_cols=feature_cols)

    def get_method_capabilities(self) -> List[Dict[str, Any]]:
        """Returns verified analytical capability inventory."""
        from app.services.analytical_planning_service import AnalyticalPlanningService
        return [m.model_dump() for m in AnalyticalPlanningService.get_capability_inventory()]
