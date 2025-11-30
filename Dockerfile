# AI Knowledge Pipeline
# Multi-stage build for smaller image

FROM python:3.11-slim as builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# Production image
FROM python:3.11-slim

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /root/.local /root/.local
ENV PATH=/root/.local/bin:$PATH

# Copy application code
COPY dagster_pipeline/ ./dagster_pipeline/
COPY streamlit_app/ ./streamlit_app/
COPY scripts/ ./scripts/
COPY workspace.yaml .

# Create data directories
RUN mkdir -p data/source_pdfs data/chroma_db data/logs

# Expose ports
EXPOSE 3000 8501

# Default command (can be overridden in docker-compose)
CMD ["bash", "-c", "echo 'Use docker-compose to start services'"]

