#!/usr/bin/env python3
"""Apuntador de entrenamientos · bucle principal.

Uso:  python3 app.py [--config config.json]        (en la Raspberry, lo arranca systemd)
      python3 app.py --sim                         (sin hardware: guarda PNG de cada pantalla)"""
import json
import os
import queue
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime

import battery
import db as dbm
import screens
import stats
import sync
import radio as radiom
import ui
import usblink
from display import make_display

HERE = os.path.dirname(os.path.abspath(__file__))

DEFAULT_CFG = {
    "data_dir": "/home/pi/apuntador-datos",
    "display": {"model": "epd2in13_V4", "rotate": 0, "full_every": 10, "sim": False},
    "buttons": {"up": 27, "down": 22, "ok": 13, "back": 19},
    "sync": {"url": "", "token": "", "timeout": 25, "auto": True},
    "usb": {"port": "/dev/ttyGS0", "enabled": True},
    "rest_seconds": 120, "rest_top_seconds": 180, "rest_refresh": 5,
    "kg_step": 2.5, "idle_sleep_seconds": 120, "auto_off_minutes": 0,
    "menu_inicio": True,      # al arrancar: APUNTAR / SINCRONIZAR / APAGAR (false = va directo al menú de antes, con WiFi)
}


def load_cfg(path):
    cfg = json.loads(json.dumps(DEFAULT_CFG))
    if path and os.path.exists(path):
        user = json.load(open(path, encoding="utf-8"))
        for k, v in user.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    return cfg


class App:
    def __init__(self, cfg, buttons, disp=None, db=None, usb_io=None):
        self.cfg = cfg
        os.makedirs(cfg["data_dir"], exist_ok=True)
        self.db = db or dbm.DB(os.path.join(cfg["data_dir"], "apuntador.db"))
        self.reports_dir = os.path.join(cfg["data_dir"], "reportes")
        self.disp = disp or make_display(cfg)
        self.W, self.H = self.disp.W, self.disp.H
        self.buttons = buttons
        self.stack = []
        self.stop = False
        self._toast = None
        self._full = False
        self.session_t0 = None
        self.last_input = time.time()
        self.asleep = False
        self.t_boot = time.time()
        self.boot_sync_done = False
        self.last_tick = 0
        self.time_ok = cfg.get("assume_time_ok") or sync.ntp_synced()
        self.radio = radiom.Radio(cfg)
        self.menu_inicio = bool(cfg.get("menu_inicio", True))
        self.sync = sync.SyncManager(self.db, cfg, set_time=self.set_time_from_server)
        self.usb = None
        if cfg.get("usb", {}).get("enabled", True):
            self.usb = usblink.UsbService(self.db, cfg, self.sync, self.reports_dir, set_time=self.set_time_from_pc, io=usb_io)
            threading.Thread(target=self.usb.run, daemon=True).start()
        if self.menu_inicio:
            self.boot_sync_done = True          # la sincronización se hace a mano desde SINCRONIZAR
            self.stack.append(screens.Inicio(self))
        else:
            self.stack.append(screens.Home(self))

    # ---------- reloj (la Pi Zero no tiene RTC) ----------
    def today(self):
        return dbm.today()

    def set_clock(self, epoch):
        ok = sync.set_system_time(epoch)
        self.time_ok = True
        return ok

    def set_time_from_server(self, epoch):
        if not sync.ntp_synced() and abs(time.time() - epoch) > 120:
            self.set_clock(epoch)
        elif abs(time.time() - epoch) <= 120:
            self.time_ok = True

    def set_time_from_pc(self, epoch):
        if abs(time.time() - float(epoch)) > 5:
            self.set_clock(float(epoch))
        self.time_ok = True

    # ---------- navegación ----------
    @property
    def screen(self):
        return self.stack[-1]

    def push(self, s):
        self.stack.append(s)

    def pop(self):
        if len(self.stack) > 1:
            self.stack.pop()
            self.screen.resume()

    def replace(self, s):
        self.stack[-1] = s

    def go_home(self):
        del self.stack[2 if self.menu_inicio else 1:]
        self.session_t0 = None
        self.screen.resume()

    def toast(self, msg):
        self._toast = msg

    def entrar_apuntar(self):
        """Del selector de inicio al menú principal, con WiFi y Bluetooth apagados."""
        self.radio.apuntar()
        self.sync.ok = None
        self.push(screens.Home(self))

    def after_save(self, force=False):
        if self.cfg["sync"].get("auto", True) and self.radio.wifi_on:
            self.sync.start(force=force)

    # ---------- información ----------
    def battery_pct(self):
        return battery.read()

    def ip(self):
        try:
            out = subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=2).stdout.split()
            return out[0] if out else ""
        except Exception:
            return ""

    def usb_connected(self):
        return bool(self.usb and self.usb.connected)

    def hdr_right(self, short=False):
        b = self.battery_pct()
        s = ("%d%%" % b) if b is not None else ""
        if not short:
            p = self.db.pending_count()
            if p:
                s += " ·%d" % p
            if self.sync.ok is False:
                s += " !"
            if self.usb_connected():
                s += " USB"
        return s.strip()

    # ---------- sistema ----------
    def full_refresh(self):
        self._full = True

    def shutdown(self):
        self.radio.restaurar()
        self.draw_message("Apagado.\nEspera a que se apague el LED\ny ya puedes cortar la corriente")
        self.disp.sleep()
        subprocess.Popen(["shutdown", "-h", "now"])
        self.stop = True

    def reboot(self):
        self.radio.restaurar()
        self.draw_message("Reiniciando…")
        subprocess.Popen(["reboot"])
        self.stop = True

    # ---------- dibujo ----------
    def draw_message(self, text):
        c = ui.Canvas(self.W, self.H)
        c.header("APUNTADOR")
        for i, ln in enumerate(text.split("\n")):
            c.text(c.W // 2, c.top + 10 + i * 16, ln, 12, True, anchor="ma")
        self.disp.show(c.to_1bit(), full=True, name="mensaje")

    def draw(self, full=False):
        c = ui.Canvas(self.W, self.H)
        self.screen.draw(c)
        if self._toast:
            t = c.fit(self._toast, c.W - 20, 11, True)
            w = c.tw(t, 11, True) + 14
            x0, y0 = (c.W - w) / 2, c.bottom - 24
            c.d.rectangle([x0, y0, x0 + w, y0 + 18], fill=255, outline=0, width=2)
            c.text(c.W / 2, y0 + 3, t, 11, True, anchor="ma")
            self._toast = None
        self.disp.show(c.to_1bit(), full=full or self._full, name=type(self.screen).__name__)
        self._full = False
        self.asleep = False

    # ---------- bucle ----------
    def handle(self, ev):
        self.last_input = time.time()
        self.screen.on(ev)

    def step(self, timeout=0.5):
        """Procesa un lote de eventos (o un tic de reloj). Devuelve True si se redibujó."""
        ev = self.buttons.get(timeout)
        now = time.time()
        if ev is None:
            return self.idle(now)
        self.handle(ev)
        for e in self.buttons.drain():
            self.handle(e)
        self.draw()
        self.last_tick = now
        return True

    def check_low_battery(self, now):
        """Apagado seguro con batería casi vacía (opcional: "low_battery_shutdown": 5 en config.json).
        Hace falta que lo lea dos veces seguidas (con un minuto entre una y otra) para no apagar por una lectura rara."""
        thr = self.cfg.get("low_battery_shutdown", 0)
        if not thr or now - getattr(self, "_bat_t", 0) < 60:
            return
        self._bat_t = now
        b = self.battery_pct()
        if b is not None and b <= thr:
            self._bat_low = getattr(self, "_bat_low", 0) + 1
            if self._bat_low >= 2 and not self.sync.busy:
                self.shutdown()
        else:
            self._bat_low = 0

    def idle(self, now):
        s = self.screen
        redraw = False
        if s.tick_every and now - self.last_tick >= s.tick_every:
            self.last_tick = now
            redraw = s.tick()
        if not self.boot_sync_done and now - self.t_boot > 15:
            self.boot_sync_done = True
            if self.cfg["sync"].get("auto", True):
                self.sync.start(force=True)
        sl = self.cfg.get("idle_sleep_seconds", 120)
        if sl and not self.asleep and now - self.last_input > sl:
            self.disp.sleep()
            self.asleep = True
        self.check_low_battery(now)
        off = self.cfg.get("auto_off_minutes", 0)
        if off and now - self.last_input > off * 60 and self.screen.auto_off and not self.sync.busy:
            self.shutdown()
        if redraw:
            self.draw()
        return redraw

    def run(self):
        self.draw(full=True)
        errors = 0
        while not self.stop:
            try:
                self.step(0.5)
                errors = 0
            except Exception:       # un fallo de una pantalla no debe dejar el aparato colgado
                import traceback
                traceback.print_exc()
                errors += 1
                try:
                    self.go_home()
                    self.draw(full=True)
                except Exception:
                    pass
                if errors > 20:
                    raise
                time.sleep(0.5)
        self.radio.restaurar()


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=os.path.join(HERE, "config.json"))
    ap.add_argument("--sim", action="store_true", help="sin hardware: PNG de cada pantalla en ./sim_out")
    ap.add_argument("--teclado", action="store_true", help="pantalla real pero sin botones: se maneja con el teclado por SSH (w s e q + Enter)")
    args = ap.parse_args(argv)
    cfg = load_cfg(args.config)
    if args.sim:
        cfg["display"].update(sim=True, sim_out=os.path.join(HERE, "sim_out"))
        cfg["data_dir"] = os.path.join(HERE, "sim_data")
        cfg["usb"]["enabled"] = False
        cfg["assume_time_ok"] = True
        import buttons as B
        btn = B.FakeButtons()
        threading.Thread(target=_keyboard, args=(btn,), daemon=True).start()
    elif args.teclado:
        import buttons as B
        btn = B.FakeButtons()
        threading.Thread(target=_keyboard, args=(btn,), daemon=True).start()
        print("Teclado: w=arriba s=abajo e=OK q=atrás (mayúscula = pulsación larga). Escribe letras y Enter, p. ej.  eee")
    else:
        import buttons as B
        btn = B.Buttons(cfg["buttons"], hold=0.6)
    app = App(cfg, btn)
    if app.menu_inicio:
        app.radio._cmd(["rfkill", "block", "bluetooth"])      # el Bluetooth nunca hace falta
    app.run()


def _keyboard(btn):
    """Simulador: escribe  w s e q  (arriba, abajo, ok, atrás) y Enter; mayúscula = pulsación larga."""
    m = {"w": "up", "s": "down", "e": "ok", "q": "back", "W": "up_hold", "S": "down_hold", "E": "ok_long", "Q": "back_long"}
    for line in sys.stdin:
        for ch in line.strip():
            if ch in m:
                btn.press(m[ch])


if __name__ == "__main__":
    main()
