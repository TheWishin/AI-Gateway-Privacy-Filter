@echo off
rem Gateway AI starten (Windows): starten.cmd [--port N] [--openai] [--anthropic]
rem Installiert beim ersten Start die Pakete mit uv und startet dann Gateway AI.
rem Nur ASCII. Das Paket enthaelt diese Datei mit CR LF; GATEWAY_NO_PAUSE spart das "pause".
setlocal
pushd "%~dp0" || goto no_folder

if not exist "pyproject.toml" goto not_extracted
if not exist "uv.lock" goto not_extracted

where uv >nul 2>nul
if errorlevel 1 goto no_uv

rem uv installiert in den Ordner .venv hier; ein anderer Ort oder fremde Python-Pfade aus der Umgebung gelten nicht.
set "UV_PROJECT_ENVIRONMENT="
set "VIRTUAL_ENV="
set "PYTHONPATH="
set "PYTHONHOME="
rem uv nimmt nur ein eigenes Python, nie ein installiertes System-Python (aeltere Python-Versionen scheitern unter Windows an Pfaden mit Umlauten).
set "UV_PYTHON_PREFERENCE=only-managed"

if not exist ".venv\Scripts\gateway-start.exe" echo Erster Start: uv laedt Python und die noetigen Pakete aus dem Internet. Das dauert etwa 1 bis 2 Minuten.
uv sync --frozen --no-dev
if errorlevel 1 goto sync_failed

".venv\Scripts\gateway-start.exe" %*
if errorlevel 1 goto failed
exit /b 0

:no_folder
echo Gateway AI kann den eigenen Ordner nicht oeffnen.
echo Entpacken Sie das Archiv auf ein lokales Laufwerk, zum Beispiel in den Ordner Downloads, und starten Sie dort starten.cmd.
goto failed

:not_extracted
echo Gateway AI ist nicht vollstaendig entpackt.
echo Entpacken Sie zuerst das ganze ZIP-Archiv: Rechtsklick auf die Datei, dann "Alle extrahieren".
echo Starten Sie danach starten.cmd im entpackten Ordner.
goto failed

:no_uv
echo Gateway AI braucht das Programm uv. Es ist auf diesem Rechner nicht installiert.
echo.
echo Installieren Sie uv in PowerShell mit:
echo   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
echo oder mit:
echo   winget install --id=astral-sh.uv -e
echo.
echo Anleitung: https://docs.astral.sh/uv/getting-started/installation/
echo Oeffnen Sie nach der Installation ein neues Fenster und starten Sie starten.cmd erneut.
goto failed

:sync_failed
echo.
echo Die Pakete liessen sich nicht installieren. Pruefen Sie die Internetverbindung und
echo starten Sie erneut. Hilft das nicht, aktualisieren Sie uv mit: uv self update
echo (bei einer Installation mit winget: winget upgrade --id=astral-sh.uv -e)
goto failed

:failed
if not defined GATEWAY_NO_PAUSE pause
exit /b 1
