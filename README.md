# SignalOne

A demo-grade, unified supply chain risk intelligence platform. Five AI capabilities
(computer vision, NLP risk extraction, forecasting, real-time event infrastructure, and
an agentic RAG assistant) all write into **one unified event schema** (`RiskEvent`), one
database table, one API, and one live dashboard - see [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
for why that matters and how it's enforced.

This is a demo/pilot build (see scope notes in the original build prompt) - not
production infra - but the code is organized, typed, and tested the way a production
repo would be, so it can be scaled up later without a rewrite.

## Quickest path: Docker Compose

```bash
cp .env.example .env        # then edit .env and set ANTHROPIC_API_KEY
docker compose up --build   # or: ./scripts/run_demo.sh
```

- Dashboard: http://localhost:8080
- Backend API: http://localhost:8000
- Demo login: username `demo`, password `signalone-demo` (or whatever you set in `.env`)

The dashboard loads with realistic seeded historical events immediately. Within a
couple of minutes you'll see genuinely new events arrive live: real forecasting
threshold checks, real YOLOv8 inference on the sample clips, and (with a valid
`ANTHROPIC_API_KEY`) real RSS pulls + LLM extraction and agent Q&A.

## Local (non-Docker) development

### Backend

The backend **must** run from a dedicated virtual environment - never install its
dependencies into your system/global Python.

```bash
cd backend
python -m venv .venv

# Activate it:
source .venv/bin/activate        # macOS/Linux
.venv\Scripts\activate           # Windows (cmd/PowerShell)

pip install -e ".[dev]"
cp ../.env.example .env          # edit .env, set ANTHROPIC_API_KEY
uvicorn app.main:app --reload
```

> **Windows long-path note:** if `pip install` fails with
> `OSError: [WinError 206] The filename or extension is too long`, it's because one of
> torch's vendored license-file paths plus your project's own folder path exceeds
> Windows' 260-character `MAX_PATH`. This is especially likely if your project lives
> several folders deep with long names. Fix: create the venv at a short path outside
> the project instead, e.g. `python -m venv C:\venvs\signalone-backend`, then activate
> and `pip install -e .` from there while still running commands from `backend/`
> (`C:\venvs\signalone-backend\Scripts\pip.exe install -e ".[dev]"`). Everything else
> (running `uvicorn`, `pytest`, etc.) works identically once that venv is activated.
> Enabling Windows' long-path support machine-wide also fixes this, but that's a
> system-level registry change - the short-venv-path workaround is safer and doesn't
> require admin rights.

Backend dev commands:

```bash
pytest                 # run backend tests
ruff check .            # lint
mypy app                # type check
```

### Frontend

```bash
cd frontend
npm install
cp .env.example .env.local   # optional; defaults to http://localhost:8000
npm run dev
```

Open http://localhost:5173. Log in with the same demo credentials as above.

## Environment variables

See [`.env.example`](.env.example). At minimum you need:

- `ANTHROPIC_API_KEY` - required for the NLP pillar (LLM extraction) and the agent
  (`/agent/ask`). Without it, those two pillars report themselves as `offline` in the
  pillar status strip but the rest of the platform (vision, forecasting, seeded
  history, dashboard) still works.
- `DEMO_USERNAME` / `DEMO_PASSWORD` - the single hardcoded demo login (see scope notes
  - this is a pilot build, not a multi-tenant auth system).
- `BACKEND_PORT` / `FRONTEND_PORT` (docker-compose only, default `8000`/`8080`) - override
  if those host ports are already in use on your machine.

## Resetting demo data between customer calls

```bash
./scripts/reset_demo_data.sh
```

Wipes all events and reseeds the same coherent historical dataset (including the
SKU-4471 story referenced in `docs/DEMO_SCRIPT.md`) from scratch.

## Project layout

```
signalone/
├── backend/    # FastAPI + SQLAlchemy + the 5 pillars, see backend/app/
├── frontend/   # React + Vite + TS + Tailwind dashboard
├── scripts/    # one-command demo start/reset
└── docs/       # architecture explainer + rehearsed demo script
```

## Sample video attribution

The 3 sample warehouse/facility clips in `backend/data/sample_video/` are from the
[intel-iot-devkit/sample-videos](https://github.com/intel-iot-devkit/sample-videos)
repository, licensed CC-BY-4.0.

## Tests

```bash
cd backend && pytest -q       # 28 tests: event schema, NLP extractor, forecasting model, agent tools, vision anomaly rules
cd frontend && npm test       # 11 tests: MetricCard, PillarStatusStrip, AlertFeed
cd frontend && npm run build  # type-checks + builds
```
