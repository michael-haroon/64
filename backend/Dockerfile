FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create directories for data storage
RUN mkdir -p /app/data /app/uploads

# Create non-sudo user
RUN adduser --disabled-password --gecos "" celeryuser \
    && chown -R celeryuser:celeryuser /app  # give access to app files

# Switch to non-root user
USER celeryuser

# Expose port
EXPOSE 8000

# Default command for FastAPI
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
