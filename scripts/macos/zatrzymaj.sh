#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
docker compose -f compose.yaml -f compose.macos.yaml stop app
echo "Aplikacja zatrzymana. Ollama na Macu nadal dziala."
