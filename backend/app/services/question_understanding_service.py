"""
AURA Universal Question Understanding Service
Transforms natural-language analytical questions into structured, evidence-grounded
investigation specifications.
- Intent Taxonomy: 10 canonical analytical intents + out of domain
- Multi-evidence variable mapping grounded in Mission 3 Dataset Intelligence
- Subquestion decomposition (method-neutral, dependency-aware)
- Explicit separation of Dataset Readiness vs AURA Implemented Capability
- Causal language detection with scientific observational disclaimers
- Ambiguity detection & suggested clarification formulation
- Thread-safe caching and deterministic execution
"""
import re
import uuid
import time
import threading
from typing import Dict, Any, List, Optional, Set, Tuple
from datetime import datetime, timezone
import pandas as pd

from app.schemas.question_understanding import (
    IntentType,
    MappingType,
    ConfidenceLevel,
    QuestionFeasibilityStatus,
    AmbiguityType,
    VariableMapping,
    Subquestion,
    CausalAssessment,
    AmbiguityAssessment,
    CapabilityReadinessComparison,
    QuestionUnderstandingResponse,
)
from app.schemas.dataset_intelligence import (
    DatasetIntelligenceProfile,
    VariableIntelligence,
    SemanticRole,
    AnalyticalCapabilityType,
    CapabilityStatus,
)
from app.services.dataset_intelligence_service import DatasetIntelligenceService
from app.services.dataset_service import DatasetService


# Canonical Domain Synonyms and Lexical Aliases
DOMAIN_ALIASES: Dict[str, List[str]] = {
    # Customer / Business
    "churn": ["attrition", "leaving", "leave", "abandon", "abandoning", "cancelled", "cancel", "retention", "turnover", "dropped", "lost_customer", "unsubscribe", "quit", "loss"],
    "spend": ["spending", "charges", "charge", "payment", "bill", "billing", "revenue", "cost", "amount", "fee", "price"],
    "tenure": ["duration", "length_of_stay", "months_active", "experience", "seniority", "time_as_customer", "membership_duration"],
    "contract": ["agreement", "plan", "subscription", "terms", "service_type", "tier"],
    "support": ["ticket", "tickets", "complaints", "inquiries", "calls", "contacts", "service_requests"],
    
    # Healthcare
    "readmitted": ["readmission", "repeat_visit", "returned", "relapse", "hospital_return"],
    "admission": ["admitted", "hospital_stay", "inpatient_visit", "admission_date", "visit_date"],
    "systolic": ["blood_pressure", "bp", "hypertension", "systolic_bp", "vitals"],
    "diabetic": ["diabetes", "glucose", "insulin", "blood_sugar", "a1c"],
    "mortality": ["death", "deceased", "survival", "expired"],
    
    # Financial
    "fraud": ["fraudulent", "scam", "suspicious", "anomaly", "chargeback", "unauthorized", "disputed"],
    "balance": ["funds", "account_balance", "liquidity", "savings", "capital"],
    "default": ["delinquency", "arrears", "non_payment", "bad_loan", "charge_off"],
    "transaction": ["trans", "tx", "payment", "transfer", "withdrawal", "deposit"],
    
    # Education
    "graduated": ["graduation", "completion", "degree_earned", "finished", "passed"],
    "gpa": ["grades", "grade_point_average", "score", "academic_performance", "marks"],
    "attendance": ["presence", "days_attended", "absences", "truancy", "participation"],
    "grade_level": ["year", "class", "cohort", "semester", "standard"],
    
    # Agriculture / Environment
    "yield": ["harvest", "crop_yield", "production", "bushels", "output", "biomass"],
    "rainfall": ["precipitation", "rain", "moisture", "water_supply"],
    "fertilizer": ["nutrients", "nitrogen", "phosphorus", "npk", "enrichment"],
    "temperature": ["temp", "degrees", "heat", "climate", "weather_temp"],
    
    # Manufacturing / IoT
    "failure": ["defect", "breakdown", "malfunction", "fault", "downtime", "shutdown"],
    "vibration": ["oscillation", "vibration_rms", "resonance", "jitter"],
    "wear": ["degradation", "erosion", "tool_wear", "fatigue"],
    
    # Retail / Logistics
    "delivery": ["shipping", "transit_time", "dispatch", "fulfillment", "lead_time"],
    "delay": ["late", "tardiness", "overdue", "postponed"],
    "demand": ["sales_volume", "orders", "quantity_sold", "purchases"],
}

# Negation Phrases that Invert or Guard Against Intent Triggering
NEGATION_TOKENS = {
    "not", "no", "never", "without", "excluding", "exclude", "ignore", "except", "instead of", "neither", "nor"
}

# General analytical vocabulary
ANALYTICAL_TERMS = {
    "profile", "quality", "clean", "summary", "stats", "statistics", "kpi", "metric",
    "data", "report", "overview", "describe", "table", "dataset", "column", "row", "rows",
    "predict", "predicting", "prediction", "model", "modeling", "forecast", "forecasting",
    "average", "avg", "mean", "sum", "count", "trend", "trends", "trajectory",
    "distribution", "spread", "highest", "lowest", "top", "breakdown", "correlation", "correlate",
    "outlier", "outliers", "anomaly", "anomalies", "difference", "differ", "compare", "comparison",
    "relationship", "relate", "relates", "related", "factors", "drivers", "clusters", "segments",
    "segmentation", "variance", "patterns", "investigate", "explore", "rate", "rates",
    "cause", "causes", "causing", "causal", "effect", "effects", "impact", "intervention",
    "risk", "leaving", "churn", "attrition", "retention", "fraud", "attendance", "yield", "failure",
    "makes", "users", "clients", "customers", "service"
}

# Out-of-Domain External Non-Analytical Terms
EXTERNAL_UNSUPPORTED_TERMS = {
    "tokyo", "paris", "london", "poem", "poet", "joke", "funny", "football", "soccer",
    "nba", "alien", "spacecraft", "quantum", "crypto", "bitcoin", "ethereum",
    "recipe", "cooking", "translate", "french", "spanish", "german", "movie", "actor"
}


class QuestionUnderstandingService:
    """
    Core engine providing deterministic, dataset-grounded natural language question understanding.
    Translates raw user objectives into formal QuestionUnderstandingResponse specifications.
    """
    _cache: Dict[str, QuestionUnderstandingResponse] = {}
    _cache_lock = threading.Lock()
    _MAX_CACHE_SIZE = 512

    # AURA's currently implemented execution capabilities
    AURA_IMPLEMENTED_CAPABILITIES: Set[str] = {
        "DESCRIPTIVE",
        "COMPARISON",
        "ASSOCIATION",
        "EXPLANATORY_INVESTIGATIVE",
        "PREDICTION",
        "ANOMALY_DETECTION",
        "HYPOTHESIS_TESTING",
        "DATA_QUALITY_ASSESSMENT",
    }

    # Partially or conditionally implemented in AURA execution engine
    AURA_PARTIAL_CAPABILITIES: Set[str] = {
        "SEGMENTATION",       # Subgroup segmentation is implemented; unsupervised clustering is conditional
        "TEMPORAL_TREND",     # Descriptive time trends implemented; formal ARIMA/Prophet forecasting is partial
    }

    # Capabilities structurally present in data science but NOT implemented in AURA execution engine
    AURA_UNIMPLEMENTED_CAPABILITIES: Set[str] = {
        "SURVIVAL_ANALYSIS",          # Cox Proportional Hazards
        "COMPLEX_CAUSAL_DAG",         # Do-calculus / Instrumental Variables
        "REINFORCEMENT_LEARNING",     # Policy optimization
    }

    @classmethod
    def normalize_question(cls, raw: str) -> str:
        """
        Cleans and normalizes natural language questions:
        - Expands common contractions
        - Standardizes punctuation & whitespace
        - Preserves semantic words
        """
        if not raw:
            return ""
        q = raw.strip()
        
        # Contraction expansion
        contractions = [
            (r"\bcan't\b", "cannot"),
            (r"\bwon't\b", "will not"),
            (r"\bdon't\b", "do not"),
            (r"\bdoesn't\b", "does not"),
            (r"\bdidn't\b", "did not"),
            (r"\bisn't\b", "is not"),
            (r"\baren't\b", "are not"),
            (r"\bwasn't\b", "was not"),
            (r"\bweren't\b", "were not"),
            (r"\bhasn't\b", "has not"),
            (r"\bhaven't\b", "have not"),
            (r"\bhadn't\b", "had not"),
            (r"\bwhat's\b", "what is"),
            (r"\bthere's\b", "there is"),
            (r"\bwho's\b", "who is"),
            (r"\blet's\b", "let us"),
            (r"\bit's\b", "it is"),
        ]
        for pattern, replacement in contractions:
            q = re.sub(pattern, replacement, q, flags=re.IGNORECASE)

        # Standardize question symbols and whitespace
        q = re.sub(r"[\t\r\n]+", " ", q)
        q = re.sub(r"\s+", " ", q)
        return q.strip()

    @classmethod
    def detect_intents(cls, normalized_q: str, profile: Optional[DatasetIntelligenceProfile] = None) -> Tuple[IntentType, List[IntentType], List[IntentType], Dict[IntentType, float]]:
        """
        Evaluates evidence scores across all 10 canonical intents + out-of-domain.
        Returns: (primary_intent, secondary_intents, all_detected_intents, score_dict)
        """
        q_lower = normalized_q.lower()
        words = set(re.findall(r"\b[a-zA-Z0-9_-]+\b", q_lower))

        # Check for Out-of-Domain / Non-Analytical terms
        has_external = any(term in words for term in EXTERNAL_UNSUPPORTED_TERMS)
        has_analytical = any(term in words for term in ANALYTICAL_TERMS)
        
        # Check if query matches any column in profile
        has_column_match = False
        if profile and profile.variables:
            col_names = {v.name.lower() for v in profile.variables}
            has_column_match = any(c in q_lower or c.replace("_", " ") in q_lower for c in col_names)
            if not has_column_match:
                for c in col_names:
                    parts = set(c.split("_"))
                    for k, alias_list in DOMAIN_ALIASES.items():
                        if k in parts or any(p in k for p in parts if len(p) >= 3):
                            if any(a in words or f" {a} " in f" {q_lower} " for a in alias_list):
                                has_column_match = True
                                break
                    if has_column_match:
                        break

        if has_external and not has_column_match:
            return (
                IntentType.UNSUPPORTED_OUT_OF_DOMAIN,
                [],
                [IntentType.UNSUPPORTED_OUT_OF_DOMAIN],
                {IntentType.UNSUPPORTED_OUT_OF_DOMAIN: 1.0}
            )

        if not has_analytical and not has_column_match and len(words) > 3:
            # Query has no connection to analytical concepts or dataset columns
            return (
                IntentType.UNSUPPORTED_OUT_OF_DOMAIN,
                [],
                [IntentType.UNSUPPORTED_OUT_OF_DOMAIN],
                {IntentType.UNSUPPORTED_OUT_OF_DOMAIN: 0.9}
            )

        scores: Dict[IntentType, float] = {intent: 0.0 for intent in IntentType}

        # 1. DESCRIPTIVE
        desc_patterns = [
            (r"\bwhat is\b", 0.6), (r"\bhow many\b", 0.7), (r"\bcount\b", 0.6),
            (r"\bsummar(y|ize)\b", 0.8), (r"\bdescribe\b", 0.7), (r"\bdistribution\b", 0.8),
            (r"\baverage\b", 0.7), (r"\bmean\b", 0.7), (r"\bmedian\b", 0.7),
            (r"\bspread\b", 0.5), (r"\boverview\b", 0.8), (r"\brate of\b", 0.6),
            (r"\bprevalence\b", 0.8), (r"\bpercentage of\b", 0.6), (r"\bbreakdown of\b", 0.5)
        ]
        for pat, w in desc_patterns:
            if re.search(pat, q_lower):
                scores[IntentType.DESCRIPTIVE] += w

        # 2. COMPARISON
        comp_patterns = [
            (r"\bcompare\b", 0.9), (r"\bcomparison\b", 0.9), (r"\bdifference\b", 0.8),
            (r"\bdiffer\b", 0.8), (r"\bversus\b", 0.8), (r"\bvs\b", 0.8),
            (r"\bhigher than\b", 0.7), (r"\blower than\b", 0.7), (r"\bbetter than\b", 0.7),
            (r"\bworse than\b", 0.7), (r"\bacross (regions|groups|categories|contracts|tiers|segments|soil|grade)\b", 0.85),
            (r"\bby (contract|region|category|department|gender|tier|segment|soil)\b", 0.75),
            (r"\bgrouped by\b", 0.8), (r"\bwhich (group|category|region|segment)\b", 0.7)
        ]
        for pat, w in comp_patterns:
            if re.search(pat, q_lower):
                scores[IntentType.COMPARISON] += w

        # 3. ASSOCIATION
        assoc_patterns = [
            (r"\bassociated with\b", 0.9), (r"\bcorrelated with\b", 0.9), (r"\bcorrelation\b", 0.9),
            (r"\brelationship between\b", 0.85), (r"\blinked to\b", 0.85), (r"\brelated to\b", 0.85),
            (r"\brelate(s)? to\b", 0.9), (r"\bhow does .* relate\b", 0.95), (r"\bdoes .* correlate\b", 0.95),
            (r"\bconnect(ed)? to\b", 0.6), (r"\bco-vary\b", 0.8), (r"\bcorrelate\b", 0.85),
            (r"\bassociation between\b", 0.9), (r"\bis [a-zA-Z0-9_]+ related to\b", 0.85)
        ]
        for pat, w in assoc_patterns:
            if re.search(pat, q_lower):
                scores[IntentType.ASSOCIATION] += w

        # 4. EXPLANATORY_INVESTIGATIVE
        expl_patterns = [
            (r"\bwhy\b", 0.85), (r"\bwhat factors\b", 0.85), (r"\bwhat explains\b", 0.85),
            (r"\bunderstand why\b", 0.9), (r"\binvestigate\b", 0.75), (r"\bdrivers of\b", 0.8),
            (r"\bwhat drives\b", 0.9), (r"\bwhat makes\b", 0.9),
            (r"\breasons for\b", 0.8), (r"\bexplain the difference\b", 0.85), (r"\broot cause\b", 0.7)
        ]
        for pat, w in expl_patterns:
            if re.search(pat, q_lower):
                scores[IntentType.EXPLANATORY_INVESTIGATIVE] += w

        # 5. PREDICTION
        pred_patterns = [
            (r"\bpredict\b", 0.95), (r"\bpredicting\b", 0.95), (r"\bforecast\b", 0.85),
            (r"\blikely to\b", 0.8), (r"\bprobability of\b", 0.85), (r"\bestimate likelihood\b", 0.85),
            (r"\bchance of\b", 0.75), (r"\brisk score\b", 0.8), (r"\bwho will\b", 0.8),
            (r"\b(high|low|fraud|credit|churn|default|failure)?\s*risk\b", 0.9),
            (r"\bwhich .* are at risk\b", 0.85), (r"\bwhich .* exhibit .* risk\b", 0.9),
            (r"\bclassification\b", 0.8), (r"\bregression model\b", 0.8)
        ]
        for pat, w in pred_patterns:
            if re.search(pat, q_lower):
                scores[IntentType.PREDICTION] += w

        # 6. SEGMENTATION
        seg_patterns = [
            (r"\bsegment(s|ation)?\b", 0.9), (r"\bcluster(s|ing)?\b", 0.9),
            (r"\bgroup similar\b", 0.85), (r"\bfind groups\b", 0.8), (r"\bdistinct patterns\b", 0.75),
            (r"\bdistinct profiles\b", 0.8), (r"\bcohorts\b", 0.75), (r"\btypes of customers\b", 0.7)
        ]
        for pat, w in seg_patterns:
            if re.search(pat, q_lower):
                scores[IntentType.SEGMENTATION] += w

        # 7. ANOMALY_DETECTION
        anom_patterns = [
            (r"\banomal(y|ies)\b", 0.95), (r"\boutlier(s)?\b", 0.95), (r"\bunusual\b", 0.8),
            (r"\babnormal\b", 0.85), (r"\birregular\b", 0.8), (r"\bdeviant\b", 0.8),
            (r"\bfraud\b", 0.85), (r"\bexceptional records\b", 0.75), (r"\brare cases\b", 0.75), (r"\bunexpected patterns\b", 0.7)
        ]
        for pat, w in anom_patterns:
            if re.search(pat, q_lower):
                scores[IntentType.ANOMALY_DETECTION] += w

        # 8. TEMPORAL_TREND
        temp_patterns = [
            (r"\btrend\b", 0.85), (r"\bover time\b", 0.9), (r"\btime series\b", 0.9),
            (r"\bmonth over month\b", 0.85), (r"\byear over year\b", 0.85),
            (r"\btrajectory\b", 0.8), (r"\bevolution\b", 0.75), (r"\bhow has .* changed\b", 0.85),
            (r"\bseasonality\b", 0.8), (r"\btime evolution\b", 0.85)
        ]
        for pat, w in temp_patterns:
            if re.search(pat, q_lower):
                scores[IntentType.TEMPORAL_TREND] += w

        # 9. CAUSAL
        causal_patterns = [
            (r"\bcause(s|ing)?\b", 0.95), (r"\bleads to\b", 0.85), (r"\beffect of\b", 0.85),
            (r"\bimpact of\b", 0.8), (r"\bintervention\b", 0.9), (r"\btreatment effect\b", 0.95),
            (r"\breduces because\b", 0.85), (r"\bincreases due to\b", 0.85),
            (r"\bwhat would happen if\b", 0.9), (r"\bdoes .* cause\b", 0.95)
        ]
        for pat, w in causal_patterns:
            if re.search(pat, q_lower):
                scores[IntentType.CAUSAL] += w

        # 10. OPEN_ENDED_EXPLORATION
        explore_patterns = [
            (r"\btell me something interesting\b", 0.95), (r"\bfind insights\b", 0.9),
            (r"\bexplore this data(set)?\b", 0.95), (r"\bwhat should i know\b", 0.9),
            (r"\bdiscover patterns\b", 0.85), (r"\bwhat can you find\b", 0.85),
            (r"\bany interesting findings\b", 0.85)
        ]
        for pat, w in explore_patterns:
            if re.search(pat, q_lower):
                scores[IntentType.OPEN_ENDED_EXPLORATION] += w

        # 11. RELATIONAL_INVESTIGATION
        relational_patterns = [
            (r"\bjoin\b", 0.95), (r"\brelational\b", 0.95),
            (r"\bcross[- ]table\b", 0.95), (r"\bmultiple tables\b", 0.95),
            (r"\bacross tables\b", 0.95), (r"\bforeign key\b", 0.90),
            (r"\btables?\b.*\bcustomers?\b.*\borders?\b", 0.90)
        ]
        for pat, w in relational_patterns:
            if re.search(pat, q_lower):
                scores[IntentType.RELATIONAL_INVESTIGATION] += w

        # Guard against Negation (e.g. "without clustering", "do not predict", "excluding anomalies")
        for neg_word in NEGATION_TOKENS:
            if f"{neg_word} predict" in q_lower or f"{neg_word} forecasting" in q_lower:
                scores[IntentType.PREDICTION] = 0.0
            if f"{neg_word} cluster" in q_lower or f"{neg_word} segment" in q_lower:
                scores[IntentType.SEGMENTATION] = 0.0
            if f"{neg_word} anomaly" in q_lower or f"{neg_word} outlier" in q_lower:
                scores[IntentType.ANOMALY_DETECTION] = 0.0
            if f"{neg_word} compare" in q_lower:
                scores[IntentType.COMPARISON] = 0.0

        # Sort intents by score descending
        sorted_intents = sorted(
            [(intent, score) for intent, score in scores.items() if score > 0.4],
            key=lambda x: x[1],
            reverse=True
        )

        if not sorted_intents:
            # Fallback based on question structure
            if "?" in normalized_q and any(w in words for w in ["what", "how", "who", "which"]):
                sorted_intents = [(IntentType.DESCRIPTIVE, 0.5)]
            else:
                sorted_intents = [(IntentType.EXPLANATORY_INVESTIGATIVE, 0.5)]

        primary_intent = sorted_intents[0][0]
        all_detected = [item[0] for item in sorted_intents]
        secondary_intents = [item[0] for item in sorted_intents[1:] if item[1] >= 0.5]

        return primary_intent, secondary_intents, all_detected, scores

    @classmethod
    def map_variables(
        cls,
        normalized_q: str,
        profile: DatasetIntelligenceProfile
    ) -> Tuple[List[VariableMapping], List[str]]:
        """
        Grounded variable mapping using Mission 3 Dataset Intelligence:
        - Extracts phrases from user question
        - Matches against dataset column names, normalized names, tokens, semantic roles, and domain aliases
        - Quarantines entity identifiers
        - Flags ambiguity when multiple columns compete with similar confidence
        """
        q_lower = normalized_q.lower()
        clean_q = re.sub(r"[^\w\s]", " ", q_lower)
        words = clean_q.split()

        # Build candidate n-grams (1-gram to 3-grams)
        ngrams: List[str] = []
        for n in range(1, 4):
            for i in range(len(words) - n + 1):
                ngrams.append(" ".join(words[i:i+n]))

        mapped_variables: List[VariableMapping] = []
        matched_col_names: Set[str] = set()
        matched_phrases: Set[str] = set()

        # Map each variable from Mission 3 profile
        for v in profile.variables:
            col_name = v.name
            col_lower = col_name.lower()
            col_norm = col_lower.replace("_", " ")

            is_quarantined = (
                v.is_identifier or
                v.primary_role in [
                    SemanticRole.IDENTIFIER,
                    SemanticRole.PRIMARY_KEY_CANDIDATE,
                    SemanticRole.FOREIGN_KEY_CANDIDATE,
                ] or
                (profile.structural_summary and col_name in profile.structural_summary.identifier_columns)
            )

            matched = False
            best_match_type: Optional[MappingType] = None
            best_conf: ConfidenceLevel = ConfidenceLevel.LOW
            evidence: List[str] = []
            matched_phrase = ""

            # 1. Exact Column Name Match
            if col_name in normalized_q:
                matched = True
                best_match_type = MappingType.EXACT_MATCH
                best_conf = ConfidenceLevel.HIGH
                evidence.append(f"exact_case_sensitive_name_match: '{col_name}'")
                matched_phrase = col_name

            # 2. Case-Insensitive Match
            elif col_lower in clean_q or f" {col_lower} " in f" {clean_q} ":
                matched = True
                best_match_type = MappingType.CASE_INSENSITIVE_MATCH
                best_conf = ConfidenceLevel.HIGH
                evidence.append(f"case_insensitive_name_match: '{col_lower}'")
                matched_phrase = col_lower

            # 3. Normalized Name Match (replacing underscores with spaces)
            elif col_norm in clean_q or f" {col_norm} " in f" {clean_q} ":
                matched = True
                best_match_type = MappingType.NORMALIZED_NAME_MATCH
                best_conf = ConfidenceLevel.HIGH
                evidence.append(f"normalized_name_match: '{col_norm}'")
                matched_phrase = col_norm

            # 4. Domain Synonyms & Aliases
            if not matched:
                # Check if column stem matches any domain alias key
                col_parts = set(col_lower.split("_"))
                for alias_key, alias_list in DOMAIN_ALIASES.items():
                    if alias_key in col_parts or any(p in alias_key for p in col_parts if len(p) >= 3):
                        # Check if any user phrase matches this alias list
                        for alias in alias_list:
                            if alias in ngrams or f" {alias} " in f" {clean_q} ":
                                matched = True
                                best_match_type = MappingType.SYNONYM_ALIAS_MATCH
                                best_conf = ConfidenceLevel.HIGH if len(alias) >= 4 else ConfidenceLevel.MODERATE
                                evidence.append(f"domain_synonym_match: user '{alias}' maps to canonical '{alias_key}' in column '{col_name}'")
                                matched_phrase = alias
                                break
                    if matched:
                        break

            # 4b. Token match within column parts (e.g. 'fraud' in 'is_fraud', 'churn' in 'churn_rate')
            if not matched:
                col_parts = [p for p in col_lower.split("_") if len(p) >= 3 and p not in ["the", "is", "of", "num"]]
                for p in col_parts:
                    if p in words or f" {p} " in f" {clean_q} ":
                        matched = True
                        best_match_type = MappingType.SEMANTIC_TOKEN_MATCH
                        best_conf = ConfidenceLevel.HIGH
                        evidence.append(f"token_part_match: column part '{p}' in '{col_name}' matched user query")
                        matched_phrase = p
                        break

            # 5. Semantic Token / Role Match
            if not matched:
                # Check if question mentions monetary/spending terms and column has role MONETARY_FINANCIAL
                if v.primary_role == SemanticRole.MONETARY_FINANCIAL and any(w in words for w in ["spend", "spending", "charges", "revenue", "price", "amount", "paid", "bill"]):
                    matching_tokens = [w for w in ["spend", "spending", "charges", "revenue", "price", "amount", "paid", "bill"] if w in words]
                    token = matching_tokens[0]
                    other_has_token = any(token in other.name.lower() for other in profile.variables if other.name != col_name)
                    if not other_has_token or token in col_lower:
                        matched = True
                        best_match_type = MappingType.SEMANTIC_ROLE_MATCH
                        best_conf = ConfidenceLevel.MODERATE
                        evidence.append(f"semantic_role_match: user mentioned monetary term '{token}' matching role '{v.primary_role.value}'")
                        matched_phrase = token

                # Check if question mentions duration/tenure and column has role DURATION
                elif v.primary_role == SemanticRole.DURATION and any(w in words for w in ["tenure", "duration", "months", "length", "time as"]):
                    matching_tokens = [w for w in ["tenure", "duration", "months", "length", "time as"] if w in clean_q]
                    matched = True
                    best_match_type = MappingType.SEMANTIC_ROLE_MATCH
                    best_conf = ConfidenceLevel.HIGH
                    evidence.append(f"semantic_role_match: user mentioned duration term '{matching_tokens[0]}' matching role '{v.primary_role.value}'")
                    matched_phrase = matching_tokens[0]

                # Check if question mentions date/time and column has role DATE, TIMESTAMP, or TEMPORAL
                elif v.primary_role in [SemanticRole.DATE, SemanticRole.TIMESTAMP, SemanticRole.TEMPORAL] and any(w in words for w in ["date", "day", "month", "year", "timestamp", "admitted", "admission", "transacted"]):
                    matching_tokens = [w for w in ["date", "day", "month", "year", "timestamp", "admitted", "admission", "transacted"] if w in clean_q]
                    matched = True
                    best_match_type = MappingType.SEMANTIC_ROLE_MATCH
                    best_conf = ConfidenceLevel.HIGH
                    evidence.append(f"semantic_role_match: user mentioned calendar term '{matching_tokens[0]}' matching role '{v.primary_role.value}'")
                    matched_phrase = matching_tokens[0]

            if matched and best_match_type:
                # Check for alternative candidates with similar names
                alternatives = [
                    other.name for other in profile.variables
                    if other.name != col_name and (
                        matched_phrase in other.name.lower() or
                        other.name.lower().replace("_", " ") == col_norm
                    )
                ]
                is_ambig = len(alternatives) > 0 and best_match_type not in [
                    MappingType.EXACT_MATCH,
                    MappingType.CASE_INSENSITIVE_MATCH,
                    MappingType.NORMALIZED_NAME_MATCH
                ]

                if is_quarantined:
                    evidence.append("quarantined_identifier_notice: column is an entity key and cannot be used as a predictor")

                mapped_variables.append(
                    VariableMapping(
                        user_phrase=matched_phrase or col_name,
                        matched_variable=col_name,
                        mapping_type=best_match_type,
                        confidence=best_conf,
                        evidence=evidence,
                        alternative_candidates=alternatives,
                        is_ambiguous=is_ambig,
                        semantic_role=v.primary_role.value if v.primary_role else None,
                        is_quarantined_identifier=is_quarantined,
                    )
                )
                matched_col_names.add(col_name)
                if matched_phrase:
                    matched_phrases.add(matched_phrase)

        # Post-filter: If a column matched on an exact/normalized multi-word phrase (e.g. "monthly charges"),
        # remove weaker single-token semantic matches on sub-tokens (e.g. "charges" -> total_charges)
        full_matches = [
            m for m in mapped_variables
            if m.mapping_type in [MappingType.EXACT_MATCH, MappingType.CASE_INSENSITIVE_MATCH, MappingType.NORMALIZED_NAME_MATCH]
            and " " in m.user_phrase
        ]
        if full_matches:
            full_phrases = " ".join([m.user_phrase for m in full_matches])
            filtered_mapped = []
            for m in mapped_variables:
                if (
                    m.mapping_type in [MappingType.SEMANTIC_TOKEN_MATCH, MappingType.SEMANTIC_ROLE_MATCH] and
                    m.user_phrase in full_phrases and
                    m.matched_variable not in [fm.matched_variable for fm in full_matches]
                ):
                    continue
                filtered_mapped.append(m)
            mapped_variables = filtered_mapped

        # Identify unmapped noun/substantive tokens from user query
        unmapped: List[str] = []
        stop_words = {
            "what", "is", "the", "are", "do", "does", "how", "many", "why", "who", "which",
            "and", "or", "in", "on", "at", "to", "for", "with", "from", "by", "about",
            "can", "we", "a", "an", "this", "that", "these", "those", "of", "dataset", "data",
            "between", "across", "over", "time", "investigate", "analyze", "find", "show", "tell"
        }
        for w in words:
            if len(w) >= 4 and w not in stop_words and not any(w in mp for mp in matched_phrases):
                unmapped.append(w)

        return mapped_variables, unmapped

    @classmethod
    def assess_causal_intelligence(cls, normalized_q: str) -> CausalAssessment:
        """
        Distinguishes explicit causal language from observational inquiry:
        - Detects causal keywords and phrases
        - Enforces mandatory scientific limitations
        - Supplies required assumptions for counterfactual causal identification
        """
        q_lower = normalized_q.lower()
        causal_tokens = [
            "cause", "causes", "causing", "leads to", "effect of", "impact of",
            "intervention", "treatment effect", "reduces because", "increases due to",
            "what would happen if", "does .* cause", "driver of", "root cause"
        ]
        
        detected: List[str] = []
        for ct in causal_tokens:
            if re.search(r"\b" + ct + r"\b", q_lower):
                detected.append(ct)

        has_causal = len(detected) > 0

        caveats = [
            "Observational tabular data reflects empirical correlations and associations only.",
            "Observational associations do not establish causal direction or prove counterfactual outcomes.",
            "Unobserved confounders, selection bias, and reverse causality cannot be ruled out without experimental randomization or quasi-experimental design.",
        ]

        assumptions = [
            "Exchangeability (no unmeasured confounding between groups).",
            "Positivity (every individual has non-zero probability of receiving any condition).",
            "Consistency and SUTVA (Stable Unit Treatment Value Assumption; no interference between units).",
            "Correct model specification and temporal ordering (exposure strictly precedes outcome).",
        ]

        return CausalAssessment(
            has_causal_language=has_causal,
            detected_causal_phrases=detected,
            dataset_is_observational=True,
            causal_identification_possible=False,
            can_only_address_via_association=True,
            limitations_and_caveats=caveats,
            required_assumptions_for_causal_inference=assumptions,
        )

    @classmethod
    def decompose_question(
        cls,
        normalized_q: str,
        primary_intent: IntentType,
        secondary_intents: List[IntentType],
        target_col: Optional[str],
        focal_cols: List[str]
    ) -> List[Subquestion]:
        """
        Decomposes compound or multi-intent questions into sequential, dependency-aware subquestions.
        Method-neutral: identifies objectives without pre-committing to specific algorithms.
        """
        subquestions: List[Subquestion] = []
        order = 1

        # Step 1: Baseline Distribution of Outcome or Primary Metrics
        if target_col:
            subquestions.append(
                Subquestion(
                    subquestion_id=f"sq_{order}",
                    question=f"What is the baseline distribution, prevalence, and central tendency of '{target_col}'?",
                    intent=IntentType.DESCRIPTIVE,
                    target_variable=target_col,
                    focal_variables=[target_col],
                    execution_order=order,
                    rationale=f"Establish foundational empirical baseline for outcome variable '{target_col}' before evaluating conditional relationships."
                )
            )
            order += 1
        elif focal_cols:
            subquestions.append(
                Subquestion(
                    subquestion_id=f"sq_{order}",
                    question=f"What are the baseline distributions and summary statistics for key variables ({', '.join(focal_cols[:3])})?",
                    intent=IntentType.DESCRIPTIVE,
                    target_variable=None,
                    focal_variables=focal_cols[:3],
                    execution_order=order,
                    rationale="Establish empirical baseline distributions and check data quality for primary variables."
                )
            )
            order += 1

        # Step 2: Bivariate Association / Correlation
        if target_col and focal_cols:
            pred_cols = [c for c in focal_cols if c != target_col]
            if pred_cols:
                subquestions.append(
                    Subquestion(
                        subquestion_id=f"sq_{order}",
                        question=f"Which focal variables ({', '.join(pred_cols[:4])}) exhibit empirical bivariate associations with '{target_col}'?",
                        intent=IntentType.ASSOCIATION,
                        target_variable=target_col,
                        focal_variables=pred_cols[:4],
                        execution_order=order,
                        rationale="Screen for pairwise relationships and compute standardized effect sizes with statistical significance."
                    )
                )
                order += 1

        # Step 3: Group Comparisons or Subgroup Stratification
        if IntentType.COMPARISON in [primary_intent] + secondary_intents or any("by" in normalized_q.lower() for _ in [1]):
            cat_focal = focal_cols[:2] if focal_cols else []
            subquestions.append(
                Subquestion(
                    subquestion_id=f"sq_{order}",
                    question=f"Do outcomes or metrics significantly differ across discrete categories or segments?",
                    intent=IntentType.COMPARISON,
                    target_variable=target_col,
                    focal_variables=cat_focal,
                    execution_order=order,
                    rationale="Evaluate whether subgroup distributions exhibit statistically meaningful divergence."
                )
            )
            order += 1

        # Step 4: Multivariate Modeling / Risk Ranking (if Predictive or Explanatory)
        if primary_intent in [IntentType.PREDICTION, IntentType.EXPLANATORY_INVESTIGATIVE] or IntentType.PREDICTION in secondary_intents:
            if target_col:
                subquestions.append(
                    Subquestion(
                        subquestion_id=f"sq_{order}",
                        question=f"What is the relative predictive importance and combined explanatory power of features for estimating '{target_col}'?",
                        intent=IntentType.PREDICTION,
                        target_variable=target_col,
                        focal_variables=focal_cols,
                        execution_order=order,
                        rationale="Quantify multivariate feature importance and predictive signal while preventing data leakage."
                    )
                )
                order += 1

        # Step 5: Uncertainty & Opportunity Synthesis
        subquestions.append(
            Subquestion(
                subquestion_id=f"sq_{order}",
                question="What uncertainty bounds, confounding caveats, and actionable investigation opportunities arise from the empirical evidence?",
                intent=IntentType.OPEN_ENDED_EXPLORATION,
                target_variable=target_col,
                focal_variables=focal_cols,
                execution_order=order,
                rationale="Synthesize validated findings with explicit non-causal boundaries and specify required next steps."
            )
        )

        return subquestions

    @classmethod
    def assess_ambiguity(
        cls,
        normalized_q: str,
        primary_intent: IntentType,
        mapped_vars: List[VariableMapping],
        profile: DatasetIntelligenceProfile
    ) -> AmbiguityAssessment:
        """
        Detects ambiguities that hinder unambiguous analytical execution:
        - Multiple candidate columns matching a single user phrase
        - Missing grouping column for comparative questions
        - Missing target for predictive questions on unlabelled data
        - Formulates concrete clarification question when necessary
        """
        # 1. Multiple Candidate Variables
        ambig_mappings = [m for m in mapped_vars if m.is_ambiguous]
        if ambig_mappings:
            m = ambig_mappings[0]
            candidates = [m.matched_variable] + m.alternative_candidates
            return AmbiguityAssessment(
                is_ambiguous=True,
                ambiguity_type=AmbiguityType.MULTIPLE_CANDIDATE_VARIABLES,
                details=f"Phrase '{m.user_phrase}' matches multiple columns: {', '.join(candidates)}.",
                candidate_interpretations=candidates,
                clarification_needed=True,
                suggested_clarification_question=f"Did you mean {m.matched_variable} or one of {', '.join(m.alternative_candidates)} when referencing '{m.user_phrase}'?"
            )

        # 2. Missing Grouping Variable for Comparison
        if primary_intent == IntentType.COMPARISON:
            cat_vars = [
                v.name for v in profile.variables
                if v.primary_role in [SemanticRole.CATEGORICAL, SemanticRole.ORDINAL, SemanticRole.GROUPING_SEGMENT]
                and not v.is_identifier
            ]
            matched_cat = [m.matched_variable for m in mapped_vars if m.matched_variable in cat_vars]
            if not matched_cat and cat_vars:
                return AmbiguityAssessment(
                    is_ambiguous=True,
                    ambiguity_type=AmbiguityType.MISSING_GROUPING_VARIABLE,
                    details="Comparison requested but no specific category or segment column was identified.",
                    candidate_interpretations=cat_vars[:4],
                    clarification_needed=False, # Can proceed with top candidate
                    suggested_clarification_question=f"Which category should be used for grouping? Available columns include: {', '.join(cat_vars[:3])}."
                )

        # 3. Missing Target Variable for Prediction
        if primary_intent == IntentType.PREDICTION:
            if not profile.primary_target_candidate and not mapped_vars:
                return AmbiguityAssessment(
                    is_ambiguous=True,
                    ambiguity_type=AmbiguityType.MISSING_TARGET_VARIABLE,
                    details="Predictive investigation requested, but no clear target variable was found in the dataset.",
                    candidate_interpretations=[],
                    clarification_needed=True,
                    suggested_clarification_question="Which column should serve as the target outcome to predict?"
                )

        return AmbiguityAssessment(
            is_ambiguous=False,
            ambiguity_type=AmbiguityType.NONE,
            details=None,
            candidate_interpretations=[],
            clarification_needed=False,
            suggested_clarification_question=None
        )

    @classmethod
    def evaluate_feasibility_and_readiness(
        cls,
        primary_intent: IntentType,
        mapped_vars: List[VariableMapping],
        profile: DatasetIntelligenceProfile,
        ambiguity: AmbiguityAssessment,
        unmapped: List[str]
    ) -> Tuple[QuestionFeasibilityStatus, str, CapabilityReadinessComparison, List[str], List[str], Optional[str]]:
        """
        Evaluates feasibility by separating:
        1. Dataset suitability/readiness
        2. AURA implemented capability
        3. Question feasibility
        """
        missing_reqs: List[str] = []
        unsupported_aspects: List[str] = []
        alt_formulation: Optional[str] = None

        intent_str = primary_intent.value

        # 1. Out-of-Domain Check
        if primary_intent == IntentType.UNSUPPORTED_OUT_OF_DOMAIN:
            return (
                QuestionFeasibilityStatus.UNSUPPORTED,
                "The question references out-of-domain concepts or external entities not present in this dataset.",
                CapabilityReadinessComparison(
                    dataset_suitable=False,
                    implemented_in_aura=False,
                    readiness_notes="Out-of-domain non-analytical request.",
                    unmet_prerequisites=["Dataset does not contain relevant variables."]
                ),
                unmapped[:5],
                ["External non-analytical query"],
                f"Rephrase the question to examine available dataset columns such as: {', '.join([v.name for v in profile.variables[:4]])}."
            )

        # 2. Implemented Capability Check
        is_implemented = intent_str in cls.AURA_IMPLEMENTED_CAPABILITIES
        is_partial_aura = intent_str in cls.AURA_PARTIAL_CAPABILITIES
        is_unimplemented = intent_str in cls.AURA_UNIMPLEMENTED_CAPABILITIES

        # Check Dataset Suitability for this intent from Mission 3 capabilities
        matching_cap = profile.capability_map.get(intent_str) if profile.capability_map else None
        if not matching_cap and profile.capability_map:
            for k, cap in profile.capability_map.items():
                if intent_str.lower() in k.lower() or k.lower() in intent_str.lower():
                    matching_cap = cap
                    break
        ds_suitable = matching_cap.status in [CapabilityStatus.AVAILABLE, CapabilityStatus.CONDITIONALLY_AVAILABLE] if matching_cap else True
        if matching_cap and matching_cap.blocking_issues:
            missing_reqs.extend(matching_cap.blocking_issues)

        # Evaluate Overall Status
        if ambiguity.clarification_needed and ambiguity.is_ambiguous:
            feasibility_status = QuestionFeasibilityStatus.NEEDS_CLARIFICATION
            notes = f"Ambiguity detected: {ambiguity.details}"
        elif is_unimplemented:
            feasibility_status = QuestionFeasibilityStatus.UNSUPPORTED
            notes = f"AURA does not currently implement an automated execution pathway for {intent_str}."
            unsupported_aspects.append(f"Execution engine lacks implementation for {intent_str}")
        elif not ds_suitable:
            feasibility_status = QuestionFeasibilityStatus.INSUFFICIENT_DATA
            notes = f"Dataset structure does not support {intent_str}: {', '.join(missing_reqs) if missing_reqs else 'Missing required variable types'}"
        elif is_partial_aura:
            feasibility_status = QuestionFeasibilityStatus.PARTIALLY_SUPPORTED
            notes = f"Question is partially supported. AURA can analyze empirical patterns and subgroups, but advanced {intent_str} methods are conditional."
        elif primary_intent == IntentType.OPEN_ENDED_EXPLORATION:
            feasibility_status = QuestionFeasibilityStatus.SUPPORTED
            notes = "Open-ended exploration is fully supported across all dataset variables and discovered opportunities."
        elif not mapped_vars and len(unmapped) > 2:
            feasibility_status = QuestionFeasibilityStatus.PARTIALLY_SUPPORTED
            notes = "Question contains concepts not directly found in column names. AURA can explore general dataset distributions."
            missing_reqs.extend(unmapped[:3])
        else:
            feasibility_status = QuestionFeasibilityStatus.SUPPORTED
            notes = f"Question is fully supported by both dataset structure and AURA analytical execution capabilities."

        # Provide Alternative Supported Formulation if partially supported or unsupported
        if feasibility_status in [QuestionFeasibilityStatus.PARTIALLY_SUPPORTED, QuestionFeasibilityStatus.UNSUPPORTED]:
            if profile.primary_target_candidate:
                alt_formulation = f"Investigate which features are most strongly associated with '{profile.primary_target_candidate.column_name}'."
            else:
                num_vars = [v.name for v in profile.variables if v.primary_role in [SemanticRole.CONTINUOUS, SemanticRole.NUMERIC_MEASUREMENT, SemanticRole.MONETARY_FINANCIAL]]
                if len(num_vars) >= 2:
                    alt_formulation = f"Examine correlations and distribution differences between {num_vars[0]} and {num_vars[1]}."

        readiness_comp = CapabilityReadinessComparison(
            dataset_suitable=ds_suitable,
            implemented_in_aura=is_implemented or is_partial_aura,
            readiness_notes=f"Dataset readiness: {'SUITABLE' if ds_suitable else 'INSUFFICIENT'}. AURA capability: {'IMPLEMENTED' if is_implemented else ('PARTIAL' if is_partial_aura else 'NOT_IMPLEMENTED')}.",
            unmet_prerequisites=missing_reqs
        )

        return feasibility_status, notes, readiness_comp, missing_reqs, unsupported_aspects, alt_formulation

    @classmethod
    def understand_question(
        cls,
        question: str,
        dataset_id: str,
        df: Optional[pd.DataFrame] = None,
        version_id: Optional[str] = None,
        force_refresh: bool = False
    ) -> QuestionUnderstandingResponse:
        """
        Main public API for Universal Question Understanding.
        Transforms raw question into a validated QuestionUnderstandingResponse.
        """
        normalized_q = cls.normalize_question(question)
        cache_key = f"{dataset_id}:{version_id or 'latest'}:{hash(normalized_q)}"

        if not force_refresh:
            with cls._cache_lock:
                if cache_key in cls._cache:
                    return cls._cache[cache_key]

        # 1. Obtain Dataset Intelligence Profile (Mission 3 Grounding)
        if df is None:
            df = DatasetService.get_dataframe(dataset_id, version_id=version_id)
        
        profile = DatasetIntelligenceService.generate_intelligence_profile(
            df=df,
            dataset_id=dataset_id,
            version_id=version_id
        )

        # 2. Multi-Intent Detection
        primary_intent, secondary_intents, all_detected, _ = cls.detect_intents(normalized_q, profile=profile)

        # 3. Variable Mapping
        mapped_vars, unmapped = cls.map_variables(normalized_q, profile)

        # 4. Target Candidate Identification
        target_candidate = None
        target_status = "IDENTIFIED" if profile.primary_target_candidate else "NO_CLEAR_TARGET_IDENTIFIED"

        target_candidates_by_name = {tc.column_name: tc for tc in profile.target_candidates}
        if profile.primary_target_candidate:
            target_candidates_by_name[profile.primary_target_candidate.column_name] = profile.primary_target_candidate

        # 1. Check if any mapped variable matches a target candidate
        matched_target_candidates: List[str] = []
        for m in mapped_vars:
            if m.matched_variable in target_candidates_by_name and not m.is_quarantined_identifier:
                matched_target_candidates.append(m.matched_variable)

        if matched_target_candidates:
            # Check if any mapped candidate is qualified by outcome keywords in the query
            q_clean = normalized_q.lower()
            outcome_scored: List[Tuple[str, float]] = []
            for col in matched_target_candidates:
                score = 1.0
                tc = target_candidates_by_name[col]
                if tc.target_type.value == "BINARY_CLASSIFICATION":
                    score += 0.5
                col_stem = col.split("_")[0]
                if f"{col_stem} outcome" in q_clean or f"outcomes across" in q_clean or "outcome" in q_clean or "risk" in q_clean:
                    score += 0.8
                outcome_scored.append((col, score))
            outcome_scored.sort(key=lambda x: x[1], reverse=True)
            target_candidate = outcome_scored[0][0]

        if not target_candidate and profile.primary_target_candidate:
            # If predictive or explanatory intent, infer primary target
            if primary_intent in [IntentType.PREDICTION, IntentType.EXPLANATORY_INVESTIGATIVE] or IntentType.PREDICTION in secondary_intents:
                target_candidate = profile.primary_target_candidate.column_name

        # 5. Causal Assessment
        causal_assessment = cls.assess_causal_intelligence(normalized_q)

        # 6. Ambiguity Assessment
        ambiguity = cls.assess_ambiguity(normalized_q, primary_intent, mapped_vars, profile)

        # 7. Feasibility and Readiness Evaluation
        feasibility_status, feasibility_notes, readiness_comp, missing_reqs, unsupported_aspects, alt_formulation = (
            cls.evaluate_feasibility_and_readiness(primary_intent, mapped_vars, profile, ambiguity, unmapped)
        )

        # 8. Question Decomposition
        focal_cols = [m.matched_variable for m in mapped_vars if not m.is_quarantined_identifier]
        if not focal_cols and profile.feature_candidates:
            focal_cols = [f.column_name for f in profile.feature_candidates[:4]]

        subquestions = cls.decompose_question(
            normalized_q=normalized_q,
            primary_intent=primary_intent,
            secondary_intents=secondary_intents,
            target_col=target_candidate,
            focal_cols=focal_cols
        )

        # 9. Formulate Objective Summary & Confidence Rationale
        if mapped_vars:
            mapped_str = ", ".join([f"{m.user_phrase} -> {m.matched_variable}" for m in mapped_vars[:3]])
            summary = f"Investigate {primary_intent.value.lower().replace('_', ' ')} regarding {mapped_str}."
        else:
            summary = f"Conduct {primary_intent.value.lower().replace('_', ' ')} on dataset topology."

        confidence = ConfidenceLevel.HIGH
        conf_reasons: List[str] = []
        if mapped_vars:
            conf_reasons.append(f"Mapped {len(mapped_vars)} variable(s) to dataset columns.")
        if primary_intent != IntentType.UNSUPPORTED_OUT_OF_DOMAIN:
            conf_reasons.append(f"Identified primary intent '{primary_intent.value}'.")
        if ambiguity.is_ambiguous:
            confidence = ConfidenceLevel.MODERATE
            conf_reasons.append("Ambiguity detected in column references.")
        if feasibility_status == QuestionFeasibilityStatus.PARTIALLY_SUPPORTED:
            confidence = ConfidenceLevel.MODERATE
            conf_reasons.append("Question contains unmapped concepts.")

        confidence_rationale = "; ".join(conf_reasons) or "Heuristic assessment based on lexical and dataset topology evidence."

        next_rec = "Proceed to analytical planning and hypothesis evaluation."
        if feasibility_status == QuestionFeasibilityStatus.NEEDS_CLARIFICATION:
            next_rec = f"Request user clarification: {ambiguity.suggested_clarification_question or 'Clarify variable references.'}"
        elif feasibility_status == QuestionFeasibilityStatus.UNSUPPORTED:
            next_rec = f"Reject unsupported query. {alt_formulation or 'Rephrase question using available dataset columns.'}"

        resp = QuestionUnderstandingResponse(
            understanding_id=f"und_{uuid.uuid4().hex[:12]}",
            dataset_id=dataset_id,
            version_id=version_id,
            original_question=question,
            normalized_question=normalized_q,
            primary_intent=primary_intent,
            secondary_intents=secondary_intents,
            all_detected_intents=all_detected,
            objective_summary=summary,
            target_candidate=target_candidate,
            target_status=target_status,
            variable_mappings=mapped_vars,
            unmapped_phrases=unmapped[:5],
            subquestions=subquestions,
            feasibility_status=feasibility_status,
            feasibility_notes=feasibility_notes,
            dataset_readiness=readiness_comp,
            missing_requirements=missing_reqs,
            unsupported_aspects=unsupported_aspects,
            alternative_supported_formulation=alt_formulation,
            ambiguity=ambiguity,
            causal_assessment=causal_assessment,
            overall_confidence=confidence,
            confidence_rationale=confidence_rationale,
            next_step_recommendation=next_rec,
            timestamp=datetime.now(timezone.utc).isoformat()
        )

        with cls._cache_lock:
            if len(cls._cache) >= cls._MAX_CACHE_SIZE:
                cls._cache.clear()
            cls._cache[cache_key] = resp

        return resp
