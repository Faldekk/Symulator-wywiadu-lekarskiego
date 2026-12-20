FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY backend ./backend
COPY frontend ./frontend
RUN useradd --create-home app \
    && apt-get purge -y --allow-remove-essential perl-base \
    && python -m pip uninstall -y pip \
    && rm -rf /var/lib/apt/lists/*
USER app

EXPOSE 8000
CMD ["python", "-m", "backend.main.run"]
