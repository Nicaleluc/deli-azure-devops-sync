import pyodbc

from config.settings import SQL_DATABASE, SQL_PASSWORD, SQL_SERVER, SQL_USERNAME


def _conn_str():
    return (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={SQL_SERVER};"
        f"DATABASE={SQL_DATABASE};"
        f"UID={SQL_USERNAME};"
        f"PWD={SQL_PASSWORD};"
        "TrustServerCertificate=yes;"
    )


def get_connection():
    return pyodbc.connect(_conn_str())
