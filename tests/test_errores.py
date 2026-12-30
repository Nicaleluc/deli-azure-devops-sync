"""Un fallo de Azure DevOps no puede pasar como éxito (sin red ni DB)."""
from __future__ import annotations

import pytest

from cli import importar_workitems as wi
from etl.conn import azure_devops_client as cliente
from etl.dominios.azure_devops.importer import AzureDevOpsImporter


class _Respuesta:
    status_code = 401
    text = ""
    headers: dict = {}


@pytest.fixture(autouse=True)
def sin_esperas(monkeypatch):
    monkeypatch.setattr(wi.time, "sleep", lambda _: None)
    for metodo in ("get", "post"):
        monkeypatch.setattr(wi.requests, metodo, lambda *a, **k: _Respuesta())
    monkeypatch.setattr(cliente.requests, "get", lambda *a, **k: _Respuesta())


def test_modificados_falla():
    with pytest.raises(RuntimeError):
        wi._wiql_ids_modificados("2026-01-01")


def test_tanda_falla():
    with pytest.raises(RuntimeError):
        wi._fetch_batch([1, 2])


def test_lista_de_repos_falla():
    with pytest.raises(RuntimeError):
        cliente.AzureDevOpsClient(org="o", pat="p", project="x").get_repos()


def test_todos_los_repos_fallan():
    with pytest.raises(RuntimeError):
        AzureDevOpsImporter._exigir_alguno([1, 2], 2)
    AzureDevOpsImporter._exigir_alguno([1, 2], 1)
