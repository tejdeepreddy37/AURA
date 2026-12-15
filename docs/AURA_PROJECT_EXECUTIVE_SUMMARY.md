# AURA — Project Executive Summary

**AURA (Agentic Unified Reasoning Assistance)** is a full-stack analytical intelligence and autonomous investigation platform built with **FastAPI**, **SQLAlchemy** (PostgreSQL in production, SQLite in local dev/test), and **React + TypeScript + Vite**.

## Core Value Proposition
Instead of leaving analysts with raw spreadsheets or ungrounded chatbot text, AURA automates the end-to-end **dataset → intelligence → plan → investigation → evidence → decision** lifecycle:
1. **Reliable Ingestion & Versioning:** Parses CSV and Excel (`.xlsx`/`.xls`) files with strict JSON normalization (`backend/app/core/json_utils.py`), SHA-256 hashing, and immutable `DatasetVersion` lineage.
2. **Dataset Intelligence & Discovery:** Profiles schema, quality, and analytical readiness (`DatasetIntelligenceService`) and surfaces data-grounded opportunities (`DiscoveryIntelligenceEngine`).
3. **Six-Stage Adaptive Investigation:** Plans DAG-validated investigations (`AnalyticalPlanningService`), runs real statistical and zero-leakage ML methods (`AnalyticsService`, `MLService`), checks for contradictions/Simpson's paradox (`AdaptiveInvestigationEngine`), and produces a traceable `DecisionBrief`.
4. **Five Canonical Agents:** `ORCHESTRATOR`, `DATA_INTELLIGENCE`, `ANALYSIS_MODEL_INTELLIGENCE`, `REASONING_DECISION`, and `EVIDENCE_OUTCOME`.
5. **Enterprise Governance & Security:** RBAC (`SUPER_ADMIN`, `ANALYST`, `VIEWER`, `DECISION_MAKER`), public self-registration locked to `ANALYST`, Forgot-Password OTP with `HttpOnly` reset cookie, audit logging, and strict CSP/security headers.
