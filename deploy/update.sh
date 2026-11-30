#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -n "$(git status --porcelain)" ]]; then
  echo "Deployment checkout has local changes; commit or resolve them before updating." >&2
  exit 1
fi
CONDA_EXE_PATH="${MATH_CONDA:-$HOME/miniconda3/bin/conda}"
"$CONDA_EXE_PATH" run -n alpha1 python deploy/manage.py backup
git pull --ff-only origin main
"$CONDA_EXE_PATH" run -n alpha1 python -m pip install -r requirements.txt
"$CONDA_EXE_PATH" run -n alpha1 python deploy/manage.py install
