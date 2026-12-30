"""Fixtures de los tests (sin red ni base de datos)."""
from __future__ import annotations

import pytest


@pytest.fixture
def workitem_crudo() -> dict:
    return {
        "id": 1234,
        "rev": 7,
        "fields": {
            "System.Title": "Error al emitir factura",
            "System.WorkItemType": "Bug",
            "System.State": "Active",
            "System.AreaPath": "Proyecto\\Area",
            "System.IterationPath": "Proyecto\\Release 5.26.10.00",
            "System.CreatedBy": {"displayName": "Ana Test", "uniqueName": "ana@example.com"},
            "System.ChangedBy": "Beto Test",
            "System.CreatedDate": "2026-01-02T10:00:00Z",
            "System.ChangedDate": "2026-01-03T11:00:00Z",
            "System.Description": '<a href="https://soporte.example.com/a/tickets/123456">ticket</a>',
        },
        "relations": [{"rel": "ArtifactLink"}],
    }
