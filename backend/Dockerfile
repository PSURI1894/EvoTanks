# backend/Dockerfile — corrected for Render (repo root build context)
FROM python:3.11-slim

WORKDIR /app

# copy only the backend requirements first (path relative to repo root)
COPY backend/requirements.txt /app/requirements.txt

RUN apt-get update && apt-get install -y build-essential && rm -rf /var/lib/apt/lists/*

RUN pip install --upgrade pip
RUN pip install -r /app/requirements.txt

# copy backend folder into container
COPY backend /app

ENV PYTHONUNBUFFERED=1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
