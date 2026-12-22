"""USB de reserva: el aparato aparece como puerto serie en el PC (g_serial). El PC hace de puente a internet.

Protocolo (una línea JSON por mensaje):
  PC → aparato  {"cmd":"hello","epoch":1733500000}      pone la hora y devuelve el estado
  PC → aparato  {"cmd":"sync"}                          el aparato pide al PC sus llamadas a la hoja:
  aparato → PC  {"req":{"action":"push",...}}           el PC las reenvía a Apps Script
  PC → aparato  {"resp":{...}}                          …y devuelve la respuesta
  aparato → PC  {"done":true,"status":{...}}
  PC → aparato  {"cmd":"export"} / {"cmd":"report","n":5} / {"cmd":"reports"}
"""
import json
import os
import select
import time
import tty

from sync import SyncError, sync_once


class LineIO:
    def __init__(self, fd):
        self.fd = fd
        self.buf = b""

    @classmethod
    def open(cls, path):
        fd = os.open(path, os.O_RDWR | os.O_NOCTTY)
        try:
            tty.setraw(fd)
        except Exception:
            pass
        return cls(fd)

    def readline(self, timeout=1.0):
        end = time.time() + timeout
        while b"\n" not in self.buf:
            left = end - time.time()
            if left <= 0:
                return None
            r, _, _ = select.select([self.fd], [], [], left)
            if not r:
                return None
            chunk = os.read(self.fd, 65536)
            if not chunk:
                raise EOFError
            self.buf += chunk
        line, self.buf = self.buf.split(b"\n", 1)
        return line.decode("utf-8", "replace").strip()

    def write(self, obj):
        data = (json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
        while data:
            n = os.write(self.fd, data)
            data = data[n:]

    def close(self):
        try:
            os.close(self.fd)
        except OSError:
            pass


class SerialTransport:
    """Misma interfaz que HttpTransport, pero las llamadas viajan por el cable hasta el PC."""
    def __init__(self, io, token, timeout=90):
        self.io, self.token, self.timeout = io, token, timeout

    def call(self, action, **kw):
        self.io.write({"req": dict(kw, k=self.token, action=action)})
        end = time.time() + self.timeout
        while time.time() < end:
            line = self.io.readline(max(0.1, end - time.time()))
            if not line:
                continue
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if "resp" in m:
                r = m["resp"]
                if not r.get("ok"):
                    raise SyncError(r.get("error") or "error")
                return r
        raise SyncError("el PC no responde")


class UsbService:
    """Hilo que escucha en el puerto serie del aparato. Si no hay cable o el puerto no existe, reintenta."""

    def __init__(self, db, cfg, sync_mgr, reports_dir, set_time=None, io=None, on_event=None):
        self.db, self.cfg, self.mgr, self.reports_dir = db, cfg, sync_mgr, reports_dir
        self.set_time, self.io, self.on_event = set_time, io, on_event or (lambda *_: None)
        self.stop = False
        self.last_seen = 0
        self.want = False

    @property
    def connected(self):
        """¿Hay un PC con pc_sync en marcha al otro lado? (se renueva con cada mensaje suyo)"""
        return time.time() - self.last_seen < 90

    def request_sync(self):
        """Pide al PC que sincronice (solo funciona si pc_sync.py está en marcha en modo --watch)."""
        self.want = True

    def run(self):
        path = self.cfg.get("usb", {}).get("port", "/dev/ttyGS0")
        while not self.stop:
            try:
                io = self.io or LineIO.open(path)
            except OSError:
                time.sleep(5)
                continue
            try:
                self.serve(io)
            except (EOFError, OSError):
                pass
            finally:
                self.last_seen = 0
                if self.io is None:
                    io.close()
                else:
                    return
            time.sleep(1)

    def serve(self, io):
        while not self.stop:
            if self.want:
                self.want = False
                io.write({"want": "sync"})
            line = io.readline(1.0)
            if line is None:
                continue
            try:
                m = json.loads(line)
            except ValueError:
                continue
            cmd = m.get("cmd")
            if not cmd:
                continue
            self.last_seen = time.time()
            self.on_event("usb")
            getattr(self, "cmd_" + cmd, self.cmd_unknown)(io, m)

    def cmd_unknown(self, io, m):
        io.write({"ok": False, "error": "comando desconocido"})

    def cmd_hello(self, io, m):
        if m.get("epoch") and self.set_time:
            self.set_time(m["epoch"])
        io.write({"ok": True, "pending": self.db.pending_count(), "last_sync": self.db.meta("last_sync", "")})

    def cmd_sync(self, io, m):
        tr = SerialTransport(io, self.cfg.get("sync", {}).get("token", ""))
        st = self.mgr.run_blocking(tr)
        io.write({"done": True, "ok": st is not None, "status": st or {}, "msg": self.mgr.status})

    def cmd_export(self, io, m):
        io.write({"ok": True, "csv": self.db.export_log_csv()})

    def cmd_reports(self, io, m):
        files = sorted(os.listdir(self.reports_dir)) if os.path.isdir(self.reports_dir) else []
        io.write({"ok": True, "files": files})

    def cmd_report(self, io, m):
        import stats
        n = m.get("n") or stats.week_of(self.db)
        io.write({"ok": True, "n": n, "text": stats.report_text(self.db, n)})
