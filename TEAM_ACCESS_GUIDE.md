# AURA Team Access, Provisioning & Evaluation Handover Guide

## 1. Access URLs *(Populate with actual assigned URLs after Phase 8 deployment)*
- **Frontend URL**: *(Pending Vercel deployment — target: `https://aura-ai.vercel.app`)*
- **Backend Health URL**: *(Pending Render deployment — target: `https://aura-ai-api.onrender.com/health`)*
- **GitHub Repository**: *(Pending owner push — target: `https://github.com/tejdeepreddy/AURA`)*

---

## 2. How the Administrator Provisions Teammate Accounts
In production (`ENVIRONMENT=production`), public self-registration (`ALLOW_PUBLIC_REGISTRATION=false`) and anonymous access (`ALLOW_ANONYMOUS_ACCESS=false`) are **disabled**.

The `SUPER_ADMIN` provisions teammate accounts using AURA's existing Governance & RBAC system:
1. Sign in as `SUPER_ADMIN`.
2. Navigate to **Governance -> User Management** (backed by `POST /api/v1/governance/users`, `create_team_member` in `backend/app/api/v1/governance.py`).
3. Create each teammate account with their email, display name, temporary password, and a **least-privilege role**.
4. Instruct teammates to sign in and change their temporary password immediately.

### Recommended Least-Privilege Roles
| Role | Access Scope | Recommended For |
|---|---|---|
| `VIEWER` | Read-only access to datasets, investigations, and execution traces | External reviewers & stakeholders evaluating existing results |
| `ANALYST` | Full data science, dataset upload, SQL queries, cleaning, ML, and investigation execution | Analytical teammates testing workflows end-to-end |
| `DECISION_MAKER` | Read, decision modeling, executive reporting, and agent queries | Product/business reviewers |
| `OPERATOR` | Operational incident response, investigation, and recovery execution | Ops/reliability reviewers |
| `SUPER_ADMIN` | Full unrestricted platform administration & RBAC | **Project Owner only** (do not assign to all teammates) |

---

## 3. Known Limitations for Reviewers
1. **Render Free Cold Starts**: The backend spins down after 15 minutes of inactivity; the first request after idle takes ~30–60 seconds while the container and Neon PostgreSQL wake up.
2. **Legacy Partial Dataset (`ecommerce_customer_sales.csv`)**: Version `dsv_59b60be4deca` contains 100 of 354 recorded rows and is explicitly marked `PARTIAL` with caveats in Data Workspace and Decision Briefs.
3. **Continuous Intelligence UI Coverage**: Backend APIs (`/api/v1/continuous-intelligence/*`) and frontend TypeScript bindings are implemented, while dedicated standalone Continuous Intelligence UI views are not yet wired into the sidebar.
4. **Zero-LLM Deterministic Engine**: All analytical planning, SQL generation, and synthesis run deterministically without external LLM calls.

---

## 4. Structured Teammate Feedback Template

Please evaluate the live application and share feedback across these 9 areas:

1. **Navigation and Usability**: Are the 6 primary sidebar workspaces clear and easy to navigate? Any broken links or confusing transitions?
2. **Data Workspace**: How intuitive is dataset upload, profiling, quality scoring, and raw preview?
3. **Investigation Workflow**: Is the 6-stage canonical workflow (and 5 canonical agents) understandable and transparent?
4. **Analytical Accuracy and Evidence**: Do findings, evidence seals, limitations, and confidence levels feel grounded and trustworthy?
5. **SQL Experience**: How well does multi-table relational discovery and SQL query validation/execution work?
6. **Continuous Intelligence**: What UI workflows would be most valuable for monitoring dataset version drift and reopening alerts?
7. **Performance and Reliability**: Note any slow page loads, timeouts, or console/network errors.
8. **Missing Functionality**: What capabilities or visualizations are missing for your use case?
9. **Suggested Improvements**: Top 3 highest-impact UX or architectural improvements you recommend.
