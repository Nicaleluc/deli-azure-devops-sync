"""Importar work items de Azure DevOps a SQL.

Modo incremental:
    - NUEVOS: ids que no existen en SQL
    - ACTUALIZADOS: WIQL por System.ChangedDate >= última fecha cargada
    - Solo se descarga el detalle de nuevos + modificados.
    - Si algo falla, la sincronización termina con error y no guarda nada
      (salvo la primera carga, que confirma por tandas). Así la fecha de
      corte no avanza por encima de cambios que no se leyeron.
    - Ticket externo: número extraído de Description (regex) para
      vincularlo con el sistema de tickets.

Uso:
    py -u -m cli.importar_workitems                # sincronizar
    py -u -m cli.importar_workitems --backfill-freshdesk  # re-parsear descripciones locales
"""
import base64
import json
import re
import time

import requests

from config.settings import (
    AZURE_DEVOPS_ORG,
    AZURE_DEVOPS_PAT,
    AZURE_DEVOPS_PROJECT,
)
from etl.conn.db import get_connection
from etl.dominios.azure_devops.repository import AzureDevOpsRepository
from etl.dominios.azure_devops.schema import ensure_tables

BATCH_SIZE = 100
PAUSA_ENTRE_TANDAS = 1.0
REINTENTOS = 3

_RX_FRESHDESK = re.compile(r"/a/tickets/(\d{4,9})")


def _auth_headers():
    token = base64.b64encode(f":{AZURE_DEVOPS_PAT}".encode()).decode()
    return {
        "Authorization": f"Basic {token}",
        "Content-Type": "application/json",
    }


def _base_url():
    return f"https://dev.azure.com/{AZURE_DEVOPS_ORG}/{AZURE_DEVOPS_PROJECT}"


def _wiql_ids() -> list[int]:
    url = f"{_base_url()}/_apis/wit/wiql?api-version=7.1"
    body = {"query": "SELECT [System.Id] FROM WorkItems WHERE [System.TeamProject] = @project"}
    r = requests.post(url, headers=_auth_headers(), json=body, timeout=60)
    r.raise_for_status()
    return [wi["id"] for wi in r.json().get("workItems", [])]


def _wiql_ids_modificados(fecha_iso: str) -> set[int]:
    """Ids con System.ChangedDate >= fecha (solo dia: WIQL con @project
    usa date precision y rechaza la hora, igual que Freshdesk search)."""
    url = f"{_base_url()}/_apis/wit/wiql?api-version=7.1"
    query = (
        "SELECT [System.Id] FROM WorkItems "
        "WHERE [System.TeamProject] = @project "
        f"AND [System.ChangedDate] >= '{fecha_iso[:10]}'"
    )
    body = {"query": query}
    for intento in range(REINTENTOS):
        try:
            r = requests.post(url, headers=_auth_headers(), json=body, timeout=60)
            if r.status_code == 200:
                return {wi["id"] for wi in r.json().get("workItems", [])}
            print(f"  ERROR WIQL {r.status_code} (intento {intento+1}): {r.text[:150]}")
            time.sleep(5)
        except requests.exceptions.Timeout:
            print(f"  TIMEOUT WIQL (intento {intento+1})")
            time.sleep(5)
    raise RuntimeError("WIQL de modificados falló; no se sincroniza")


def _fetch_batch(ids: list[int]) -> list[dict]:
    # Sin $expand=relations: payload mucho mas liviano. Las relations se
    # pueden cargar en una pasada posterior solo para los items que las usen.
    url = f"{_base_url()}/_apis/wit/workitems?ids={','.join(str(i) for i in ids)}&api-version=7.1"
    for intento in range(REINTENTOS):
        try:
            r = requests.get(url, headers=_auth_headers(), timeout=120)
            if r.status_code == 200:
                return r.json().get("value", [])
            if r.status_code == 429:
                espera = int(r.headers.get("Retry-After", 10))
                print(f"  RATE LIMIT, esperando {espera}s...")
                time.sleep(espera)
                continue
            print(f"  ERROR {r.status_code} (intento {intento+1})")
            time.sleep(5)
        except requests.exceptions.Timeout:
            print(f"  TIMEOUT (intento {intento+1})")
            time.sleep(5)
    raise RuntimeError(f"No se pudo descargar una tanda de {len(ids)} work items")


def _parse_workitem(raw: dict) -> dict:
    f = raw.get("fields", {})
    created = f.get("System.CreatedBy", {})
    changed = f.get("System.ChangedBy", {})

    def _name(val):
        if isinstance(val, dict):
            return val.get("displayName", "")
        return str(val) if val else ""

    desc = f.get("System.Description") or ""
    m = _RX_FRESHDESK.search(desc)

    return {
        "Id": raw.get("id"),
        "Title": f.get("System.Title"),
        "WorkItemType": f.get("System.WorkItemType"),
        "State": f.get("System.State"),
        "Reason": f.get("System.Reason"),
        "AreaPath": f.get("System.AreaPath"),
        "IterationPath": f.get("System.IterationPath"),
        "CreatedBy": _name(created),
        "CreatedDate": f.get("System.CreatedDate"),
        "ChangedBy": _name(changed),
        "ChangedDate": f.get("System.ChangedDate"),
        "Description": desc,
        "Relations": json.dumps(raw.get("relations", [])),
        "TicketFreshdesk": int(m.group(1)) if m else None,
    }


def _get_existing_ids(cursor) -> set[int]:
    cursor.execute("SELECT Id FROM devops.ElementoTrabajo")
    return {row[0] for row in cursor.fetchall()}


def _get_ultima_changed(cursor):
    cursor.execute("SELECT MAX(FechaCambio) FROM devops.ElementoTrabajo")
    last = cursor.fetchone()[0]
    if last is None:
        return None
    return last.strftime("%Y-%m-%dT%H:%M:%SZ")


def backfill_freshdesk():
    """Re-parsea Descriptions YA en SQL para llenar TicketFreshdesk (sin API).

    Solo filas con link /a/tickets/ y columna NULL. UPDATE por lotes.
    """
    print("=" * 60)
    print("BACKFILL TicketFreshdesk (local, sin API)")
    print("=" * 60)

    conn = get_connection()
    cursor = conn.cursor()
    ensure_tables(cursor, conn)

    print("\nBuscando Descriptions con link a Freshdesk...")
    cursor.execute(
        "SELECT Id, Descripcion FROM devops.ElementoTrabajo "
        "WHERE Descripcion LIKE ? "
        "AND TicketFreshdesk IS NULL",
        "%/a/tickets/%",
    )
    rows = cursor.fetchall()
    print(f"Filas a procesar: {len(rows)}")

    updates = []
    for wid, desc in rows:
        m = _RX_FRESHDESK.search(desc or "")
        if m:
            updates.append((int(m.group(1)), wid))

    print(f"Con numero extraible: {len(updates)}")
    for i in range(0, len(updates), 500):
        lote = updates[i:i + 500]
        cursor.executemany(
            "UPDATE devops.ElementoTrabajo SET TicketFreshdesk = ? WHERE Id = ?",
            lote,
        )
        conn.commit()
        print(f"  {min(i + 500, len(updates))}/{len(updates)}")

    cursor.close()
    conn.close()
    print(f"\nBACKFILL OK: {len(updates)} work items vinculados al sistema de tickets")


def run():
    print("=" * 60)
    print("AZURE DEVOPS: CARGAR/ACTUALIZAR WORK ITEMS")
    print("=" * 60)

    conn = get_connection()
    cursor = conn.cursor()
    ensure_tables(cursor, conn)
    repo = AzureDevOpsRepository(cursor)

    # 1. Estado actual en SQL
    print("\n[1/4] Leyendo estado en SQL...")
    existing = _get_existing_ids(cursor)
    ultima = _get_ultima_changed(cursor)
    print(f"Items en SQL          : {len(existing)}")
    print(f"Ultima ChangedDate    : {ultima or '(tabla vacia)'}")

    # 2. WIQL completo (todos los ids) + WIQL incremental (modificados)
    print("[2/4] Consultando WIQL a Azure DevOps...")
    all_ids = _wiql_ids()
    total_api = len(all_ids)
    print(f"Total en Azure DevOps : {total_api}")

    modificados = set()
    if ultima:
        modificados = _wiql_ids_modificados(ultima)
        print(f"Modificados desde     : {len(modificados)}")
        # Excluir los que ya estan y NO cambiaron
        a_procesar = sorted(
            i for i in all_ids
            if i not in existing or i in modificados
        )
    else:
        a_procesar = sorted(all_ids)

    nuevos = [i for i in a_procesar if i not in existing]
    actualizados = len(a_procesar) - len(nuevos)
    print(f"A descargar           : {len(a_procesar)} ({len(nuevos)} nuevos, {actualizados} actualizados)")

    if not a_procesar:
        print("\nTodo sincronizado.")
        cursor.close()
        conn.close()
        return

    # 3. Descargar y guardar en tandas
    print(f"\n[3/4] Descargando en tandas de {BATCH_SIZE}...")
    procesados = 0
    errores = 0
    tandas = (len(a_procesar) + BATCH_SIZE - 1) // BATCH_SIZE

    for tanda in range(tandas):
        inicio = tanda * BATCH_SIZE
        fin = min(inicio + BATCH_SIZE, len(a_procesar))
        lote_ids = a_procesar[inicio:fin]

        print(f"  Tanda {tanda+1}/{tandas} ({inicio+1}-{fin} de {len(a_procesar)})...")

        raw_items = _fetch_batch(lote_ids)
        for raw in raw_items:
            try:
                wi = _parse_workitem(raw)
                repo.upsert_workitem(wi)
                procesados += 1
            except Exception as e:
                errores += 1
                print(f"    ERROR {raw.get('id')}: {e}")

        if ultima is None:
            conn.commit()

        if tanda < tandas - 1:
            time.sleep(PAUSA_ENTRE_TANDAS)

    if errores and ultima is not None:
        conn.rollback()
        raise SystemExit(f"{errores} work items no se pudieron guardar; no se guardó nada")
    conn.commit()

    # 4. Resumen
    cursor.close()
    conn.close()

    print("\n[4/4] Resumen")
    print("=" * 60)
    print(f"  EN API      : {total_api}")
    print(f"  NUEVOS      : {len(nuevos)}")
    print(f"  ACTUALIZADOS: {actualizados}")
    print(f"  GUARDADOS   : {procesados}")
    print(f"  ERRORES     : {errores}")
    print("=" * 60)
    if errores:
        raise SystemExit(1)


if __name__ == "__main__":
    import sys

    if "--backfill-freshdesk" in sys.argv:
        backfill_freshdesk()
    else:
        run()
