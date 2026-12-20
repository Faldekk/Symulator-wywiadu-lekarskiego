import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def project_path(name, default):
    path = Path(os.getenv(name, str(default))).expanduser()
    return path if path.is_absolute() else ROOT / path


HOST = os.getenv("APP_HOST", "127.0.0.1")
PORT = int(os.getenv("APP_PORT", "8000"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "info").lower()
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
PATIENT_MODEL = os.getenv("PATIENT_MODEL", "hf.co/DevQuasar/speakleash.Bielik-4.5B-v3.0-Instruct-GGUF:Q4_K_M")
PLANNER_MODEL = os.getenv("PLANNER_MODEL") or PATIENT_MODEL
DATABASE_PATH = project_path("DATABASE_PATH", "backend/data/scenarios.sqlite3")
WHISPER_DIR = project_path("WHISPER_DIR", "backend/conversation/models")
PIPER_MODEL_PATH = project_path("PIPER_MODEL_PATH", "backend/tts/pl_PL-darkman-medium.onnx")

if not 1 <= PORT <= 65535:
    raise ValueError("APP_PORT musi być liczbą z zakresu 1–65535.")


MAX_PATIENT_TEXT = 6000
