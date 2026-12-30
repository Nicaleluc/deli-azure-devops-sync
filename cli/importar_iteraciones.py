"""Importa las iteraciones de Azure DevOps (releases) con sus fechas.

Las iteraciones traen `startDate` / `finishDate`, que es lo único que permite
fechar una versión del producto: el work item no guarda la fecha de publicación
y `ChangedDate` está contaminado por ediciones masivas.

El nombre del nodo es el release (`Release 5.26.10.00`) o un parche
(`5.26.10.01`). Se guarda la versión tal cual y una clave normalizada
(`5.26.10.0`) para cruzar contra `mundo.ProductoVersion`.

Uso:
    py -u -m cli.importar_iteraciones
    py -u -m cli.importar_iteraciones --dry-run
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date

sys.stdout.reconfigure(encoding="utf-8")

from etl.conn.azure_devops_client import AzureDevOpsClient
from etl.conn.db import get_connection
from etl.dominios.azure_devops.constants import ITERACION_TABLE
from etl.dominios.azure_devops.schema import ensure_tables

_RX_VERSION = re.compile(r"(\d+\.\d+\.\d+(?:\.\d+)?)\b")


def _clave(version: str) -> str:
    """5.25.02.00 -> 5.25.2.0 (sin ceros a la izquierda)."""
    return ".".join(str(int(p)) for p in version.split("."))


def _fecha(valor) -> date | None:
    if not valor:
        return None
    try:
        return date.fromisoformat(str(valor)[:10])
    except ValueError:
        return None


def main() -> None:
    ap = argparse.ArgumentParser(description="Importa iteraciones de Azure DevOps")
    ap.add_argument("--dry-run", action="store_true", help="no escribe")
    ap.add_argument("--profundidad", default="6", help="profundidad del árbol (default 6)")
    args = ap.parse_args()

    cliente = AzureDevOpsClient()
    resp = cliente._get(
        f"/{cliente.project}/_apis/wit/classificationnodes/iterations",
        {"$depth": args.profundidad, "api-version": "7.1"},
    )
    if resp.status_code != 200:
        raise SystemExit(f"HTTP {resp.status_code}: {resp.text[:200]}")

    filas: list[tuple] = []

    def caminar(nodo, prefijo=""):
        ruta = f"{prefijo}\\{nodo['name']}" if prefijo else nodo["name"]
        a = nodo.get("attributes") or {}
        m = _RX_VERSION.search(nodo["name"])
        if m:
            version = m.group(1)
            filas.append((
                ruta,
                nodo["name"],
                version,
                _clave(version),
                _fecha(a.get("startDate")),
                _fecha(a.get("finishDate")),
            ))
        for hijo in nodo.get("children") or []:
            caminar(hijo, ruta)

    for n in resp.json().get("children") or []:
        caminar(n, "")

    print(f"iteraciones con versión: {len(filas)}")

    with get_connection() as con:
        cur = con.cursor()
        ensure_tables(cur, con)

        nuevas = actualizadas = 0
        cur.execute(f"SELECT ISNULL(MAX(Id), 0) FROM {ITERACION_TABLE}")
        siguiente = int(cur.fetchone()[0]) + 1
        for ruta, nombre, version, clave, inicio, fin in filas:
            cur.execute(
                f"SELECT Id, Ruta FROM {ITERACION_TABLE} WHERE Ruta = ?", (ruta,)
            )
            existe = cur.fetchone()
            if existe:
                cur.execute(
                    f"""UPDATE {ITERACION_TABLE}
                        SET Nombre=?, Version=?, VersionClave=?, FechaInicio=?,
                            FechaFin=?, ImportadoEn=SYSUTCDATETIME()
                        WHERE Id=?""",
                    (nombre, version, clave, inicio, fin, existe[0]),
                )
                actualizadas += 1
            else:
                cur.execute(
                    f"""INSERT INTO {ITERACION_TABLE}
                            (Id, Ruta, Nombre, Version, VersionClave, FechaInicio, FechaFin)
                        VALUES (?,?,?,?,?,?,?)""",
                    (siguiente, ruta, nombre, version, clave, inicio, fin),
                )
                siguiente += 1
                nuevas += 1

        sin_fecha = sum(1 for f in filas if f[5] is None)
        print(f"  nuevas={nuevas} actualizadas={actualizadas} sin finishDate={sin_fecha}")

        if args.dry_run:
            con.rollback()
            print("\nDry-run: no se escribió nada.")
            return
        con.commit()

        cur.execute(f"SELECT COUNT(*), SUM(CASE WHEN FechaFin IS NOT NULL THEN 1 ELSE 0 END) "
                    f"FROM {ITERACION_TABLE}")
        total, con_fecha = cur.fetchone()
        print(f"\nOK. {ITERACION_TABLE}: {total} filas ({con_fecha} con finishDate).")


if __name__ == "__main__":
    main()
