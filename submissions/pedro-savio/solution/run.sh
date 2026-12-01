#!/usr/bin/env bash
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q -r requirements.txt
echo "Painel em http://127.0.0.1:8000"
python -m uvicorn leadscorer.api:app --host 127.0.0.1 --port 8000
