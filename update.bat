@echo off
rem Windows launcher: double-click to run `python -m mlbmodel update`.
rem A thin wrapper; all logic lives in the mlbmodel package (see SPEC.md).
rem Extra arguments are passed through, e.g. update.bat --force-retrain
setlocal
cd /d "%~dp0"
set "STATUS=0"

rem Create .venv only if it does not exist; otherwise use it as is (no upgrades).
if exist ".venv\Scripts\python.exe" goto run

set "PY="
py -3.12 -c "import sys" >nul 2>&1 && set "PY=py -3.12"
if not defined PY python -c "import sys; sys.exit(sys.version_info[:2] != (3, 12))" >nul 2>&1 && set "PY=python"
if not defined PY goto no_python

echo First run: creating .venv with %PY% and installing requirements.txt (this takes a few minutes)...
%PY% -m venv .venv
if errorlevel 1 goto setup_failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto setup_failed
goto run

:no_python
echo.
echo ERROR: Python 3.12 was not found. Install it from python.org and run again.
goto fail

:setup_failed
if exist .venv rmdir /s /q .venv
echo.
echo ERROR: Setting up .venv failed (see the messages above). It was removed so the next run starts clean.
goto fail

:run
".venv\Scripts\python.exe" -m mlbmodel update %*
set "STATUS=%ERRORLEVEL%"

set "LR_report_html="
set "LR_log_file="
for /f "usebackq tokens=1,* delims==" %%A in (`".venv\Scripts\python.exe" -c "import json; d=json.load(open('logs/last_run.json')); print('report_html=' + d.get('report_html', '')); print('log_file=' + d.get('log_file', ''))"`) do set "LR_%%A=%%B"

echo.
if not "%STATUS%"=="0" goto run_failed
if not defined LR_report_html goto no_report
if not exist "%LR_report_html%" goto no_report
echo Update finished. Opening %LR_report_html%
start "" "%LR_report_html%"
goto done

:no_report
echo Update finished. No report was written.
goto done

:run_failed
echo ERROR: update failed with exit code %STATUS%. See the message above.
if defined LR_log_file echo Log file: %LR_log_file%
goto done

:fail
set "STATUS=1"

:done
echo.
pause
exit /b %STATUS%
