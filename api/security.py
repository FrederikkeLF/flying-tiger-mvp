import os
import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials


# Initialiserer HTTP Basic Authentication.
# FastAPI integrerer automatisk mekanismen i Swagger.
security = HTTPBasic()


# Kontrollerer, om brugeren har adgang til
# medarbejdernes beskyttede funktioner.
def require_employee(
    credentials: HTTPBasicCredentials = Depends(security)
) -> str:

    # Henter brugeroplysninger fra miljøvariabler.
    expected_username = os.getenv("REVIEW_USERNAME")
    expected_password = os.getenv("REVIEW_PASSWORD")

    # Afviser adgang, hvis autentifikation ikke er konfigureret.
    if not expected_username or not expected_password:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured."
        )

    # Anvender constant-time comparison for at reducere
    # risikoen for timing attacks.
    username_valid = secrets.compare_digest(
        credentials.username.encode("utf-8"),
        expected_username.encode("utf-8")
    )

    password_valid = secrets.compare_digest(
        credentials.password.encode("utf-8"),
        expected_password.encode("utf-8")
    )

    # Afviser brugere med ugyldige brugeroplysninger.
    if not (username_valid and password_valid):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
            headers={"WWW-Authenticate": "Basic"}
        )

    # Returnerer identiteten på den autentificerede bruger.
    return credentials.username
