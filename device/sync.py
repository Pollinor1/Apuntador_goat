"""Sincronización con las hojas de Google. El mismo código sirve por WiFi (directo) y por USB (a través del PC).

Orden: 1) sube lo pendiente (push)  2) baja plan, historial, diario y semanas (pull).
Subir es idempotente: repetirlo no duplica nada, así que si se corta a medias no pasa nada."""
import json
import ssl
import subprocess
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone


class SyncError(Exception):
    pass


class HttpTransport:
    def __init__(self, url, token, timeout=25):
        self.url, self.token, self.timeout = url, token, timeout

    def call(self, action, **kw):
        body = json.dumps(dict(kw, k=self.token, action=action)).encode()
        req = urllib.request.Request(self.url, data=body, headers={"Content-Type": "application/json"}, method="POST")
        try:
            # Apps Script contesta con un 302 hacia script.googleusercontent.com; urllib lo sigue (pasa a GET) y devuelve el JSON.
            with urllib.request.urlopen(req, timeout=self.timeout, context=ssl.create_default_context()) as r:
                raw = r.read().decode("utf-8", "replace")
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise SyncError("sin conexión (%s)" % getattr(e, "reason", e))
        try:
            data = json.loads(raw)
        except ValueError:
            raise SyncError("respuesta rara del servidor")
        if not data.get("ok"):
            raise SyncError(data.get("error") or "error del servidor")
        return data


def set_system_time(epoch):
    try:
        subprocess.run(["date", "-u", "-s", "@%d" % int(epoch)], check=True, capture_output=True, timeout=5)
        return True
    except Exception:
        return False


def ntp_synced():
    try:
        out = subprocess.run(["timedatectl", "show", "-p", "NTPSynchronized", "--value"], capture_output=True, text=True, timeout=5)
        return out.stdout.strip() == "yes"
    except Exception:
        return False


def sync_once(db, transport, on_status=None, set_time=None):
    """Devuelve dict con lo que ha pasado. Lanza SyncError si no se pudo hablar con la hoja."""
    st = {"pushed": 0, "errors": [], "pulled": False}
    say = on_status or (lambda s: None)
    rows = db.pending()
    if rows:
        say("Subiendo %d…" % len(rows))
        items = db.items_for_push(rows)
        r = transport.call("push", items=items)
        st["errors"] = db.ack(rows, r.get("results", []))
        st["pushed"] = len(rows) - len(st["errors"])
    say("Bajando datos…")
    data = transport.call("pull")
    db.apply_pull(data)
    st["pulled"] = True
    if data.get("ahora") and set_time:
        try:
            ts = datetime.strptime(data["ahora"][:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
            set_time(ts)
        except ValueError:
            pass
    db.set_meta("last_sync", datetime.now().strftime("%Y-%m-%d %H:%M"))
    return st


class SyncManager:
    """Ejecuta la sincronización en un hilo para que la pantalla nunca se quede bloqueada."""

    def __init__(self, db, cfg, set_time=None):
        self.db, self.cfg, self.set_time = db, cfg, set_time
        self.status = ""            # texto para mostrar
        self.busy = False
        self.ok = None              # None = aún no intentado; True/False último intento
        self.last_try = 0
        self.fail_count = 0
        self.lock = threading.Lock()

    def configured(self):
        s = self.cfg.get("sync", {})
        return bool(s.get("url")) and bool(s.get("token")) and "PEGA" not in s.get("url", "")

    def transport(self):
        s = self.cfg["sync"]
        return HttpTransport(s["url"], s["token"], s.get("timeout", 25))

    def run_blocking(self, transport=None):
        if not self.lock.acquire(blocking=False):
            return None
        self.busy = True
        try:
            tr = transport or self.transport()
            st = sync_once(self.db, tr, lambda s: setattr(self, "status", s), self.set_time)
            self.ok, self.fail_count = True, 0
            n = len(st["errors"])
            self.status = "OK · subidos %d%s" % (st["pushed"], (" · %d con error" % n) if n else "")
            return st
        except SyncError as e:
            self.ok = False
            self.fail_count += 1
            self.status = "Falló: %s" % e
            return None
        except Exception as e:      # nunca tumbar el aparato por la sync
            self.ok = False
            self.fail_count += 1
            self.status = "Error: %s" % e
            return None
        finally:
            self.last_try = time.time()
            self.busy = False
            self.lock.release()

    def start(self, force=False):
        """Lanza la sync en segundo plano. Sin forzar, respeta una espera mínima tras fallos."""
        if self.busy or not self.configured():
            return False
        wait = 0 if force else min(60 * (2 ** self.fail_count), 900)
        if time.time() - self.last_try < wait:
            return False
        threading.Thread(target=self.run_blocking, daemon=True).start()
        return True
