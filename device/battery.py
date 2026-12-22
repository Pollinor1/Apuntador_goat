"""Batería. Prueba, por este orden:
  1) UPS Lite por I2C: V1.3 (chip CW2015, dirección 0x62) y V1.2/anteriores (MAX17040, 0x36)
  2) el gestor de PiSugar (por si algún día cambias de placa)
Si no hay ninguno, devuelve None y la pantalla simplemente no enseña el porcentaje.
Solo usa la librería estándar (nada que instalar). Probar a mano:  python3 battery.py"""
import fcntl
import os
import re
import socket
import time

_CACHE = {"t": 0, "v": None}
I2C_SLAVE = 0x0703


def _i2c(addr, write, nread=0, bus=1):
    fd = os.open("/dev/i2c-%d" % bus, os.O_RDWR)
    try:
        fcntl.ioctl(fd, I2C_SLAVE, addr)
        os.write(fd, bytes(write))
        return os.read(fd, nread) if nread else b""
    finally:
        os.close(fd)


def upslite_pct(bus=1):
    """Porcentaje del UPS Lite (0-100) o None. El registro 0x04 trae el % entero y el 0x05 las 256avas partes."""
    for addr, cw in ((0x62, True), (0x36, False)):
        try:
            if cw:
                _i2c(addr, [0x0A, 0x30], 0, bus)     # despierta el CW2015 (lo mismo que hace el script oficial)
            d = _i2c(addr, [0x04], 2, bus)
            if len(d) == 2:
                return d[0] + d[1] / 256.0
        except OSError:
            continue
    return None


def _ask_tcp(cmd, host="127.0.0.1", port=8423, timeout=1.0):
    with socket.create_connection((host, port), timeout=timeout) as s:
        s.settimeout(timeout)
        s.sendall((cmd + "\n").encode())
        return s.recv(256).decode(errors="ignore")


def _ask_unix(path, cmd, timeout=1.0):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect(path)
        s.sendall((cmd + "\n").encode())
        return s.recv(256).decode(errors="ignore")
    finally:
        s.close()


def parse(txt):
    m = re.search(r"(-?\d+(?:\.\d+)?)", txt or "")
    return float(m.group(1)) if m else None


def pisugar_pct():
    for f in (lambda: _ask_tcp("get battery"),
              lambda: _ask_unix("/tmp/pisugar-server.sock", "get battery"),
              lambda: _ask_unix("/tmp/pisugar.sock", "get battery")):
        try:
            v = parse(f())
            if v is not None:
                return v
        except Exception:
            continue
    return None


def read(ttl=60):
    """Porcentaje 0-100 o None. Se guarda 60 s para no molestar al bus."""
    now = time.time()
    if now - _CACHE["t"] < ttl:
        return _CACHE["v"]
    v = upslite_pct()
    if v is None:
        v = pisugar_pct()
    if v is not None:
        v = max(0.0, min(100.0, v))
    _CACHE.update(t=now, v=v)
    return v


if __name__ == "__main__":
    p = upslite_pct()
    print("UPS Lite:", "no responde por I2C" if p is None else "%.1f %%" % p)
    if p is None:
        q = pisugar_pct()
        print("PiSugar:", "no responde" if q is None else "%.1f %%" % q)
