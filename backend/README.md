# Durabilité.ai Calculator API

FastAPI backend computing the environmental impacts of LLM usage with [EcoLogits](https://ecologits.ai) 0.12.
It is independent from the Streamlit app (no Streamlit, pandas or plotly), so it stays small enough for serverless hosting.

Units in every response: energy **kWh**, gwp **kgCO2eq**, adpe **kgSbeq**, pe **MJ**, wcf **L**.
Each value has `min`, `max`, `mean` and `error_percent`.

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Status and EcoLogits version |
| GET | `/api/models?all=false` | Curated model list (`all=true` for every EcoLogits model) |
| GET | `/api/prompts` | Example prompts and their output tokens |
| GET | `/api/providers/{provider}` | Default data center location, PUE and WUE |
| GET | `/api/electricity-mixes` | Electricity mix factors per zone |
| POST | `/api/impacts` | One request + "1% of the world for a year" scenario |
| POST | `/api/company` | Daily and yearly (251 workdays) impacts for a company |
| POST | `/api/expert` | Custom model size, electricity mix and data center |

Interactive docs: `/api/docs`.

## Run locally

```powershell
cd backend
uv venv .venv --python 3.12
uv pip install --python .venv/Scripts/python.exe -r requirements-dev.txt
.venv/Scripts/python.exe -m uvicorn api.index:app --reload --port 8010
```

Then open http://localhost:8010/api/docs. Tests: `.venv/Scripts/python.exe -m pytest`.

## Deploy on Vercel

Production: https://durabilite-calculator-api.vercel.app (Vercel project `durabilite-calculator-api`),
also reachable as https://www.durabilite.ai/api/calculator/... through a rewrite in the website's `vercel.json`.

Vercel uses its FastAPI preset: `pyproject.toml` declares the dependencies and the entrypoint
(`[tool.vercel] entrypoint = "api.index:app"`), and every path goes to the app. Do not add a `vercel.json` rewrite
to `/api/index`: it changes the path the app sees and every route returns 404.

- Git deploys: the Vercel project is connected to this GitHub repository with **Root Directory** set to `backend`,
  so every push to `main` redeploys production (other branches get preview deployments).
- Manual deploy: run `npx vercel deploy --prod` from the **repository root**, not from `backend/`
  (Vercel applies the Root Directory relative to where the command runs).
- Optional: set `ALLOWED_ORIGINS` (comma-separated) to restrict which frontends may call the API. Default is `*`.
