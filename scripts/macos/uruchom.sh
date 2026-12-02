#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."

if [[ ! -f backend/tts/pl_PL-darkman-medium.onnx || ! -f backend/tts/pl_PL-darkman-medium.onnx.json || ! -d backend/conversation/models ]]; then
  echo "Najpierw uruchom: bash scripts/macos/przygotuj.sh"
  exit 1
fi

compose=(docker compose -f compose.yaml -f compose.macos.yaml)
"${compose[@]}" up -d --build app
if ! "${compose[@]}" exec -T app python -m backend.main.run --check; then
  echo "Sprawdz, czy Ollama jest wlaczona i dostepna z Dockera. Pomoc: docs/macos.md"
  exit 1
fi
open http://localhost:8080/
