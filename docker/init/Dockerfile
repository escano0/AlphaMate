# =============================================================================
# AlphaMate Data Initialization Dockerfile
# =============================================================================

FROM python:3.11-slim

WORKDIR /app

# Install dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
RUN pip install --no-cache-dir \
    akshare>=1.12.0 \
    pandas>=2.0.0 \
    sqlalchemy>=2.0.0

# Copy initialization script
COPY docker/init/init_data.py ./init_data.py

# Create data directory
RUN mkdir -p /app/data

# Run the initialization
CMD ["python", "init_data.py"]
