FROM python:3.12-slim

WORKDIR /app

# System dependencies for psycopg2, scipy, etc.
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Create non-root user for security
RUN groupadd -r vibra && useradd -r -g vibra -d /app -s /sbin/nologin vibra \
    && chown -R vibra:vibra /app

COPY --chown=vibra:vibra . .

USER vibra

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
