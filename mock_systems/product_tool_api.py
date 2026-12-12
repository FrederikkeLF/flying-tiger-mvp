# Simuleret Product Tool-destinationssystem til Flying Tiger MVP

import json
import os
import sqlite3

from contextlib import closing
from pathlib import Path
from uuid import UUID

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field


# Konfiguration af separat lokal database
DB_PATH = Path(
    os.getenv("PRODUCT_TOOL_DB_PATH", "mock_data/product_tool.db")
)


# Selvstændig API-applikation
app = FastAPI(
    title="Flying Tiger - Product Tool Mock API",
    description="Simuleret Product Tool-destinationssystem",
    version="1.0.0"
)


# Product Tools eksterne datakontrakt
class ProductToolProduct(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False
    )

    sku: str = Field(min_length=1)
    productName: str = Field(min_length=1)
    supplierId: str = Field(min_length=1)
    category: str = Field(min_length=1)
    material: str = Field(min_length=1)

    # Vægt i gram og dimensioner i centimeter
    weightGrams: float = Field(gt=0)
    heightCm: float = Field(gt=0)
    widthCm: float = Field(gt=0)
    lengthCm: float = Field(gt=0)


# Opretter database og tabel ved behov
def get_connection():

    DB_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = sqlite3.connect(
        DB_PATH,
        timeout=10
    )

    connection.row_factory = sqlite3.Row

    with connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                submission_id TEXT PRIMARY KEY,
                payload TEXT NOT NULL,
                registered_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

    return connection


# Kontrollerer API og databaseadgang
@app.get("/health")
def health():

    with closing(get_connection()) as connection:
        connection.execute("SELECT 1").fetchone()

    return {
        "status": "healthy",
        "system": "Product Tool"
    }


# Henter alle registrerede produktindsendelser
@app.get("/products")
def get_products():

    with closing(get_connection()) as connection:

        rows = connection.execute(
            """
            SELECT *
            FROM products
            ORDER BY registered_at DESC
            """
        ).fetchall()

    return [
        {
            "submission_id": row["submission_id"],
            "product_data": json.loads(row["payload"]),
            "registered_at": row["registered_at"]
        }
        for row in rows
    ]


# Henter en bestemt produktindsendelse
@app.get("/products/{submission_id}")
def get_product(submission_id: UUID):

    with closing(get_connection()) as connection:

        row = connection.execute(
            """
            SELECT *
            FROM products
            WHERE submission_id = ?
            """,
            (str(submission_id),)
        ).fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Product submission not found"
        )

    return {
        "submission_id": row["submission_id"],
        "product_data": json.loads(row["payload"]),
        "registered_at": row["registered_at"]
    }


# Registrerer produktdata idempotent
@app.put("/products/{submission_id}")
def register_product(
    submission_id: UUID,
    product: ProductToolProduct
):

    payload = json.dumps(
        product.model_dump(),
        sort_keys=True
    )

    with closing(get_connection()) as connection:

        with connection:

            # Samme Submission ID må ikke skabe dubletter
            connection.execute(
                """
                INSERT INTO products (
                    submission_id,
                    payload
                )
                VALUES (?, ?)
                ON CONFLICT(submission_id) DO NOTHING
                """,
                (str(submission_id), payload)
            )

            row = connection.execute(
                """
                SELECT payload
                FROM products
                WHERE submission_id = ?
                """,
                (str(submission_id),)
            ).fetchone()

            # Samme ID må ikke anvendes til andre produktdata
            if row["payload"] != payload:
                raise HTTPException(
                    status_code=409,
                    detail="Submission ID already registered with different data"
                )

    return {
        "submission_id": str(submission_id),
        "system": "Product Tool",
        "status": "succeeded"
    }
