# AURA Production Deployment Guide

## 1. Prerequisites
- GitHub account & repository (`https://github.com/tejdeepreddy/AURA`)
- Render account (for FastAPI backend + Persistent Disk)
- Vercel account (for React/Vite frontend)

---

## 2. Step 1 — Publish Reviewed Source to GitHub
1. Verify `git status` shows no `.env`, `*.db`, `vault/`, `scratch/`, `node_modules/`, or `venv/` files.
2. Add remote and push `main`:
   ```bash
   git remote add origin https://github.com/tejdeepreddy/AURA.git
   git push -u origin main
   ```

---

## 3. Step 2 — Deploy FastAPI Backend on Render
1. In Render Dashboard, select **New + -> Blueprint** (or **Web Service**) and connect `tejdeepreddy/AURA`.
2. Render automatically reads `render.yaml`:
   - Build Command: `pip install -r backend/requirements.txt`
   - Start Command: `PYTHONPATH=backend uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`
   - Health Check Path: `/health`
   - Persistent Disk: `aura-persistent-data` mounted at `/var/data` (10 GB)
3. Supply the required secret environment variables (`AURA_SUPERADMIN_PASSWORD`, and optional SMTP settings) in Render's Environment tab.
4. Once deployed, note the actual Render URL (e.g. `https://aura-ai-api.onrender.com`) and verify `GET /health` and `GET /ready`.
5. Transfer your verified `aura.db` snapshot and `vault/` contents to `/var/data/aura.db` and `/var/data/vault/` using `DATABASE_PERSISTENCE_AND_RECOVERY.md`, then restart the Render service to confirm persistence.

---

## 4. Step 3 — Deploy Frontend on Vercel
1. In Vercel Dashboard, import `tejdeepreddy/AURA`.
2. Set **Root Directory** to `frontend`.
3. Vercel automatically detects Vite (`frontend/vercel.json` handles SPA rewrites and security headers):
   - Build Command: `npm run build`
   - Output Directory: `dist`
4. Set Environment Variable:
   - `VITE_API_BASE_URL` = `https://<your-render-backend-hostname>/api/v1`
5. Deploy and note the assigned Vercel URL (e.g. `https://aura-ai.vercel.app`).
6. Update `CORS_ORIGINS` and `FRONTEND_URL` on Render if the assigned Vercel hostname differs from `https://aura-ai.vercel.app`.

---

## 5. Rollback Procedure
- **Vercel**: Use **Deployments -> Promote to Production** on any prior verified deployment.
- **Render**: Use **Deploys -> Rollback to this deploy**, and restore `/var/data/aura.db` from the latest SQLite backup if a schema change occurred.
