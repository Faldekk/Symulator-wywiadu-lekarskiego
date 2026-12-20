import json
import sqlite3
from urllib.request import urlopen

from backend.main import config


def readiness():
    checks = {"database": False, "ollama": False, "model": False}
    try:
        with sqlite3.connect(config.DATABASE_PATH.as_uri() + "?mode=ro", uri=True) as db:
            checks["database"] = db.execute("SELECT COUNT(*) FROM cases").fetchone()[0] > 0
    except sqlite3.Error:
        pass
    try:
        with urlopen(config.OLLAMA_URL + "/api/tags", timeout=2) as response:
            names = {model["name"] for model in json.load(response)["models"]}
        checks["ollama"] = True
        checks["model"] = all(model in names or model + ":latest" in names
                              for model in {config.PATIENT_MODEL, config.PLANNER_MODEL})
    except (OSError, ValueError, KeyError):
        pass
    return {"ready": all(checks.values()), "checks": checks}
