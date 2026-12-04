#!/usr/bin/env bash
APP_DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
cd "$APP_DIR" || exit 1
RT_DIR="${XDG_RUNTIME_DIR:-/tmp}/litio-$(id -u)"
mkdir -p -m 700 "$RT_DIR"
pgrep -f "[l]itio_daemon.py" >/dev/null || DISPLAY=${DISPLAY:-:0} nohup python3 -u "$APP_DIR/litio_daemon.py" >"$RT_DIR/litio.log" 2>&1 &
DISPLAY=${DISPLAY:-:0} nohup python3 "$APP_DIR/gui.py" "$@" >"$RT_DIR/gui.log" 2>&1 &
