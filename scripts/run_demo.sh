#!/usr/bin/env bash
# One-command demo start: builds/starts both services via Docker Compose,
# waits for the backend to be healthy, then opens the dashboard.
set -euo pipefail

cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
  echo "No .env found - copying .env.example. Edit it to add your ANTHROPIC_API_KEY before demoing NLP/agent live."
  cp .env.example .env
fi

docker compose up --build -d

echo "Waiting for backend to become healthy..."
for _ in $(seq 1 60); do
  if curl -sf http://localhost:8000/health > /dev/null 2>&1; then
    break
  fi
  sleep 2
done

echo "SignalOne is up:"
echo "  Dashboard: http://localhost:8080"
echo "  Backend:   http://localhost:8000"
echo "Demo login -> username: demo / password: signalone-demo (see .env to change)"

if command -v open > /dev/null 2>&1; then
  open http://localhost:8080
elif command -v xdg-open > /dev/null 2>&1; then
  xdg-open http://localhost:8080
elif command -v start > /dev/null 2>&1; then
  start http://localhost:8080
fi
