# Azure DevOps Sync

[![tests](https://github.com/Nicaleluc/deli-azure-devops-sync/actions/workflows/tests.yml/badge.svg)](https://github.com/Nicaleluc/deli-azure-devops-sync/actions/workflows/tests.yml)

Sincronización incremental de **Azure DevOps → Azure SQL**.

Descarga repositorios, branches, commits, pull requests, iteraciones y work
items (bugs, tareas, etc.), y los persiste de forma idempotente.

## Características

- Repositorios, ramas, commits y PRs en `devops.*`.
- Work items en `devops.ElementoTrabajo`.
- Modo incremental:
  - nuevos por `NOT IN` contra SQL;
  - modificados por `[System.ChangedDate] >= última fecha`;
  - lotes de 100 IDs por GET, pausa de 1 segundo y reintentos ante 429/timeout.
- `MERGE` por `Id`, sin duplicados.
- Si falla la sincronización de work items, termina con error y no avanza la fecha de corte.
- Vinculación opcional del ID de ticket extraído de la descripción.

## Requisitos

- Python 3.12+
- ODBC Driver 18 for SQL Server
- Un PAT de Azure DevOps con permiso de lectura de Work Items y Git
- Una base Azure SQL; las tablas `devops.*` se crean solas en la primera corrida (o con `sql/001_esquema_devops.sql`)

## Instalación

```bat
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt   # o: pip install -e .
copy .env.template .env
```

Completar `.env`. **Nunca commitear `.env`.**

El `.env` real puede vivir fuera del repo, en `deli/.private/deli-azure-devops-sync.env`;
`config/settings.py` lo busca ahí si no encuentra `.env` en la raíz.

## Variables de entorno

| Variable | Descripción |
|---|---|
| `AZURE_DEVOPS_ORG` | Organización de Azure DevOps |
| `AZURE_DEVOPS_PAT` | Personal Access Token de solo lectura |
| `AZURE_DEVOPS_PROJECT` | Proyecto |
| `SQL_SERVER` | Servidor SQL |
| `SQL_DATABASE` | Base de datos |
| `SQL_USERNAME` | Usuario SQL |
| `SQL_PASSWORD` | Password SQL |

## Uso

```bat
py -u -m cli.importar_azure_devops
py -u -m cli.importar_azure_devops --solo repositorios
py -u -m cli.importar_workitems
py -u -m cli.importar_workitems --backfill-freshdesk
py -u -m cli.importar_iteraciones
py -u -m cli.importar_iteraciones --dry-run
```

`importar_iteraciones` guarda en `devops.Iteracion` los releases del
árbol de iteraciones con `startDate`/`finishDate`. Es el único dato de DevOps
que permite fechar una versión: el work item no guarda la fecha de publicación
y `ChangedDate` está contaminado por ediciones masivas.

También se puede usar `menu.bat` como menú.

## Azure Function (timer)

`function_app.py` corre `devops_sincronizar_cada_hora` (`0 15 * * * *`, cada
hora a los :15): ejecuta `importar_azure_devops`, `importar_iteraciones` e
`importar_workitems`, con un lock de SQL para no superponerse. Las variables de
la tabla de arriba se cargan como *Application settings*. No desplegar junto con
otra Function App que ya sincronice Azure DevOps.

## Tests

```bat
pip install -e ".[dev]"
pytest
```

Cubren el parseo de work items, el vínculo con tickets y la normalización de
versiones; no requieren red ni base de datos.

## Esquema SQL

`sql/001_esquema_devops.sql` crea el esquema `devops` y sus 6 tablas (`Repositorio`, `Confirmacion`, `SolicitudCambio`, `Rama`, `ElementoTrabajo`,
`Iteracion`). Es idempotente y equivale a `ensure_tables`, que el ETL ejecuta en
cada corrida.

## Estructura

```text
menu.bat                         # menú interactivo
function_app.py · host.json      # Azure Function (timer horario)
cli/                             # importar_azure_devops · importar_workitems · importar_iteraciones
config/settings.py               # .env tipado
etl/conn/                        # cliente HTTP de Azure DevOps + conexión SQL
etl/dominios/azure_devops/       # constantes, repositorio (MERGE), esquema, importer
sql/                             # DDL idempotente
tests/                           # pytest, sin red ni DB
docs/                            # arquitectura
```

## Seguridad

- `.env` y `.env.*` están ignorados; solo se versiona `.env.template`.
- El PAT se envía por Basic Auth y no se escribe en logs.
- Usar un PAT de solo lectura y rotarlo periódicamente.
- No subir dumps, logs ni archivos de configuración locales.

## Licencia

MIT. Ver `LICENSE`.
