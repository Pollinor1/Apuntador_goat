#!/usr/bin/env python3
"""Prueba de botones: enseña en la terminal cada pulsación tal como la entiende el programa.

Uso (en la Raspberry, por SSH):   sudo python3 ~/apuntador/device/probar_botones.py
Para el servicio mientras prueba y lo arranca al salir (Ctrl+C). Lee los pines de config.json."""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT = {"up": 27, "down": 22, "ok": 13, "back": 19}
NOMBRE = {"up": "ARRIBA", "down": "ABAJO", "ok": "OK", "back": "ATRÁS"}
FISICO = {2: 3, 3: 5, 4: 7, 5: 29, 6: 31, 7: 26, 8: 24, 9: 21, 10: 19, 11: 23, 12: 32, 13: 33, 14: 8, 15: 10, 16: 36,
          17: 11, 18: 12, 19: 35, 20: 38, 21: 40, 22: 15, 23: 16, 24: 18, 25: 22, 26: 37, 27: 13}


def pines():
    p = dict(DEFAULT)
    try:
        p.update(json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8")).get("buttons", {}))
    except Exception:
        pass
    return p


def servicio(accion):
    try:
        subprocess.run(["systemctl", accion, "apuntador"], capture_output=True, timeout=20)
    except Exception:
        pass


def etiqueta(ev):
    base = ev.split("_")[0]
    suf = ""
    if ev.endswith("_hold"):
        suf = "  (mantenido: repite)"
    elif ev.endswith("_long"):
        suf = "  (pulsación LARGA)"
    return NOMBRE.get(base, base) + suf, base


def run(p, segundos=None, salida=print):
    from gpiozero import Button
    import buttons
    salida("Botones (número GPIO → pin físico):")
    for k in ("up", "down", "ok", "back"):
        salida("  %-7s GPIO%-2d  → pin %s" % (NOMBRE[k], p[k], FISICO.get(p[k], "?")))
    for k in ("up", "down", "ok", "back"):
        t = Button(p[k], pull_up=True)
        if t.is_pressed:
            salida("AVISO: %s se lee SIEMPRE pulsado. Revisa que su cable no toque GND ni otro cable." % NOMBRE[k])
        t.close()
    b = buttons.Buttons(p, hold=0.6)
    vistos = set()
    avisado = False
    salida("\nPulsa cada botón (corto, y uno largo). Ctrl+C para salir.\n")
    fin = time.time() + segundos if segundos else None
    while fin is None or time.time() < fin:
        ev = b.get(0.3)
        if not ev:
            continue
        txt, base = etiqueta(ev)
        salida("%s  %s" % (time.strftime("%H:%M:%S"), txt))
        vistos.add(base)
        if len(vistos) == 4 and not avisado:
            avisado = True
            salida("\n✔ Los 4 botones responden. Puedes seguir probando o salir con Ctrl+C.\n")
    return vistos


def main():
    if os.geteuid() != 0:
        print("Ejecútalo con sudo:  sudo python3 %s" % os.path.abspath(__file__))
        sys.exit(1)
    servicio("stop")
    try:
        run(pines())
    except KeyboardInterrupt:
        print("\nSaliendo…")
    finally:
        servicio("start")
        print("Servicio del apuntador arrancado otra vez.")


if __name__ == "__main__":
    main()
