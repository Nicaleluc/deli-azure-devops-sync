"""Configuración de Azure DevOps Sync.

Solo lo que usa este repo: Azure DevOps (`AZURE_DEVOPS_*`, PAT Basic Auth)
y SQL Server (`SQL_*`, vía `etl/conn/db.py`). Credenciales en `.env`
(raíz de este repo); acá solo se leen y tipan. Parser propio.
"""
import os
from pathlib import Path

_BASE_DIR = Path(__file__).resolve().parent.parent
_ENV_FILE = _BASE_DIR / ".env"
# Convención del ecosistema: el .env real puede vivir en deli/.private/<repo>.env
_ENV_PRIVADO = _BASE_DIR.parent / ".private" / f"{_BASE_DIR.name}.env"


def _cargar_env() -> None:
    archivo = _ENV_FILE if _ENV_FILE.exists() else _ENV_PRIVADO
    if not archivo.exists():
        return
    for linea in archivo.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, _, valor = linea.partition("=")
        clave = clave.strip()
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
            valor = valor[1:-1]
        os.environ.setdefault(clave, valor)


_cargar_env()


def _get(clave: str, default: str = "") -> str:
    return os.getenv(clave, default)


# AZURE DEVOPS (PAT Basic Auth; ver etl/conn/azure_devops_client.py)
AZURE_DEVOPS_ORG = _get("AZURE_DEVOPS_ORG")
AZURE_DEVOPS_PAT = _get("AZURE_DEVOPS_PAT")
AZURE_DEVOPS_PROJECT = _get("AZURE_DEVOPS_PROJECT")

# SQL SERVER (esquema devops; ver etl/conn/db.py)
SQL_SERVER = _get("SQL_SERVER")
SQL_DATABASE = _get("SQL_DATABASE")
SQL_USERNAME = _get("SQL_USERNAME")
SQL_PASSWORD = _get("SQL_PASSWORD")
