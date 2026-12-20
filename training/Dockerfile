FROM pytorch/pytorch:2.6.0-cuda12.4-cudnn9-runtime
WORKDIR /app
COPY training/requirements.txt /tmp/training-requirements.txt
RUN pip install --no-cache-dir -r /tmp/training-requirements.txt
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev && apt-get clean
COPY backend /app/backend
COPY training /app/training
CMD ["python", "-m", "training.train", "--steps", "1", "--name", "smoke"]
