#!/usr/bin/env bash
cd "$(dirname "$0")"
RT_DIR="${XDG_RUNTIME_DIR:-/tmp}/litio-$(id -u)"
mkdir -p -m 700 "$RT_DIR"
pgrep -f "[l]itio_daemon.py" >/dev/null || DISPLAY=${DISPLAY:-:0} python3 -u litio_daemon.py >"$RT_DIR/litio.log" 2>&1 &
