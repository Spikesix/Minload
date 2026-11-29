#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
[ -f minload/ui/Main.qml ] || { echo 'Incomplete source folder'; exit 1; }
ENV_DIR="${MINLOAD_VENV:-$PWD/.venv}"
[ -x "$ENV_DIR/bin/python" ] || python3 -m venv "$ENV_DIR"
if ! "$ENV_DIR/bin/python" -c 'from PySide6.QtQml import QQmlApplicationEngine; from PySide6.QtQuickControls2 import QQuickStyle' >/dev/null 2>&1; then
  printf 'Install Qt Essentials into %s? [y/N] ' "$ENV_DIR"
  read -r answer
  case "$answer" in y|Y) ;; *) exit 0;; esac
  "$ENV_DIR/bin/python" -m pip --no-cache-dir install 'PySide6-Essentials>=6.8,<7'
fi
exec "$ENV_DIR/bin/python" -u main.py "$@"
