# Anvend et officielt, minimalt Python-image
FROM python:3.12-slim

LABEL org.opencontainers.image.source="https://github.com/FrederikkeLF/flying-tiger-mvp"

# Undgå generering af .pyc-filer og buffering af logs
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Definér applikationens arbejdsmappe
WORKDIR /app

# Installér projektets Python-dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Kopiér projektets kildekode
COPY . .

# Opret en bruger uden root-rettigheder
RUN groupadd --system appgroup \
    && useradd --system --gid appgroup appuser

# Opret mappe til mock-systemernes SQLite-databaser
# Giv applikationsbrugeren de nødvendige skriverettigheder
RUN mkdir -p /app/mock_data \
    && chown appuser:appgroup /app/mock_data

# Kør applikationen uden root-rettigheder
USER appuser

# Dokumentér applikationernes interne porte
EXPOSE 8001 8004 8005

# Standardkommando til opstart af Central FastAPI
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]