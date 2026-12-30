# Arquitectura

Espejo incremental de Azure DevOps en el esquema `devops` de Azure SQL.

## Capas

| Capa | Archivo | Rol |
|---|---|---|
| CLI | `cli/importar_azure_devops.py`, `importar_workitems.py`, `importar_iteraciones.py` | Parsean flags y orquestan. |
| Config | `config/settings.py` | `.env` tipado (`AZURE_DEVOPS_*`, `SQL_*`). |
| Conexión | `etl/conn/azure_devops_client.py`, `db.py` | Cliente HTTP (PAT, Basic Auth) y pyodbc. |
| Dominio | `etl/dominios/azure_devops/` | Constantes, repositorio (`MERGE` por `Id`), `ensure_tables`, importer. |
| SQL | `sql/001_esquema_devops.sql` | DDL idempotente, equivalente a `ensure_tables`. |

## Tablas

`devops.Repositorio`, `Confirmacion`, `SolicitudCambio`, `Rama`,
`ElementoTrabajo` e `Iteracion`. `ElementoTrabajo.TicketFreshdesk` guarda el id
del ticket extraído de la descripción (`/a/tickets/<id>`).

## Flujo incremental

1. Work items nuevos: IDs de WIQL que no están en SQL.
2. Modificados: `System.ChangedDate >= última fecha` guardada.
3. Descarga en lotes de 100 IDs, pausa de 1 s y reintentos ante 429 o timeout.
4. `MERGE` por `Id`: re-correr no duplica.

## Ejecución

El repo no trae `function_app.py`: los CLI se corren a mano, con `menu.bat` o
desde un programador de tareas externo.
