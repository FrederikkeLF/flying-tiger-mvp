# Importerer FastAPI-frameworket til udvikling af vores API
from fastapi import FastAPI

# Initialiserer API-applikationen med navn, beskrivelse og versionsnummer
app = FastAPI(
    title="Flying Tiger - Product Data Quality",
    description="MVP for automated product data validation and integration",
    version="0.1.0"
)


# Root-endpoint, som bekræfter, at API'et er tilgængeligt
@app.get("/")
def root():
    # Returnerer API'ets navn og status i JSON-format
    return {
        "message": "Flying Tiger Product Data Quality API",
        "status": "running"
    }


# Health-endpoint til kontrol af applikationens tilgængelighed
# Kan senere anvendes til overvågning og containerdrift
@app.get("/health")
def health_check():
    return {"status": "healthy"}