@echo off
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
if not exist .venv (
  echo Criando ambiente virtual...
  %PY% -m venv .venv || goto erro
)
call .venv\Scripts\activate.bat
python -m pip install -q -r requirements.txt || goto erro
echo.
echo Painel em http://127.0.0.1:8000  (Ctrl+C para parar)
start "" http://127.0.0.1:8000
python -m uvicorn leadscorer.api:app --host 127.0.0.1 --port 8000
goto fim
:erro
echo Falhou. Confira se o Python 3.10+ esta instalado (python.org).
:fim
pause
