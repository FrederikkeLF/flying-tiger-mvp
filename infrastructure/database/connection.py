# Importerer biblioteker til miljøvariabler og filstier
import os
from pathlib import Path

# Importerer MySQL Connector
import mysql.connector

# Importerer funktion til indlæsning af miljøvariabler
from dotenv import load_dotenv


# Identificerer projektets rodmappe
BASE_DIR = Path(__file__).resolve().parents[2]

# Indlæser lokale miljøvariabler fra projektets .env-fil
load_dotenv(BASE_DIR / ".env")


# Etablerer en forbindelse til MySQL-databasen
def get_database_connection():

    # Databaseoplysninger hentes fra miljøvariabler,
    # så følsomme adgangsoplysninger ikke hardcodes
    connection = mysql.connector.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3307")),
        database=os.environ["MYSQL_DATABASE"],
        user=os.environ["MYSQL_USER"],
        password=os.environ["MYSQL_PASSWORD"],
        connection_timeout=10,
        autocommit=False
    )

    # Returnerer den etablerede databaseforbindelse
    return connection