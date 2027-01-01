import os
import pyodbc

from config.settings import SQL_DATABASE, SQL_PASSWORD, SQL_SERVER, SQL_USERNAME

# "yes" solo para un servidor con certificado autofirmado.
_CONFIAR_CERT = "yes" if os.getenv("SQL_TRUST_SERVER_CERTIFICATE", "").lower() == "yes" else "no"


def _conn_str():
    return (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={SQL_SERVER};"
        f"DATABASE={SQL_DATABASE};"
        f"UID={SQL_USERNAME};"
        f"PWD={SQL_PASSWORD};"
        f"TrustServerCertificate={_CONFIAR_CERT};"
    )


def get_connection():
    return pyodbc.connect(_conn_str())
