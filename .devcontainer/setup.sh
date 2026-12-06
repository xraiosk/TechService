#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
python -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python backend/setup_env.py
.venv/bin/python backend/manage.py migrate
npm --prefix frontend ci
