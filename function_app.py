"""Azure Function para deli-azure-devops-sync.

Timer (horario en UTC):

- devops_sincronizar_cada_hora : cada hora, a los :15; repositorios, ramas,
  commits y PRs, después iteraciones y work items. Todo es idempotente.

Ejecuta los mismos CLI que se usan a mano, como subprocesos, y toma un lock de
SQL Server (sp_getapplock): si la corrida anterior sigue viva, la nueva se omite.

No desplegar junto con otra Function App que ya sincronice Azure DevOps.
"""

import logging
import os
import subprocess
import sys
from pathlib import Path

import azure.functions as func

app = func.FunctionApp()
BASE = Path(__file__).resolve().parent
_SQL = ("SQL_SERVER", "SQL_DATABASE", "SQL_USERNAME", "SQL_PASSWORD")
_DEVOPS = ("AZURE_DEVOPS_ORG", "AZURE_DEVOPS_PAT", "AZURE_DEVOPS_PROJECT")


def _faltan(timer: str, *variables: str) -> bool:
    """True (y lo registra) si falta alguna variable: el timer se omite."""
    faltan = [v for v in variables if not os.getenv(v)]
    if faltan:
        logging.error("%s: falta %s en App Settings; se omite.", timer, ", ".join(faltan))
    return bool(faltan)


def _run(modulo: str, *args: str, codigos_ok: tuple[int, ...] = (0,)) -> None:
    """Ejecuta `python -m modulo args`; si falla, deja el timer en error."""
    env = os.environ.copy()
    # El subproceso no ve las dependencias que instala el build remoto.
    lib = BASE / ".python_packages" / "lib" / "site-packages"
    if lib.exists():
        env["PYTHONPATH"] = str(lib) + os.pathsep + env.get("PYTHONPATH", "")

    p = subprocess.run(
        [sys.executable, "-B", "-m", modulo, *args],
        cwd=BASE, capture_output=True, text=True, env=env,
    )
    if p.returncode not in codigos_ok:
        detalle = (
            f"rc={p.returncode}\n"
            f"STDOUT:\n{(p.stdout or '')[-2000:]}\n"
            f"STDERR:\n{(p.stderr or '')[-2000:]}"
        )
        logging.error("%s fallo: %s", modulo, detalle)
        raise RuntimeError(detalle)


def _con_lock(recurso: str, fn) -> None:
    """Ejecuta fn solo si se obtiene el lock de aplicación; si no, omite."""
    from etl.conn.db import get_connection

    cn = get_connection()
    cn.autocommit = True
    cur = cn.cursor()
    try:
        cur.execute(
            "SET NOCOUNT ON; DECLARE @r INT; "
            "EXEC @r = sp_getapplock @Resource = ?, @LockMode = 'Exclusive', "
            "@LockOwner = 'Session', @LockTimeout = 0; SELECT @r;",
            recurso,
        )
        rc = cur.fetchone()[0]
        if rc is None or rc < 0:
            logging.warning("Lock %s ocupado; se omite esta corrida.", recurso)
            return
        fn()
    finally:
        try:
            cur.execute(
                "SET NOCOUNT ON; EXEC sp_releaseapplock @Resource = ?, "
                "@LockOwner = 'Session';",
                recurso,
            )
        except Exception:
            pass
        cn.close()


def _sincronizar() -> None:
    _run("cli.importar_azure_devops")
    _run("cli.importar_iteraciones")
    _run("cli.importar_workitems")


@app.timer_trigger(schedule="0 15 * * * *", arg_name="timer",
                   run_on_startup=False, use_monitor=True)
def devops_sincronizar_cada_hora(timer: func.TimerRequest) -> None:
    if timer.past_due:
        logging.warning("devops_sincronizar_cada_hora atrasado; corre igual.")
    if _faltan("devops_sincronizar_cada_hora", *_DEVOPS, *_SQL):
        return
    _con_lock("devops.sincronizar", _sincronizar)
