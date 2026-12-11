# Deploying ThetaDesk (Render)

The whole app runs as **one Render web service** built from `thetadesk/Dockerfile`:
Next.js serves the UI on the public port and proxies `/api/*` to FastAPI, which
listens only inside the container. A browser login (`APP_PASSWORD`) protects
everything except `/healthz`.

## One-time setup
1. Sign in at https://dashboard.render.com with GitHub.
2. **New → Blueprint**, pick the `MG1125/thetadesk` repo. Render reads `render.yaml`.
3. Render asks for three values. Paste them there (never into the repo):
   - `POLYGON_API_KEY`
   - `ANTHROPIC_API_KEY` (starts with `sk-ant-`, from console.anthropic.com → API keys)
   - `APP_PASSWORD` (any password you choose; username can be anything)
4. **Apply**. First build takes ~5 minutes. The URL is shown on the service page
   (e.g. `https://thetadesk.onrender.com`).

Every push to `main` redeploys automatically.

## Notes
- The free plan sleeps after 15 minutes idle; the first visit after that takes
  ~1 minute. Switch the service to the Starter plan to keep it always on.
- Change keys or the password under the service's **Environment** tab.
