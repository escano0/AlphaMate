#!/bin/bash
set -e

echo "========================================"
echo "  AlphaMate Backend Starting..."
echo "========================================"

# Wait for Redis to be ready
if [ -n "$ALPHAMATE_REDIS_URL" ]; then
    echo "Waiting for Redis..."
    # Extract host and port from redis URL (redis://host:port/db)
    REDIS_HOST=$(echo "$ALPHAMATE_REDIS_URL" | sed -E 's|redis://([^:]+):.*|\1|')
    REDIS_PORT=$(echo "$ALPHAMATE_REDIS_URL" | sed -E 's|redis://[^:]+:([0-9]+).*|\1|')

    max_retries=30
    retry_count=0
    while ! nc -z "$REDIS_HOST" "$REDIS_PORT" 2>/dev/null; do
        retry_count=$((retry_count + 1))
        if [ $retry_count -ge $max_retries ]; then
            echo "Warning: Redis not available after $max_retries attempts, continuing anyway..."
            break
        fi
        echo "Waiting for Redis at $REDIS_HOST:$REDIS_PORT... (attempt $retry_count/$max_retries)"
        sleep 1
    done
    echo "Redis is ready!"
fi

# Ensure data directory exists
mkdir -p /app/data

echo "Starting application..."
exec "$@"
