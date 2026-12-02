#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."

for command in docker ollama; do
  if ! command -v "$command" >/dev/null 2>&1; then
    echo "Zainstaluj Docker Desktop i Ollame, a potem otworz nowy Terminal."
    exit 1
  fi
done
docker info >/dev/null
if ! curl -fsS http://127.0.0.1:11434/api/tags >/dev/null; then
  echo "Uruchom aplikacje Ollama i ponow przygotowanie."
  exit 1
fi

compose=(docker compose -f compose.yaml -f compose.macos.yaml)
"${compose[@]}" build app
mkdir -p backend/conversation/models backend/tts

if [[ ! -f backend/tts/pl_PL-darkman-medium.onnx || ! -f backend/tts/pl_PL-darkman-medium.onnx.json ]]; then
  docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp \
    --mount "type=bind,source=$PWD/backend/tts,target=/models" \
    --entrypoint python patient-simulator:macos \
    -m piper.download_voices --data-dir /models pl_PL-darkman-medium
fi

docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp \
  --mount "type=bind,source=$PWD/backend/conversation/models,target=/models" \
  --entrypoint python patient-simulator:macos \
  -c 'from faster_whisper import WhisperModel; WhisperModel("base", device="cpu", compute_type="int8", download_root="/models")'

model=$("${compose[@]}" config --environment | sed -n 's/^PATIENT_MODEL=//p')
model="${model:-hf.co/DevQuasar/speakleash.Bielik-4.5B-v3.0-Instruct-GGUF:Q4_K_M}"
ollama pull "$model"
echo "Gotowe. Uruchom: bash scripts/macos/uruchom.sh"
