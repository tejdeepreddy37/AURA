# AURA Zero-Cost Public Deployment Guide ($0/month)

## 1. Provision Free PostgreSQL Database (Neon Free — $0/mo)
1. Sign in to `https://console.neon.tech` (GitHub OAuth, no credit card required).
2. Create a new project (`aura-db`) and copy the `postgresql://...` connection string.
3. Migrate the verified backup locally using `backend/scripts/migrate_sqlite_to_postgres.py` (verifies 23-table row parity).

## 2. Deploy FastAPI Backend (Render Free — $0/mo)
1. In Render Dashboard (`https://dashboard.render.com`), select **New + -> Blueprint** and connect `tejdeepreddy37/AURA` (`main` branch, `render.yaml`).
2. `render.yaml` uses `plan: free` ($0/mo, no paid disk).
3. In Render's Environment tab, set:
   - `DATABASE_URL` = your Neon `postgresql://...` connection string
   - `AURA_SUPERADMIN_PASSWORD` = strong initial admin password
4. Verify `GET https://<render-host>/health` and `GET https://<render-host>/ready` (note: first request after 15 min idle takes ~30–60s cold start).

## 3. Deploy React/Vite Frontend (Vercel Hobby — $0/mo)
1. In Vercel Dashboard (`https://vercel.com/dashboard`), import `tejdeepreddy37/AURA`.
2. Set **Root Directory** = `frontend` (`npm run build`, output `dist`, `frontend/vercel.json`).
3. Set Environment Variable: `VITE_API_BASE_URL` = `https://<render-host>/api/v1`.
4. Deploy and copy the assigned Vercel URL (e.g. `https://aura-ai.vercel.app`).
5. Update `CORS_ORIGINS` and `FRONTEND_URL` on Render to match the exact assigned Vercel URL.
