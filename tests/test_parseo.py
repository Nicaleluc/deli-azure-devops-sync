"""Tests de parseo puro de work items e iteraciones (sin red ni DB)."""
from __future__ import annotations

from datetime import date

from cli.importar_iteraciones import _clave, _fecha
from cli.importar_workitems import _parse_workitem


def test_parse_workitem_campos_basicos(workitem_crudo):
    wi = _parse_workitem(workitem_crudo)
    assert wi["Id"] == 1234
    assert wi["Title"] == "Error al emitir factura"
    assert wi["WorkItemType"] == "Bug"
    assert wi["IterationPath"].endswith("Release 5.26.10.00")


def test_parse_workitem_autor_dict_y_texto(workitem_crudo):
    wi = _parse_workitem(workitem_crudo)
    assert wi["CreatedBy"] == "Ana Test"
    assert wi["ChangedBy"] == "Beto Test"


def test_parse_workitem_extrae_ticket_freshdesk(workitem_crudo):
    assert _parse_workitem(workitem_crudo)["TicketFreshdesk"] == 123456


def test_parse_workitem_sin_ticket(workitem_crudo):
    workitem_crudo["fields"]["System.Description"] = "sin enlace"
    assert _parse_workitem(workitem_crudo)["TicketFreshdesk"] is None


def test_parse_workitem_sin_campos():
    wi = _parse_workitem({"id": 1})
    assert wi["Id"] == 1
    assert wi["TicketFreshdesk"] is None
    assert wi["CreatedBy"] == ""


def test_clave_de_version_sin_ceros():
    assert _clave("5.25.02.00") == "5.25.2.0"
    assert _clave("5.26.10.01") == "5.26.10.1"


def test_fecha_iso_y_invalida():
    assert _fecha("2026-03-04T00:00:00Z") == date(2026, 3, 4)
    assert _fecha(None) is None
    assert _fecha("no es fecha") is None
