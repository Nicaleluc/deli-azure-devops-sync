@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem Usar py si existe, sino python
where py >nul 2>nul
if %errorlevel%==0 (
    set "PY=py"
) else (
    set "PY=python"
)

:menu
cls
echo ============================================
echo  AZURE DEVOPS SYNC
echo ============================================
echo.
echo   1. Sincronizar todo (repos, iteraciones y work items)
echo   2. Solo repos, branches, commits y PRs
echo   3. Solo work items (incremental: nuevos + modificados)
echo   4. Backfill vinculo ticket (re-parsear local, sin API)
echo   5. Solo iteraciones (releases con fechas)
echo   0. Salir
echo.
set "opcion="
set /p opcion=Seleccione una opcion:

if "%opcion%"=="1" goto todo
if "%opcion%"=="2" goto catalogo
if "%opcion%"=="3" goto workitems
if "%opcion%"=="4" goto backfill
if "%opcion%"=="5" goto iteraciones
if "%opcion%"=="0" exit /b
goto menu

:todo
echo.
echo ============================================
echo  SINCRONIZAR TODO
echo ============================================
echo.
echo [1/3] Repos, branches, commits y PRs...
%PY% -u -m cli.importar_azure_devops
if errorlevel 1 (
    echo.
    echo  [error] Fallo la carga de repos. Revisar .env (AZURE_DEVOPS_* + SQL_*).
    pause
    goto menu
)
echo.
echo [2/3] Iteraciones...
%PY% -u -m cli.importar_iteraciones
echo.
echo [3/3] Work items (incremental)...
%PY% -u -m cli.importar_workitems
echo.
echo ============================================
echo  Sincronizacion finalizada
echo ============================================
pause
goto menu

:catalogo
cls
echo ============================================
echo  REPOS DE AZURE DEVOPS
echo ============================================
echo.
echo   1. Todo
echo   2. Solo repositorios
echo   3. Solo branches
echo   4. Solo commits
echo   5. Solo PRs
echo   0. Volver
echo.
set "sub="
set /p sub=Seleccione una opcion:
if "%sub%"=="1" %PY% -u -m cli.importar_azure_devops
if "%sub%"=="2" %PY% -u -m cli.importar_azure_devops --solo repositorios
if "%sub%"=="3" %PY% -u -m cli.importar_azure_devops --solo branches
if "%sub%"=="4" %PY% -u -m cli.importar_azure_devops --solo commits
if "%sub%"=="5" %PY% -u -m cli.importar_azure_devops --solo prs
if "%sub%"=="0" goto menu
echo.
echo ============================================
echo  Carga finalizada
echo ============================================
pause
goto menu

:workitems
echo.
echo ============================================
echo  AZURE DEVOPS: WORK ITEMS
echo ============================================
echo.
echo  Carga los work items NUEVOS y ACTUALIZA los
echo  modificados desde la ultima corrida (System.ChangedDate).
echo  Primera vez puede tardar mucho; despues es rapido.
echo  NO cerrar esta ventana.
echo.
%PY% -u -m cli.importar_workitems
echo.
echo ============================================
echo  Sincronizacion finalizada
echo ============================================
pause
goto menu

:iteraciones
echo.
%PY% -u -m cli.importar_iteraciones
pause
goto menu

:backfill
echo.
echo ============================================
echo  BACKFILL VINCULO TICKET (local, sin API)
echo ============================================
echo.
%PY% -u -m cli.importar_workitems --backfill-freshdesk
echo.
echo ============================================
echo  Backfill finalizado
echo ============================================
pause
goto menu
