FROM python:3.11-slim

# libgl1/libglib2.0-0: required by opencv-python-headless's underlying deps on Debian slim images.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY pyproject.toml ./
COPY app ./app
COPY data ./data

RUN pip install --no-cache-dir -e .

# Pre-download YOLOv8n weights at build time so the first demo run doesn't
# pause on a download mid-call.
RUN python -c "from ultralytics import YOLO; YOLO('yolov8n.pt')"

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
