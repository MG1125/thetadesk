# Deploying ThetaDesk (Render)

The whole app runs as **one Render web service** built from `thetadesk/Dockerfile`:
Next.js serves the UI on the public port and proxies `/api/*` to FastAPI, which
listens only inside the container. A browser login (`APP_PASSWORD`) protects
everything except `/healthz`.

## One-time setup
1. Sign in at https://dashboard.render.com with GitHub.
2. **New → Blueprint**, pick the `MG1125/thetadesk` repo. Render reads `render.yaml`.
3. Render asks for three values. Paste them there (never into the repo):
   - `POLYGON_API_KEY` (from massive.com, formerly polygon.io → API Keys; `MASSIVE_API_KEY` also works)
   - `ANTHROPIC_API_KEY` (starts with `sk-ant-`, from console.anthropic.com → API keys)
   - `APP_PASSWORD` (any password you choose; username can be anything)
4. **Apply**. First build takes ~5 minutes. The URL is shown on the service page
   (e.g. `https://thetadesk.onrender.com`).

Every push to `main` redeploys automatically.

## Notes
- The free plan sleeps after 15 minutes idle; the first visit after that takes
  ~1 minute. Switch the service to the Starter plan to keep it always on.
- Change keys or the password under the service's **Environment** tab.
- Polygon/Massive free plan: 5 requests per minute. The backend makes one
  daily-bars request per ticker per 10 minutes, so scanning more than about 5
  new tickers within a minute can still return a "rate limit" error; wait a
  minute and retry, or upgrade the plan. Optional `POLYGON_BASE_URL` switches the
  host (default `https://api.polygon.io`; `https://api.massive.com` also works).
- **Options data comes from Tradier.** Cboe and Yahoo block cloud hosts like
  Render, and the free Polygon/Massive plan has no options data. To set it up:
  1. Open a Tradier brokerage account at https://tradier.com (free).
  2. In Tradier, go to Settings → API Access and create an access token.
  3. In Render, open the `thetadesk` service → **Environment** → add
     `TRADIER_API_TOKEN` with that token → **Save, rebuild and deploy**.
  A sandbox token (Tradier developer account) also works if you add
  `TRADIER_ENV=sandbox`; its quotes are 15 minutes delayed and IV is computed
  from the bid/ask mid.
  The scan tries Polygon options (paid plans only), then Tradier, then Cboe,
  then Yahoo. The scan response's `chain_source` says which one answered.
