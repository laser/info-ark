#!/bin/bash
# Run from the checked-out project. No shell profile edits or system installs.
set -euo pipefail
cd "$(dirname "$0")"
profile=${1:-standard}
case "$profile" in
  minimal|standard|complete|home|pi|mlx) ;;
  *) echo 'Usage: ./install.sh [minimal|standard|complete|home|pi|mlx]' >&2; exit 2 ;;
esac
mkdir -p cache logs installers models library/reference library/manuals
if [[ $profile == mlx ]]; then
  scripts/install-mlx
fi
if [[ ! -x .venv/bin/python ]]; then
  python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,11) else "Install Python 3.11+ with venv first")'
  python3 -m venv .venv
fi
.venv/bin/python -IB scripts/packs.py "$profile"
if scripts/link; then
  echo "Ready. Run info-ark up to open InfoArk."
else
  echo "Run $PWD/bin/info-ark up directly."
fi
