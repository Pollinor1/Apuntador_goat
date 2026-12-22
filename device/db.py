"""Almacén local en SQLite (en la micro SD). Todo se guarda aquí primero; la sincronización es aparte.

Tablas:
  sets    series actuales (src='dev' hechas aquí, src='sheet' bajadas de la hoja)
  log     registro histórico NUNCA borrado: fecha y hora real de cada serie guardada
  daily   registro diario por fecha (JSON)
  weekly  revisión semanal por nº de semana (JSON)
  plan    el plan de entrenamiento (se actualiza desde la hoja)
  outbox  lo que falta por subir a la hoja (la última versión de cada cosa)
  meta    cosas sueltas (inicio del plan, última sync...)
"""
import json
import os
import sqlite3
import threading
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))

SCHEMA = """
CREATE TABLE IF NOT EXISTS sets(id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL, ses TEXT, ej TEXT NOT NULL,
  serie INTEGER, kg REAL, reps INTEGER, rir INTEGER, notas TEXT DEFAULT '', src TEXT NOT NULL DEFAULT 'dev');
CREATE INDEX IF NOT EXISTS i_sets_ej ON sets(ej, date);
CREATE INDEX IF NOT EXISTS i_sets_date ON sets(date);
CREATE TABLE IF NOT EXISTS log(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, date TEXT, ses TEXT, ej TEXT,
  serie INTEGER, kg REAL, reps INTEGER, rir INTEGER, notas TEXT);
CREATE TABLE IF NOT EXISTS daily(date TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS weekly(semana INTEGER PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS plan(ses TEXT, n INTEGER, ej TEXT, det TEXT, series INTEGER, reps TEXT, notas TEXT, prime INTEGER);
CREATE TABLE IF NOT EXISTS outbox(id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT UNIQUE, kind TEXT, payload TEXT, ver INTEGER DEFAULT 1, ts TEXT);
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
"""

SESIONES = ["EMPUJES", "TIRONES", "PIERNA A", "TORSO COMPLETO", "PIERNA B"]


def now_iso():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today():
    return datetime.now().strftime("%Y-%m-%d")


class DB:
    def __init__(self, path):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self.path = path
        self.c = sqlite3.connect(path, timeout=15, check_same_thread=False)
        self.c.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.c.execute("PRAGMA synchronous=FULL")
        self.c.executescript(SCHEMA)
        if not self.c.execute("SELECT 1 FROM plan LIMIT 1").fetchone():
            self.set_plan(json.load(open(os.path.join(HERE, "plan_default.json"), encoding="utf-8")))

    # ---------- meta ----------
    def meta(self, k, default=None):
        with self.lock:
            r = self.c.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
        return r["v"] if r else default

    def set_meta(self, k, v):
        with self.lock, self.c:
            self.c.execute("INSERT INTO meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, str(v)))

    # ---------- plan ----------
    def set_plan(self, plan):
        with self.lock, self.c:
            self.c.execute("DELETE FROM plan")
            self.c.executemany("INSERT INTO plan VALUES(?,?,?,?,?,?,?,?)",
                               [(p["ses"], p["n"], p["ej"], p.get("det", ""), p["series"], json.dumps(p["reps"], ensure_ascii=False),
                                 p.get("notas", ""), 1 if p.get("prime") else 0) for p in plan])

    def sessions(self):
        with self.lock:
            rows = self.c.execute("SELECT DISTINCT ses FROM plan ORDER BY rowid").fetchall()
        order = [r["ses"] for r in rows]
        return order

    def exercises(self, ses):
        with self.lock:
            rows = self.c.execute("SELECT * FROM plan WHERE ses=? ORDER BY n, rowid", (ses,)).fetchall()
        return [dict(r, reps=json.loads(r["reps"]), prime=bool(r["prime"])) for r in rows]

    # ---------- series ----------
    def sets_of(self, date, ej):
        with self.lock:
            return [dict(r) for r in self.c.execute("SELECT * FROM sets WHERE date=? AND ej=? ORDER BY serie", (date, ej))]

    def done_today(self, date, ses):
        with self.lock:
            rows = self.c.execute("SELECT ej, COUNT(*) n FROM sets WHERE date=? AND ses=? GROUP BY ej", (date, ses)).fetchall()
        return {r["ej"]: r["n"] for r in rows}

    def last_time(self, ej, before=None):
        """Última sesión con ese ejercicio (anterior a 'before' si se da): (fecha, [series])."""
        q = "SELECT date FROM sets WHERE ej=?" + (" AND date<?" if before else "") + " ORDER BY date DESC LIMIT 1"
        with self.lock:
            r = self.c.execute(q, (ej, before) if before else (ej,)).fetchone()
            if not r:
                return None
            rows = self.c.execute("SELECT * FROM sets WHERE ej=? AND date=? ORDER BY serie", (ej, r["date"])).fetchall()
        return r["date"], [dict(x) for x in rows]

    def save_exercise(self, date, ses, ej, series, notas=""):
        """Guarda (o reemplaza) las series de ese ejercicio y día; deja constancia en el log y en la cola de subida."""
        series = [s for s in series if s.get("kg") is not None and s.get("reps") is not None]
        ts = now_iso()
        with self.lock, self.c:
            self.c.execute("DELETE FROM sets WHERE date=? AND ej=?", (date, ej))
            for i, s in enumerate(series):
                n = notas if i == 0 else ""
                self.c.execute("INSERT INTO sets(date,ses,ej,serie,kg,reps,rir,notas,src) VALUES(?,?,?,?,?,?,?,?,'dev')",
                               (date, ses, ej, s["serie"], s["kg"], s["reps"], s.get("rir"), n))
                self.c.execute("INSERT INTO log(ts,date,ses,ej,serie,kg,reps,rir,notas) VALUES(?,?,?,?,?,?,?,?,?)",
                               (ts, date, ses, ej, s["serie"], s["kg"], s["reps"], s.get("rir"), n))
            if series:
                self._queue("ex|%s|%s" % (date, ej), "ex", {
                    "type": "ex", "date": date, "sesion": ses, "ejercicio": ej, "notas": notas,
                    "series": [{"serie": s["serie"], "peso": s["kg"], "reps": s["reps"], "rir": s.get("rir")} for s in series]})

    def _queue(self, key, kind, payload):
        ts = now_iso()
        self.c.execute("INSERT INTO outbox(key,kind,payload,ver,ts) VALUES(?,?,?,1,?) "
                       "ON CONFLICT(key) DO UPDATE SET payload=excluded.payload, ver=outbox.ver+1, ts=excluded.ts",
                       (key, kind, json.dumps(payload, ensure_ascii=False), ts))

    # ---------- diario / semanal ----------
    def get_daily(self, date):
        with self.lock:
            r = self.c.execute("SELECT data FROM daily WHERE date=?", (date,)).fetchone()
        return json.loads(r["data"]) if r else {}

    def all_daily(self):
        with self.lock:
            return {r["date"]: json.loads(r["data"]) for r in self.c.execute("SELECT * FROM daily ORDER BY date")}

    def save_daily(self, date, data):
        clean = {k: v for k, v in data.items() if v is not None}
        with self.lock, self.c:
            cur = self.get_daily(date)
            cur.update(clean)
            self.c.execute("INSERT INTO daily(date,data) VALUES(?,?) ON CONFLICT(date) DO UPDATE SET data=excluded.data",
                           (date, json.dumps(cur, ensure_ascii=False)))
            self._queue("daily|" + date, "daily", dict(clean, type="daily", date=date))

    def get_weekly(self, n):
        with self.lock:
            r = self.c.execute("SELECT data FROM weekly WHERE semana=?", (n,)).fetchone()
        return json.loads(r["data"]) if r else {}

    def save_weekly(self, n, data):
        with self.lock, self.c:
            cur = self.get_weekly(n)
            cur.update(data)
            self.c.execute("INSERT INTO weekly(semana,data) VALUES(?,?) ON CONFLICT(semana) DO UPDATE SET data=excluded.data",
                           (n, json.dumps(cur, ensure_ascii=False)))
            self._queue("weekly|%d" % n, "weekly", dict(data, type="weekly", semana=n))

    # ---------- cola de subida ----------
    def pending(self):
        with self.lock:
            return [dict(r) for r in self.c.execute("SELECT * FROM outbox ORDER BY id")]

    def pending_count(self):
        with self.lock:
            return self.c.execute("SELECT COUNT(*) FROM outbox").fetchone()[0]

    def ack(self, rows, results):
        """Quita de la cola lo que se subió bien y no se ha vuelto a tocar mientras tanto."""
        by_id = {str(r["id"]): r for r in rows}
        errors = []
        with self.lock, self.c:
            for res in results:
                row = by_id.get(str(res.get("id")).split(":")[0])
                if not row:
                    continue
                if res.get("ok"):
                    self.c.execute("DELETE FROM outbox WHERE id=? AND ver=?", (row["id"], row["ver"]))
                else:
                    errors.append((row["key"], res.get("error")))
        return errors

    def items_for_push(self, rows):
        out = []
        for r in rows:
            p = json.loads(r["payload"])
            p["id"] = "%d:%d" % (r["id"], r["ver"])
            out.append(p)
        return out

    # ---------- aplicar lo que baja de la hoja ----------
    def apply_pull(self, data):
        with self.lock, self.c:
            pend = {r["key"] for r in self.c.execute("SELECT key FROM outbox")}
            if data.get("plan"):
                self.set_plan(data["plan"])
            hist = data.get("historial")
            if hist is not None:
                self.c.execute("DELETE FROM sets WHERE src='sheet'")
                keys = {}
                for d, ses, ej, serie, kg, reps, rir, notas in hist:
                    keys.setdefault((d, ej), []).append((d, ses, ej, serie, kg, reps, rir, notas))
                for (d, ej), rows in keys.items():
                    if "ex|%s|%s" % (d, ej) in pend:
                        continue
                    # la hoja manda: sus filas sustituyen a las que se hicieron aquí y ya están subidas
                    self.c.execute("DELETE FROM sets WHERE date=? AND ej=? AND src='dev'", (d, ej))
                    self.c.executemany("INSERT INTO sets(date,ses,ej,serie,kg,reps,rir,notas,src) VALUES(?,?,?,?,?,?,?,?,'sheet')", rows)
            for row in data.get("diario") or []:
                if "daily|" + row["fecha"] in pend:
                    continue
                vals = {k: v for k, v in row.items() if k not in ("fecha",) and v not in ("", None)}
                self.c.execute("INSERT INTO daily(date,data) VALUES(?,?) ON CONFLICT(date) DO UPDATE SET data=excluded.data",
                               (row["fecha"], json.dumps(vals, ensure_ascii=False)))
            for s in data.get("semanas") or []:
                if "weekly|%d" % s["semana"] in pend:
                    continue
                self.c.execute("INSERT INTO weekly(semana,data) VALUES(?,?) ON CONFLICT(semana) DO UPDATE SET data=excluded.data",
                               (s["semana"], json.dumps(s, ensure_ascii=False)))
            if data.get("inicio"):
                self.set_meta("inicio", data["inicio"])
            self.set_meta("last_pull", now_iso())

    # ---------- exportación ----------
    def export_log_csv(self):
        import csv
        import io
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["timestamp", "fecha", "sesion", "ejercicio", "serie", "peso_kg", "reps", "rir", "notas"])
        with self.lock:
            for r in self.c.execute("SELECT ts,date,ses,ej,serie,kg,reps,rir,notas FROM log ORDER BY id"):
                w.writerow(list(r))
        return buf.getvalue()
