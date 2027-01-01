from pathlib import Path

FUENTE = (Path(__file__).resolve().parents[1] / "function_app.py").read_text(encoding="utf-8")


def test_timer_cada_hora_con_lock_y_los_tres_cli():
    assert 'schedule="0 15 * * * *"' in FUENTE
    assert '_con_lock("devops.sincronizar", _sincronizar)' in FUENTE
    for cli in ("importar_azure_devops", "importar_iteraciones", "importar_workitems"):
        assert f'_run("cli.{cli}")' in FUENTE
