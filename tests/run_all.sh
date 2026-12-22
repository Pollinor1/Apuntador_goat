#!/usr/bin/env bash
# Todas las pruebas (en el PC/sandbox, sin hardware). Necesita node y python3 con pyserial y gpiozero.
cd "$(dirname "$0")"
set -e
echo "== Apps Script (Code.gs) con hojas simuladas"; node gas_test.js | tail -1
echo "== Regla Prime contra el JS original del móvil"; node prime_check.js "${1:-/dev/null}" >/tmp/prime_js.json 2>/dev/null && python3 prime_test.py /tmp/prime_js.json || echo "(salto: pásame como argumento tu archivo ENTRENA .txt)"
echo "== Aparato completo: botones → pantallas → SD → hoja"; python3 sim_test.py | tail -2
echo "== USB con pc_sync.py"; python3 usb_test.py | tail -5
echo "== Pantalla Waveshare y botones (GPIO simulados)"; python3 hw_test.py | tail -6
