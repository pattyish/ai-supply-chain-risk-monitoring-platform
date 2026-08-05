#!/usr/bin/env bash
# Wipes all risk events and reseeds the coherent historical demo dataset -
# run this between customer calls so the dashboard starts fresh each time.
set -euo pipefail

cd "$(dirname "$0")/.."

if docker compose ps --status running 2>/dev/null | grep -q backend; then
  echo "Resetting demo data inside the running backend container..."
  docker compose exec backend python -m app.seed.seed_demo_data --reset
else
  echo "Backend container not running - resetting local dev DB instead."
  cd backend
  echo "Activate your venv first if you haven't: source .venv/bin/activate (or .venv\\Scripts\\activate on Windows)"
  python -m app.seed.seed_demo_data --reset
fi

echo "Demo data reset complete."
