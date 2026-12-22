#!/usr/bin/env python3
"""Puente PC ↔ aparato por USB. El aparato no necesita WiFi: usa el internet de tu PC para hablar con tus hojas.

  python pc_sync.py                 sincroniza (pone la hora, sube lo pendiente, baja plan e historial)
  python pc_sync.py --watch         se queda esperando: cada vez que conectas el aparato, sincroniza solo
  python pc_sync.py --reporte       muestra y copia al portapapeles el texto del reporte para tu entrenador (semana actual)
  python pc_sync.py --reporte 5     idem de la semana 5
  python pc_sync.py --export log.csv  guarda el registro completo con fecha y hora de cada serie

Necesita:  pip install pyserial   y el archivo pc_config.json con la URL de tu Apps Script."""
import argparse
import json
import os
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    sys.exit("Falta pyserial:  pip install pyserial")

HERE = os.path.dirname(os.path.abspath(__file__))


def load_url(path):
    try:
        return json.load(open(path, encoding="utf-8"))["url"]
    except Exception:
        sys.exit("No encuentro la URL. Crea %s con {\"url\": \"https://script.google.com/macros/s/.../exec\"}" % path)


def find_port(explicit=None):
    if explicit:
        return explicit
    for p in list_ports.comports():
        # el gadget serie de Linux se identifica como 0525:a4a7 ("Gadget Serial")
        if (p.vid, p.pid) == (0x0525, 0xA4A7) or "gadget" in (p.description or "").lower():
            return p.device
    return None


def call_sheet(url, req, timeout=60):
    body = json.dumps(req).encode()
    r = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(r, timeout=timeout, context=ssl.create_default_context()) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, OSError, ValueError) as e:
        return {"ok": False, "error": "el PC no llega a Google (%s)" % getattr(e, "reason", e)}


def send(ser, obj):
    ser.write((json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n").encode())
    ser.flush()


def read_json(ser, timeout=30):
    ser.timeout = timeout
    line = ser.readline()
    if not line:
        return None
    try:
        return json.loads(line.decode("utf-8", "replace"))
    except ValueError:
        return {}


def hello(ser):
    send(ser, {"cmd": "hello", "epoch": int(time.time())})
    for _ in range(5):
        m = read_json(ser, 3)
        if m and "ok" in m:
            return m
    return None


def do_sync(ser, url):
    h = hello(ser)
    if not h:
        print("El aparato no contesta. ¿Está encendido, con el cable en el puerto USB de DATOS y con el programa en marcha?")
        return False
    print("Aparato conectado · pendientes de subir: %s · última sync: %s" % (h.get("pending"), h.get("last_sync") or "nunca"))
    send(ser, {"cmd": "sync"})
    while True:
        m = read_json(ser, 90)
        if m is None:
            print("Se cortó la comunicación.")
            return False
        if "req" in m:
            send(ser, {"resp": call_sheet(url, m["req"])})
        elif m.get("done"):
            print(("OK · " if m.get("ok") else "FALLÓ · ") + (m.get("msg") or ""))
            return bool(m.get("ok"))


def copy_clip(text):
    try:
        if sys.platform.startswith("win"):
            subprocess.run("clip", input=text.encode("utf-16"), check=True, shell=True)
        elif sys.platform == "darwin":
            subprocess.run(["pbcopy"], input=text.encode(), check=True)
        else:
            subprocess.run(["xclip", "-selection", "clipboard"], input=text.encode(), check=True)
        return True
    except Exception:
        return False


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", help="p. ej. COM5 o /dev/ttyACM0 (si no, se busca solo)")
    ap.add_argument("--config", default=os.path.join(HERE, "pc_config.json"))
    ap.add_argument("--watch", action="store_true")
    ap.add_argument("--reporte", nargs="?", const=0, type=int)
    ap.add_argument("--export")
    a = ap.parse_args()
    url = load_url(a.config)

    while True:
        port = find_port(a.port)
        if not port:
            if not a.watch:
                sys.exit("No veo el aparato. Cable en el puerto USB de DATOS de la Raspberry (el del medio) y espera ~30 s tras encenderla.")
            time.sleep(2)
            continue
        try:
            ser = serial.Serial(port, 115200, timeout=5)
        except serial.SerialException as e:
            if not a.watch:
                sys.exit("No puedo abrir %s: %s" % (port, e))
            time.sleep(2)
            continue
        with ser:
            if a.reporte is not None:
                send(ser, {"cmd": "report", "n": a.reporte or None})
                m = read_json(ser, 10) or {}
                txt = m.get("text", "")
                print(txt)
                print("\n(copiado al portapapeles)" if copy_clip(txt) else "\n(no pude copiar al portapapeles; selecciona y copia)")
                return
            if a.export:
                send(ser, {"cmd": "export"})
                m = read_json(ser, 30) or {}
                open(a.export, "w", encoding="utf-8", newline="").write(m.get("csv", ""))
                print("Guardado en", a.export)
                return
            ok = do_sync(ser, url)
            if a.watch:
                print("Conectado y en espera: sincroniza solo si se lo pides desde el aparato (Sincronizar → OK). Ctrl+C para salir.")
                last = time.time()
                try:
                    while True:
                        ser.timeout = 2
                        line = ser.readline()
                        if line:
                            try:
                                m = json.loads(line.decode("utf-8", "replace"))
                            except ValueError:
                                m = {}
                            if m.get("want") == "sync":
                                do_sync(ser, url)
                        if time.time() - last > 30:        # aviso periódico: el aparato sabe que sigo aquí y se pone en hora
                            hello(ser)
                            last = time.time()
                except (serial.SerialException, OSError):
                    print("Se desconectó el aparato. Esperando a que lo vuelvas a conectar…")
        if not a.watch:
            sys.exit(0 if ok else 1)
        time.sleep(2)


if __name__ == "__main__":
    main()
