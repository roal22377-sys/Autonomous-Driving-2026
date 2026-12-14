#!/bin/bash
# Python >= 3.10 environment for tools/mlts_raceline.py (CasADi / IPOPT optimal control). The training venv
# (Python 3.8, tools/setup_train_env.sh) is not used: MLTS-point-mass needs Python >= 3.10.
#   tools/setup_mlts_env.sh [VENV]   (default ~/venv/mlts; needs uv or python3.10+)
set -e
VENV="${1:-$HOME/venv/mlts}"
if command -v uv >/dev/null; then
  uv venv -q -p 3.11 "$VENV"
  VIRTUAL_ENV="$VENV" uv pip install -q "numpy<2" scipy pandas casadi numba
else
  python3.11 -m venv "$VENV" && "$VENV/bin/pip" install -q "numpy<2" scipy pandas casadi numba
fi
"$VENV/bin/python" -c "import casadi, numba; print('[ok] casadi', casadi.__version__)"
