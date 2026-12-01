"""Run with python -m backend.main.run."""
import argparse
import logging
import sys

from backend.main import config
from backend.main.health import readiness


def main():
    parser = argparse.ArgumentParser(description="Uruchomienie symulatora wywiadu")
    parser.add_argument("--check", action="store_true", help="Sprawdź bazę, Ollamę i wybrany model")
    args = parser.parse_args()
    logging.basicConfig(level=config.LOG_LEVEL.upper(), format="%(levelname)s %(message)s")
    state = readiness()
    for name, available in state["checks"].items():
        logging.info("%s: %s", name, "OK" if available else "niedostępne")
    if args.check:
        return 0 if state["ready"] else 1
    if not state["checks"]["database"]:
        logging.error("Brak poprawnej bazy scenariuszy. Sprawdź DATABASE_PATH w .env.")
        return 1
    if not state["ready"]:
        logging.warning("Rozmowa wymaga uruchomienia Ollamy i pobrania modelu z PATIENT_MODEL.")
    import uvicorn

    uvicorn.run(
        "backend.main.app:app",
        host=config.HOST,
        port=config.PORT,
        log_level=config.LOG_LEVEL,
        workers=1,
        reload=False,
        timeout_graceful_shutdown=30,
        server_header=False,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
