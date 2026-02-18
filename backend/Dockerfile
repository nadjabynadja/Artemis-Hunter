FROM python:3.12-slim

WORKDIR /app

# System dependencies for spaCy, playwright, etc.
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Download spaCy model
RUN python -m spacy download en_core_web_sm

# Install Playwright browsers
RUN playwright install --with-deps chromium

# Copy application code
COPY . /app/backend/

# Create data directory
RUN mkdir -p /data

ENV PYTHONPATH=/app

EXPOSE 8000

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
