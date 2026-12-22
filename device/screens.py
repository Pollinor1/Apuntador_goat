"""Todas las pantallas. Cada una dibuja (draw) y reacciona a los botones (on)."""
import calendar
import re
import os
import socket
import subprocess
import time
from datetime import date, datetime, timedelta

import prime
import stats
from prime import fmt
from stats import es

UP, DOWN, OK, BACK = "up", "down", "ok", "back"
H_LIST = ("▲", "▼", "OK", "< atrás")
H_ADJ = ("+", "−", "OK >", "< atrás")


def fdate(iso):
    return "%s/%s" % (iso[8:10], iso[5:7])


class Screen:
    tick_every = None
    auto_off = False          # ¿puede el apagado automático por inactividad actuar estando en esta pantalla?

    def __init__(self, app):
        self.app = app

    def draw(self, c):
        pass

    def on(self, ev):
        if ev in (BACK, "back_long"):
            self.app.pop()

    def tick(self):
        return False

    def resume(self):
        """Se llama cuando la pantalla vuelve a ser la visible (al cerrar otra encima)."""


# ---------------------------------------------------------------- listas
class ListScreen(Screen):
    ROW = 14

    def __init__(self, app, title, hints=H_LIST):
        super().__init__(app)
        self.title, self.hints, self.sel, self.top = title, hints, 0, 0

    def items(self):          # [(label, right, action)]
        return []

    def draw(self, c):
        its = self.items()
        c.header(self.title, self.app.hdr_right())
        rows = max(1, (c.bottom - c.top) // self.ROW)
        self.sel = min(self.sel, max(0, len(its) - 1))
        if self.sel < self.top:
            self.top = self.sel
        if self.sel >= self.top + rows:
            self.top = self.sel - rows + 1
        for i in range(rows):
            k = self.top + i
            if k >= len(its):
                break
            lab, right, _ = its[k]
            c.row(c.top + i * self.ROW, self.ROW, lab, right, sel=(k == self.sel))
        if len(its) > rows:       # barra de desplazamiento
            h = c.bottom - c.top
            bh = max(6, h * rows // len(its))
            by = c.top + (h - bh) * self.top // max(1, len(its) - rows)
            c.d.rectangle([c.W - 2, by, c.W - 1, by + bh], fill=0)
        c.footer(self.hints)

    def on(self, ev):
        its = self.items()
        n = len(its)
        if ev == UP:
            self.sel = (self.sel - 1) % n
        elif ev == DOWN:
            self.sel = (self.sel + 1) % n
        elif ev == "up_hold":
            self.sel = max(0, self.sel - 3)
        elif ev == "down_hold":
            self.sel = min(n - 1, self.sel + 3)
        elif ev == OK:
            act = its[self.sel][2]
            if act:
                act()
        elif ev in (BACK, "back_long"):
            self.app.pop()


class Inicio(Screen):
    """Selector de arranque: APUNTAR (sin WiFi ni Bluetooth) / SINCRONIZAR (WiFi + SSH) / APAGAR."""
    auto_off = True
    OPCIONES = ("APUNTAR", "SINCRONIZAR", "APAGAR")

    def __init__(self, app):
        super().__init__(app)
        self.sel = 0

    def resume(self):
        self.app.radio.apuntar()          # al volver aquí, WiFi y Bluetooth apagados otra vez

    def draw(self, c):
        a = self.app
        c.header("APUNTADOR", a.hdr_right(short=True))
        n = len(self.OPCIONES)
        h = (c.bottom - c.top) // n
        for i, lab in enumerate(self.OPCIONES):
            y = c.top + i * h
            if i == self.sel:
                c.d.rectangle([3, y + 1, c.W - 4, y + h - 2], fill=0)
            else:
                c.d.rectangle([3, y + 1, c.W - 4, y + h - 2], outline=0, width=1)
            c.text(c.W // 2, y + h // 2, lab, 16, True, 255 if i == self.sel else 0, anchor="mm")
        c.footer(("▲", "▼", "OK", ""))

    def on(self, ev):
        a = self.app
        n = len(self.OPCIONES)
        if ev in (UP, "up_hold"):
            self.sel = (self.sel - 1) % n
        elif ev in (DOWN, "down_hold"):
            self.sel = (self.sel + 1) % n
        elif ev == OK:
            if self.sel == 0:
                a.entrar_apuntar()
            elif self.sel == 1:
                a.push(ModoSync(a))
            else:
                a.push(ConfirmYN(a, "APAGAR", "¿Apagar el aparato?", a.shutdown))


class ModoSync(Screen):
    """WiFi encendido: sincroniza con las hojas y se queda así (SSH disponible) hasta que pulses OK (apaga) o ATRÁS (menú)."""
    tick_every = 1

    def __init__(self, app):
        super().__init__(app)
        self.msg = "Conectando WiFi…"
        self.hilo = None
        self._last = None
        self._ip, self._ipt = "", 0
        app.radio.wifi(True)
        self.lanzar()

    def ocupado(self):
        return bool(self.hilo and self.hilo.is_alive()) or self.app.sync.busy

    def lanzar(self):
        if self.ocupado():
            return
        import threading

        def go():
            a = self.app
            self.msg = "Conectando WiFi…"
            if not a.radio.esperar(45):
                self.msg = "Sin WiFi: acércate al router"
                return
            if not a.sync.configured():
                self.msg = "Falta URL/clave en config.json"
                return
            self.msg = ""
            a.sync.run_blocking()
        self.hilo = threading.Thread(target=go, daemon=True)
        self.hilo.start()

    def estado(self):
        a = self.app
        if self.msg:
            return self.msg
        return a.sync.status or "…"

    def tick(self):
        a = self.app
        if time.time() - self._ipt > 4:
            self._ip, self._ipt = a.ip(), time.time()
        cur = (self.estado(), a.db.pending_count(), self._ip, self.ocupado())
        ch = cur != self._last
        self._last = cur
        return ch

    def draw(self, c):
        a = self.app
        if not self._ipt:
            self._ip, self._ipt = a.ip(), time.time()
        c.header("SINCRONIZAR", a.hdr_right(short=True))
        y = c.top + 4
        c.text(4, y, self.estado(), 13, True, width=c.W - 8)
        c.text(4, y + 20, "Pendientes: %d" % a.db.pending_count(), 11)
        c.text(4, y + 36, "IP: %s" % (self._ip or "—"), 11, width=c.W - 8)
        host = socket.gethostname()
        c.text(4, y + 50, "ssh pi@%s.local" % host, 11, width=c.W - 8)
        c.footer(("reintentar", "", "OK apagar", "< menú"))

    def on(self, ev):
        a = self.app
        if ev in (UP, DOWN):
            self.lanzar()
        elif ev in (OK, "ok_long"):
            if self.ocupado():
                a.toast("Espera: sincronizando")
            else:
                a.shutdown()
        elif ev == BACK:
            if self.ocupado():
                a.toast("Espera: sincronizando")
            else:
                a.pop()
        elif ev == "back_long":
            a.pop()


class Home(ListScreen):
    auto_off = True

    def __init__(self, app):
        super().__init__(app, "APUNTADOR")

    def on(self, ev):
        if ev in (BACK, "back_long"):
            if self.app.menu_inicio:
                self.app.session_t0 = None
                self.app.pop()                   # vuelve al selector de inicio
            return
        super().on(ev)

    def items(self):
        a, db = self.app, self.app.db
        hoy = db.get_daily(a.today())
        diario = "OK" if hoy.get("peso") is not None else ""
        items = [
            ("Entrenar", "", lambda: a.push(FechaAsk(a) if a.cfg.get("pedir_fecha", True) else SessionPick(a))),
            ("Diario de hoy", diario, lambda: a.push(FechaAsk(a, lambda: DailyFlow(a).start())) if a.cfg.get("pedir_fecha", True) else DailyFlow(a).start()),
            ("Revisión semanal", "S%d" % stats.week_of(db), lambda: WeeklyFlow(a).start()),
            ("Métricas", "", lambda: a.push(MetricsMenu(a))),
        ]
        if not a.menu_inicio:            # con el selector de inicio, sincronizar se hace desde SINCRONIZAR
            pend = db.pending_count()
            s = "%d pend." % pend if pend else ("al día" if a.sync.ok else "")
            items.append(("Sincronizar", s, lambda: a.push(SyncScreen(a))))
        items.append(("Ajustes", "", lambda: a.push(Settings(a))))
        return items


class FechaAsk(Screen):
    """Al pulsar Entrenar: pide el día, el mes y el año (la Pi no tiene reloj propio y la fecha puede estar mal).
    Sale con la fecha que cree la Pi: si es correcta, mantén OK (pulsación larga) para seguir."""
    def __init__(self, app, siguiente=None):
        super().__init__(app)
        self.siguiente = siguiente          # qué abrir después (por defecto: elegir sesión de entreno)
        n = datetime.now()
        self.hoy = n.date()
        self.v = [n.day, n.month, n.year]
        self.f = 0
        self.names = ["DÍA", "MES", "AÑO"]

    def clamp(self):
        self.v[0] = min(self.v[0], calendar.monthrange(self.v[2], self.v[1])[1])

    def on(self, ev):
        lim = [(1, 31), (1, 12), (2024, 2100)]
        if ev in (UP, DOWN, "up_hold", "down_hold"):
            d = 1 if ev.startswith("up") else -1
            lo, hi = lim[self.f]
            if self.f == 0:
                hi = calendar.monthrange(self.v[2], self.v[1])[1]
            self.v[self.f] = (self.v[self.f] + d - lo) % (hi - lo + 1) + lo
            self.clamp()
        elif ev == OK:
            if self.f < 2:
                self.f += 1
            else:
                self.listo()
        elif ev == "ok_long":
            self.listo()
        elif ev == BACK:
            if self.f:
                self.f -= 1
            else:
                self.app.pop()
        elif ev == "back_long":
            self.app.pop()

    def listo(self):
        a = self.app
        d = date(self.v[2], self.v[1], self.v[0])
        if d != self.hoy:                       # solo toca el reloj si has cambiado la fecha (se conserva la hora)
            n = datetime.now()
            a.set_clock(datetime(d.year, d.month, d.day, n.hour, n.minute).timestamp())
            a.toast("Fecha guardada")
        if self.siguiente:
            a.pop()
            self.siguiente()
        else:
            a.replace(SessionPick(a))

    def draw(self, c):
        c.header("¿QUÉ DÍA ES HOY?", "")
        w = (c.W - 8) // 3
        for i in range(3):
            c.box(4 + i * w, c.top + 8, w - 3, 46, self.names[i], "%d" % self.v[i] if i == 2 else "%02d" % self.v[i], i == self.f, 24)
        c.text(c.W // 2, c.top + 62, "OK pasa al siguiente · OK largo = listo", 9, anchor="ma")
        c.footer(H_ADJ)


def suggest_session(app):
    db = app.db
    ses = db.sessions()
    with db.lock:
        today = db.c.execute("SELECT ses FROM sets WHERE date=? ORDER BY id DESC LIMIT 1", (app.today(),)).fetchone()
        last = db.c.execute("SELECT ses FROM sets ORDER BY date DESC, id DESC LIMIT 1").fetchone()
    if today and today["ses"] in ses:
        return today["ses"]
    if last and last["ses"] in ses:
        return ses[(ses.index(last["ses"]) + 1) % len(ses)]
    return ses[0] if ses else None


class SessionPick(ListScreen):
    def __init__(self, app):
        super().__init__(app, "¿QUÉ TOCA?")
        self.off = 0
        self.sug = suggest_session(app)
        ses = app.db.sessions()
        self.sel = 1 + (ses.index(self.sug) if self.sug in ses else 0)

    def day(self):
        return (datetime.now().date() - timedelta(days=self.off)).strftime("%Y-%m-%d")

    def cycle(self):
        self.off = (self.off + 1) % 8

    def items(self):
        a = self.app
        label = "Fecha: %s %s" % ("hoy" if self.off == 0 else "hace %d d" % self.off, fdate(self.day()))
        out = [(label, "OK cambia", self.cycle)]
        done = {s: a.db.done_today(self.day(), s) for s in a.db.sessions()}
        for s in a.db.sessions():
            tag = "siguiente" if s == self.sug else ""
            if done[s]:
                tag = "hecho %d ej" % len(done[s])
            out.append((s.title(), tag, (lambda s=s: a.push(ExerciseList(a, s, self.day())))))
        return out


class ExerciseList(ListScreen):
    def __init__(self, app, ses, day):
        super().__init__(app, "%s · %s" % (ses, fdate(day)))
        self.ses, self.day = ses, day
        self.first = True
        if not app.session_t0:
            app.session_t0 = time.time()

    def resume(self):
        ex = self.app.db.exercises(self.ses)
        done = self.app.db.done_today(self.day, self.ses)
        nd = [i for i, e in enumerate(ex) if done.get(e["ej"], 0) < e["series"] and i > self.sel]
        nd = nd or [i for i, e in enumerate(ex) if done.get(e["ej"], 0) < e["series"]]
        self.sel = nd[0] if nd else len(ex)

    def items(self):
        a = self.app
        ex = a.db.exercises(self.ses)
        done = a.db.done_today(self.day, self.ses)
        out = []
        for e in ex:
            n = done.get(e["ej"], 0)
            right = ("OK" if n >= e["series"] else "%d/%d" % (n, e["series"])) if n else ("P" if e["prime"] else "")
            out.append(("%d %s" % (e["n"], e["ej"]), right, (lambda e=e: a.push(SetEntry(a, self.ses, e, self.day, len(ex))))))
        out.append(("Terminar sesión", "", lambda: a.push(Summary(a, self.ses, self.day))))
        if self.first:
            self.first = False
            nd = [i for i, e in enumerate(ex) if done.get(e["ej"], 0) < e["series"]]
            self.sel = nd[0] if nd else len(ex)
        return out


# ---------------------------------------------------------------- entrada de series
def lo_reps(txt, default=8):
    try:
        return int(str(txt).split("-")[0])
    except ValueError:
        return default


class SetEntry(Screen):
    def __init__(self, app, ses, ex, day, total):
        super().__init__(app)
        self.ses, self.ex, self.day, self.total = ses, ex, day, total
        self.n = ex["series"]
        self.sets = [dict(kg=s["kg"], reps=s["reps"], rir=s["rir"], serie=s["serie"]) for s in app.db.sets_of(day, ex["ej"])]
        self.hist = app.db.last_time(ex["ej"], before=day)
        self.step = 1.0 if "mancuerna" in (ex.get("det") or "").lower() else app.cfg.get("kg_step", 2.5)
        self.i = len(self.sets) if len(self.sets) < self.n else 0
        self.focus = 0
        self.load(self.i)

    def target(self, i):
        r = self.ex["reps"]
        return r[i] if i < len(r) else (r[-1] if r else "")

    def load(self, i):
        if i < len(self.sets):
            s = self.sets[i]
            self.kg, self.reps, self.rir = s["kg"], s["reps"], s["rir"]
        else:
            h = None
            if self.hist:
                h = next((x for x in self.hist[1] if x["serie"] == i + 1), None)
            if h:
                self.kg, self.reps, self.rir = h["kg"], h["reps"], h["rir"] if h["rir"] is not None else 0
            else:
                prev = self.sets[i - 1]["kg"] if i > 0 and self.sets else None
                self.kg = round(prev * 0.725 / 2.5) * 2.5 if prev else 0.0       # back off: -25/30 % según el plan
                self.reps, self.rir = lo_reps(self.target(i)), 0
        self.focus = 0

    def adjust(self, d, fast=False):
        if self.focus == 0:
            self.kg = max(0.0, round(self.kg + d * self.step * (4 if fast else 1), 2))
        elif self.focus == 1:
            self.reps = max(0, self.reps + d * (3 if fast else 1))
        else:
            self.rir = (self.rir + d) % 4

    def on(self, ev):
        if ev in (UP, DOWN):
            self.adjust(1 if ev == UP else -1)
        elif ev in ("up_hold", "down_hold"):
            self.adjust(1 if ev == "up_hold" else -1, True)
        elif ev == OK:
            if self.focus < 2:
                self.focus += 1
            else:
                self.commit()
        elif ev == "ok_long":
            self.commit()
        elif ev == BACK:
            if self.focus > 0:
                self.focus -= 1
            elif self.i > 0:
                self.i -= 1
                self.load(self.i)
            else:
                self.app.pop()
        elif ev == "back_long":
            self.app.pop()

    def commit(self):
        a = self.app
        s = dict(serie=self.i + 1, kg=float(self.kg), reps=int(self.reps), rir=int(self.rir))
        if self.i < len(self.sets):
            self.sets[self.i] = s
        else:
            self.sets.append(s)
        a.db.save_exercise(self.day, self.ses, self.ex["ej"], self.sets)
        if stats.is_pr(a.db, self.ex["ej"], self.day, s["kg"], s["reps"]):
            a.toast("¡RÉCORD! 1RM est. %s kg" % es(stats.e1rm(s["kg"], s["reps"])))
        if self.i < self.n - 1:
            self.i += 1
            self.load(self.i)
            a.push(Rest(a, self, self.i - 1))
        else:
            a.pop()

    def draw(self, c):
        a = self.app
        c.header("%d/%d %s" % (self.ex["n"], self.total, self.ex["ej"]), a.hdr_right(short=True))
        m = re.search(r"RIR\s*([0-9][0-9\-]*)", self.ex.get("notas") or "")
        orden = "Serie %d/%d: haz %s reps" % (self.i + 1, self.n, self.target(self.i))
        if m:
            orden += " · para en RIR " + m.group(1)
        c.text(4, c.top + 1, orden, 10, True, width=c.W - 8)
        y = c.top + 14
        c.box(3, y, 104, 40, "KG", fmt(self.kg), self.focus == 0, 24)
        c.box(110, y, 78, 40, "REPS", str(self.reps), self.focus == 1, 24)
        c.box(191, y, 56, 40, "RIR", str(self.rir), self.focus == 2, 24)
        y2 = y + 43
        if self.hist:
            sets = " · ".join("%s×%s" % (fmt(s["kg"]), s["reps"]) for s in self.hist[1])
            c.text(4, y2, "Últ. %s: %s" % (fdate(self.hist[0]), sets), 10, width=c.W - 8)
        else:
            c.text(4, y2, "Sin historial de este ejercicio", 10)
        if self.ex["prime"]:
            p = prime.prime_split(self.i + 1, self.kg, self.ex["ej"])
            if p and "mid" in p:
                c.text(4, y2 + 11, "PRIME  arriba %s · centro %s kg" % (fmt(p["top"]), fmt(p["mid"])), 10, True, width=c.W - 8)
                dis = []
                if p["top"]:
                    dis.append("arr " + prime.discos(p["top"]))
                if p["mid"]:
                    dis.append("cen " + prime.discos(p["mid"]))
                c.text(4, y2 + 22, " | ".join(dis), 9, width=c.W - 8)
            elif p and "err" in p:
                c.text(4, y2 + 11, p["err"], 10)
            else:
                c.text(4, y2 + 11, "PRIME: pon el peso total", 10)
        c.footer(H_ADJ)


class Rest(Screen):
    def __init__(self, app, entry, last_i):
        super().__init__(app)
        self.entry, self.t0 = entry, time.time()
        self.target = app.cfg.get("rest_top_seconds", 180) if last_i == 0 else app.cfg.get("rest_seconds", 120)
        self.tick_every = app.cfg.get("rest_refresh", 5)

    def el(self):
        return int(time.time() - self.t0)

    def tick(self):
        return True

    def on(self, ev):
        self.app.pop()

    def draw(self, c):
        e = self.el()
        ready = e >= self.target
        c.header("¡A POR LA SIGUIENTE!" if ready else "DESCANSO", self.app.hdr_right(short=True))
        c.text(c.W // 2, c.top + 4, "%d:%02d" % (e // 60, e % 60), 40, True, anchor="ma")
        c.text(c.W // 2, c.top + 50, "objetivo %d:%02d" % (self.target // 60, self.target % 60), 10, anchor="ma")
        en = self.entry
        i = en.i
        c.text(4, c.top + 63, "Sig. serie %d: %s kg × %s" % (i + 1, fmt(en.kg), en.reps), 11, True, width=c.W - 8)
        if en.ex["prime"]:
            p = prime.prime_split(i + 1, en.kg, en.ex["ej"])
            if p and "mid" in p:
                c.text(4, c.top + 76, "Prime: arriba %s · centro %s kg" % (fmt(p["top"]), fmt(p["mid"])), 10, width=c.W - 8)
        c.footer(("", "", "seguir", "seguir"))


class Summary(Screen):
    def __init__(self, app, ses, day):
        super().__init__(app)
        self.ses, self.day = ses, day
        db = app.db
        with db.lock:
            rows = db.c.execute("SELECT ej, kg, reps FROM sets WHERE date=? AND ses=?", (day, ses)).fetchall()
            prev = db.c.execute("SELECT MAX(date) d FROM sets WHERE ses=? AND date<?", (ses, day)).fetchone()
        self.n_sets = len(rows)
        self.n_ej = len({r["ej"] for r in rows})
        self.vol = sum((r["kg"] or 0) * (r["reps"] or 0) for r in rows)
        self.pv = None
        if prev and prev["d"]:
            with db.lock:
                pr = db.c.execute("SELECT kg, reps FROM sets WHERE date=? AND ses=?", (prev["d"], ses)).fetchall()
            self.pv = sum((r["kg"] or 0) * (r["reps"] or 0) for r in pr)
        self.dur = int((time.time() - app.session_t0) / 60) if app.session_t0 else None
        app.after_save(force=True)

    def on(self, ev):
        if ev in (OK, BACK, "ok_long", "back_long"):
            self.app.go_home()

    def draw(self, c):
        c.header("SESIÓN %s" % self.ses, self.app.hdr_right(short=True))
        c.text(4, c.top + 4, "%d ejercicios · %d series" % (self.n_ej, self.n_sets), 13, True)
        c.text(4, c.top + 24, "Volumen: %s kg" % es(self.vol, 0, True), 13, True)
        if self.pv:
            dp = (self.vol - self.pv) * 100.0 / self.pv
            c.text(4, c.top + 44, "vs anterior: %s%s %%" % ("+" if dp >= 0 else "", es(dp)), 12)
        if self.dur:
            c.text(4, c.top + 60, "Duración aprox.: %d min" % self.dur, 11)
        c.text(4, c.top + 76, "Guardado en la tarjeta SD", 10)
        c.footer(("", "", "OK inicio", "OK inicio"))


# ---------------------------------------------------------------- preguntas (diario / semanal)
NUM_FMT = {"peso": ("%.1f", " kg"), "pasos": ("%d", ""), "agua": ("%.1f", " L"), "semana": ("%d", "")}


class Ask(Screen):
    """Pantalla de UNA pregunta. El flujo que la contiene recibe el resultado."""

    def __init__(self, app, q, value, flow, pos):
        super().__init__(app)
        self.q, self.flow, self.pos = q, flow, pos
        k = q["kind"]
        if k == "opt":
            self.opts = q["opts"]
            self.sel = self.opts.index(value) if value in self.opts else q.get("def_idx", 0)
        else:
            self.val = value

    def draw(self, c):
        q = self.q
        c.header("%s · %s" % (self.flow.title, self.pos), self.app.hdr_right(short=True))
        y = c.top + 1
        for ln in c.wrap(q["t"], c.W - 8, 12, True)[:2]:
            c.text(4, y, ln, 12, True)
            y += 14
        y += 2
        k = q["kind"]
        if k == "opt":
            rows = max(1, (c.bottom - y) // 14)
            top = max(0, self.sel - rows + 1)
            for i in range(rows):
                j = top + i
                if j >= len(self.opts):
                    break
                c.row(y + i * 14, 14, self.opts[j], "", sel=(j == self.sel))
            c.footer(H_LIST)
        elif k == "num":
            f, unit = NUM_FMT.get(q["id"], ("%.1f", ""))
            c.text(c.W // 2, y + 2, (f % self.val).replace(".", ",") + unit, 34, True, anchor="ma")
            c.text(c.W // 2, c.bottom - 12, "mantener = rápido", 9, anchor="ma")
            c.footer(H_ADJ)
        elif k == "scale":
            w = (c.W - 12) // 5
            for i in range(1, 6):
                c.box(6 + (i - 1) * w, y, w - 3, 38, "", str(i), self.val == i, 24)
            c.text(c.W // 2, y + 42, "1 muy mal · 3 normal · 5 muy bien", 9, anchor="ma")
            c.footer(H_ADJ)
        elif k == "date":
            c.text(c.W // 2, y + 2, "%s" % datetime.strptime(self.val, "%Y-%m-%d").strftime("%d/%m/%Y"), 28, True, anchor="ma")
            c.text(c.W // 2, y + 36, ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"][datetime.strptime(self.val, "%Y-%m-%d").weekday()], 12, anchor="ma")
            c.footer(H_ADJ)

    def on(self, ev):
        k = self.q["kind"]
        if ev in (BACK, "back_long"):
            self.flow.back(self)
            return
        if ev in ("ok_long",):
            ev = OK
        if k == "opt":
            if ev == UP:
                self.sel = (self.sel - 1) % len(self.opts)
            elif ev == DOWN:
                self.sel = (self.sel + 1) % len(self.opts)
            elif ev == OK:
                self.flow.answer(self.q["id"], self.opts[self.sel])
        elif k == "num":
            st = self.q.get("step", 1)
            if ev in (UP, DOWN):
                self.val = round(self.val + (st if ev == UP else -st), 2)
            elif ev in ("up_hold", "down_hold"):
                self.val = round(self.val + (self.q.get("fast", st * 5)) * (1 if ev == "up_hold" else -1), 2)
            elif ev == OK:
                self.flow.answer(self.q["id"], self.val)
            self.val = max(self.q.get("lo", 0), min(self.q.get("hi", 99999), self.val))
        elif k == "scale":
            if ev in (UP, "up_hold"):
                self.val = min(5, self.val + 1)
            elif ev in (DOWN, "down_hold"):
                self.val = max(1, self.val - 1)
            elif ev == OK:
                self.flow.answer(self.q["id"], self.val)
        elif k == "date":
            d = datetime.strptime(self.val, "%Y-%m-%d").date()
            if ev in (UP, "up_hold"):
                d = d + timedelta(days=1)
            elif ev in (DOWN, "down_hold"):
                d = d - timedelta(days=1)
            if d <= date.today() + timedelta(days=0):
                self.val = d.strftime("%Y-%m-%d")
            if ev == OK:
                self.flow.answer(self.q["id"], self.val)


class Confirm(Screen):
    """Resumen final con scroll. OK = guardar."""

    def __init__(self, app, title, lines, on_yes, ok_label="OK guardar", on_back=None):
        super().__init__(app)
        self.title, self.lines, self.on_yes, self.ok_label, self.off = title, lines, on_yes, ok_label, 0
        self.on_back = on_back

    def draw(self, c):
        c.header(self.title, self.app.hdr_right(short=True))
        rows = (c.bottom - c.top) // 11
        wrapped = []
        for ln in self.lines:
            wrapped += c.wrap(ln, c.W - 10, 10)
        self.off = max(0, min(self.off, max(0, len(wrapped) - rows)))
        for i in range(rows):
            if self.off + i < len(wrapped):
                c.text(4, c.top + 1 + i * 11, wrapped[self.off + i], 10)
        if len(wrapped) > rows:
            c.text(c.W - 3, c.bottom - 10, "▼" if self.off + rows < len(wrapped) else "", 9, anchor="ra")
        c.footer(("▲", "▼", self.ok_label, "< atrás"))

    def on(self, ev):
        if ev in (UP, "up_hold"):
            self.off -= 1
        elif ev in (DOWN, "down_hold"):
            self.off += 1
        elif ev in (OK, "ok_long"):
            self.on_yes()
        elif ev in (BACK, "back_long"):
            (self.on_back or self.app.pop)()


class Flow:
    """Recorre una lista de preguntas con condiciones; Atrás vuelve a la anterior."""

    def __init__(self, app, title, questions):
        self.app, self.title, self.questions = app, title, questions
        self.ans = {}
        self.idx = 0
        self.started = False

    def visible(self):
        return [q for q in self.questions if not q.get("si") or all(self.ans.get(k) == v for k, v in q["si"].items())]

    def default(self, q):
        return self.ans.get(q["id"], q.get("def"))

    def start(self):
        self.idx = 0
        self.show(first=True)

    def show(self, first=False):
        vis = self.visible()
        if self.idx >= len(vis):
            self.finish()
            return
        q = vis[self.idx]
        scr = Ask(self.app, q, self.default(q), self, "%d/%d" % (self.idx + 1, len(vis)))
        (self.app.push if first else self.app.replace)(scr)

    def answer(self, qid, val):
        self.ans[qid] = val
        self.after_answer(qid)
        self.idx += 1
        self.show()

    def after_answer(self, qid):
        pass

    def back(self, scr=None):
        if self.idx == 0:
            self.app.pop()
        else:
            self.idx -= 1
            self.show()

    def back_from_confirm(self):
        self.idx = len(self.visible()) - 1
        self.show()

    def finish(self):
        pass


class DailyFlow(Flow):
    def __init__(self, app):
        db = app.db
        ses = db.sessions()
        notas = app.cfg.get("notas_rapidas", ["(sin nota)", "Hambre", "Enfermo", "Mal sueño", "Mucho estrés", "Mucho trabajo"])
        qs = [
            dict(id="fecha", t="¿Para qué día es el registro?", kind="date"),
            dict(id="tipo", t="¿Qué tipo de día es?", kind="opt", opts=["Entreno", "Descanso"]),
            dict(id="entreno", t="¿Qué has entrenado?", kind="opt", opts=[s.title() for s in ses] + ["Descanso"], si={"tipo": "Entreno"}),
            dict(id="peso", t="Peso en ayunas (kg)", kind="num", step=0.1, fast=0.5, lo=30, hi=250),
            dict(id="pasos", t="Pasos del día", kind="num", step=100, fast=1000, lo=0, hi=60000),
            dict(id="cardio", t="¿Cardio LISS de 30'?", kind="opt", opts=["Sí", "No"]),
            dict(id="agua", t="Litros de agua", kind="num", step=0.5, fast=1, lo=0, hi=12),
            dict(id="sensEntreno", t="Sensación en el entreno (1-5)", kind="scale", si={"tipo": "Entreno"}),
            dict(id="sensDieta", t="Sensación con la dieta (1-5)", kind="scale"),
            dict(id="recup", t="Recuperación / sueño (1-5)", kind="scale"),
            dict(id="libre", t="¿Comida libre hoy?", kind="opt", opts=["Sí", "No"]),
            dict(id="supl", t="¿Suplementación completa?", kind="opt", opts=["Sí", "No"]),
            dict(id="notas", t="Nota rápida (opcional)", kind="opt", opts=notas),
        ]
        super().__init__(app, "DIARIO", qs)
        self.notas0 = notas[0]
        self.ses_names = {s.title(): s for s in ses}
        self.ans["fecha"] = app.today()
        self.load_defaults(app.today())

    def load_defaults(self, day):
        a, db = self.app, self.app.db
        cur = db.get_daily(day)
        with db.lock:
            row = db.c.execute("SELECT ses FROM sets WHERE date=? ORDER BY id DESC LIMIT 1", (day,)).fetchone()
        entreno = cur.get("entreno") if cur.get("entreno") in [s.title() for s in db.sessions()] else None
        if row and not entreno:
            entreno = row["ses"].title()
        last_peso = None
        daily = db.all_daily()
        for d in sorted(daily, reverse=True):
            if d <= day and stats.tonum(daily[d].get("peso")):
                last_peso = stats.tonum(daily[d]["peso"])
                break
        defs = {
            "tipo": cur.get("tipo") or ("Entreno" if (row or entreno) else "Descanso"),
            "entreno": entreno or suggest_session(a).title(),
            "peso": stats.tonum(cur.get("peso")) or last_peso or 80.0,
            "pasos": int(stats.tonum(cur.get("pasos")) or 10000),
            "cardio": cur.get("cardio") or "Sí",
            "agua": stats.tonum(cur.get("agua")) or 3.0,
            "sensEntreno": int(stats.tonum(cur.get("sensEntreno")) or 3),
            "sensDieta": int(stats.tonum(cur.get("sensDieta")) or 3),
            "recup": int(stats.tonum(cur.get("recup")) or 3),
            "libre": cur.get("libre") or "No",
            "supl": cur.get("supl") or "Sí",
            "notas": cur.get("notas") or self.notas0,
        }
        for q in self.questions:
            if q["id"] in defs:
                q["def"] = defs[q["id"]]
        # lo ya respondido en esta pasada manda sobre los valores por defecto
        for k in list(self.ans):
            if k != "fecha":
                self.ans.pop(k)

    def after_answer(self, qid):
        if qid == "fecha":
            self.load_defaults(self.ans["fecha"])

    def finish(self):
        a = self.app
        r = self.ans
        data = {"tipo": r["tipo"], "entreno": "Descanso" if r["tipo"] == "Descanso" else r["entreno"],
                "peso": float(r["peso"]), "pasos": int(r["pasos"]), "cardio": r["cardio"], "agua": float(r["agua"]),
                "sensDieta": int(r["sensDieta"]), "recup": int(r["recup"]), "libre": r["libre"], "supl": r["supl"]}
        data["sensEntreno"] = int(r["sensEntreno"]) if r["tipo"] == "Entreno" else ""
        if r.get("notas") and r["notas"] != self.notas0:
            data["notas"] = r["notas"]
        self.data = data
        lines = ["%s · %s" % (fdate(r["fecha"]), data["entreno"] if data["tipo"] == "Entreno" else "Descanso"),
                 "Peso %s kg · Pasos %s" % (es(data["peso"]), es(data["pasos"], 0, True)),
                 "Cardio %s · Agua %s L" % (data["cardio"], es(data["agua"])),
                 "Sens. entreno %s · dieta %s · recup %s" % (data["sensEntreno"] or "-", data["sensDieta"], data["recup"]),
                 "Comida libre %s · Suplem. %s" % (data["libre"], data["supl"])]
        if data.get("notas"):
            lines.append("Nota: " + data["notas"])
        a.replace(Confirm(a, "DIARIO · guardar", lines, self.save, on_back=self.back_from_confirm))

    def save(self):
        self.app.db.save_daily(self.ans["fecha"], self.data)
        self.app.toast("Diario guardado")
        self.app.after_save(force=False)
        self.app.go_home()


PHRASES = {
    "dieta": ["Bien", "Muy bien", "Más hambre", "Regular", "Me salté algo", "Digestiones pesadas", "Enfermo, como he podido"],
    "entreno": ["Muy buenas", "Bien", "Regular, falta foco", "Fatal pero cumpliendo", "Me salté un día", "Enfermo"],
    "recup": ["Buena", "Normal", "Durmiendo mal", "Fatal", "Enfermo, insomnio", "Mucho trabajo"],
}


class WeeklyFlow(Flow):
    def __init__(self, app):
        db = app.db
        ph = app.cfg.get("frases", PHRASES)
        n0 = stats.week_of(db)
        # por defecto la semana que acaba de terminar si hoy es lunes-martes y ya tiene datos
        qs = [
            dict(id="semana", t="¿Qué semana revisas?", kind="num", step=1, fast=1, lo=1, hi=60),
            dict(id="fotos", t="¿Has hecho las fotos?", kind="opt", opts=["Sí", "No"]),
            dict(id="reporte", t="Estado del reporte", kind="opt", opts=["Pendiente", "Enviado", "Revisado"]),
            dict(id="dieta", t="Sensaciones con la dieta", kind="opt", opts=ph["dieta"]),
            dict(id="entreno", t="Sensaciones con el entreno", kind="opt", opts=ph["entreno"]),
            dict(id="recup", t="Recuperación, sueño, energía", kind="opt", opts=ph["recup"]),
        ]
        qs[0]["def"] = n0
        super().__init__(app, "SEMANAL", qs)

    def after_answer(self, qid):
        if qid == "semana":
            w = self.app.db.get_weekly(self.ans["semana"])
            for q in self.questions:
                if q["id"] in ("fotos", "reporte") and w.get(q["id"]):
                    q["def"] = w[q["id"]]

    def finish(self):
        a, r = self.app, self.ans
        n = int(r["semana"])
        sens = "Dieta: %s\nEntreno: %s\nRecuperación: %s" % (r["dieta"], r["entreno"], r["recup"])
        self.payload = {"fotos": r["fotos"], "reporte": r["reporte"], "sensaciones": sens}
        s = stats.week_summary(a.db, n)
        pages = [
            "SEMANA %d  (%s – %s)" % (n, fdate(s["del"]), fdate(s["al"])),
            "Peso medio: %s kg%s" % (es(s["pesoMedio"]), (" (%s%s)" % ("+" if s["delta"] >= 0 else "", es(s["delta"]))) if s["delta"] is not None else ""),
            "Pasos medios: %s · días 12k: %d" % (es(s["pasosMedios"], 0, True), s["dias12k"]),
            "Entrenos: %d · cardio: %d · agua: %s L" % (s["diasEntreno"], s["cardio"], es(s["agua"])),
            "Sens. entreno %s · dieta %s · recup %s" % (es(s["sensEntreno"]), es(s["sensDieta"]), es(s["recup"])),
            "Comidas libres: %d · Volumen: %s kg (%d series)" % (s["libres"], es(s["volumen"], 0, True), s["series"]),
            "",
            "TEXTO PARA TU ENTRENADOR:",
        ] + stats.report_text(a.db, n, self.payload).split("\n")
        self.n = n
        a.replace(Confirm(a, "SEMANA %d · repaso" % n, pages, self.save, "OK guardar", on_back=self.back_from_confirm))

    def save(self):
        a = self.app
        a.db.save_weekly(self.n, self.payload)
        txt = stats.report_text(a.db, self.n)
        try:
            os.makedirs(a.reports_dir, exist_ok=True)
            with open(os.path.join(a.reports_dir, "semana_%d.txt" % self.n), "w", encoding="utf-8") as f:
                f.write(txt + "\n")
        except OSError:
            pass
        a.toast("Semana %d guardada" % self.n)
        a.after_save(force=False)
        a.go_home()


# ---------------------------------------------------------------- métricas
class InfoScreen(Screen):
    def __init__(self, app, title, fn):
        super().__init__(app)
        self.title, self.fn = title, fn

    def draw(self, c):
        c.header(self.title, self.app.hdr_right(short=True))
        self.fn(c)
        c.footer(("", "", "", "< atrás"))

    def on(self, ev):
        if ev in (BACK, "back_long", OK):
            self.app.pop()


class MetricsMenu(ListScreen):
    def __init__(self, app):
        super().__init__(app, "MÉTRICAS")

    def items(self):
        a = self.app
        return [
            ("Peso (28 días)", "", lambda: a.push(InfoScreen(a, "PESO", self.peso))),
            ("Semanas", "", lambda: a.push(InfoScreen(a, "SEMANAS", self.semanas))),
            ("Volumen semanal", "", lambda: a.push(InfoScreen(a, "VOLUMEN / SEMANA", self.volumen))),
            ("Fuerza por ejercicio", "", lambda: a.push(ExercisePick(a))),
        ]

    def peso(self, c):
        ws = stats.weight_series(self.app.db, 28)
        vals = [p for _, p in ws]
        c.line_graph(4, c.top + 2, c.W - 8, 58, vals)
        got = [v for v in vals if v]
        if got:
            last7 = [v for v in vals[-7:] if v]
            prev7 = [v for v in vals[-14:-7] if v]
            m = stats.avg(last7)
            c.text(4, c.top + 64, "Último %s · media 7d %s" % (es(got[-1]), es(m)), 11, True)
            if m and prev7:
                d = m - stats.avg(prev7)
                c.text(4, c.top + 78, "vs 7 días anteriores: %s%s kg" % ("+" if d >= 0 else "", es(d)), 10)

    def semanas(self, c):
        db = self.app.db
        n = stats.week_of(db)
        c.text(4, c.top, "Sem   Peso    Pasos  Ent  Volumen", 9, True)
        y = c.top + 12
        for k in range(n, max(0, n - 6), -1):
            s = stats.week_summary(db, k)
            c.text(4, y, "S%d" % k, 10)
            c.text(34, y, es(s["pesoMedio"]), 10)
            c.text(94, y, es(s["pasosMedios"], 0, True), 10)
            c.text(142, y, str(s["diasEntreno"]), 10)
            c.text(170, y, es(s["volumen"], 0, True), 10)
            y += 12

    def volumen(self, c):
        db = self.app.db
        n = stats.week_of(db)
        ks = list(range(max(1, n - 7), n + 1))
        vols = [stats.week_summary(db, k)["volumen"] for k in ks]
        c.bars(6, c.top + 2, c.W - 12, 66, vols, ["S%d" % k for k in ks])
        c.text(4, c.top + 70, "Esta semana %s kg · anterior %s" % (es(vols[-1], 0, True), es(vols[-2], 0, True) if len(vols) > 1 else "-"), 10)


class ExercisePick(ListScreen):
    def __init__(self, app):
        super().__init__(app, "FUERZA · ejercicio")

    def items(self):
        a = self.app
        with a.db.lock:
            names = [r["ej"] for r in a.db.c.execute("SELECT ej FROM sets GROUP BY ej ORDER BY MAX(date) DESC")]
        return [(n, "", (lambda n=n: a.push(InfoScreen(a, "FUERZA", lambda c, n=n: self.card(c, n))))) for n in names] or [("Aún no hay series", "", None)]

    def card(self, c, ej):
        db = self.app.db
        s = stats.exercise_summary(db, ej)
        c.text(4, c.top, ej, 11, True, width=c.W - 8)
        if not s:
            return
        l, b = s["last"], s["best"]
        c.text(4, c.top + 14, "Última (%s): %s kg × %s" % (fdate(l["date"]), fmt(l["top_kg"]), l["top_reps"]), 10)
        c.text(4, c.top + 26, "Mejor 1RM est.: %s kg (%s)" % (es(b["e1rm"]), fdate(b["date"])), 10)
        pg = s["prog"]
        c.text(4, c.top + 38, "Progreso: %s · sesiones: %d" % ("%s%s kg" % ("+" if pg >= 0 else "", es(pg)) if pg is not None else "-", s["veces"]), 10)
        h = stats.exercise_history(db, ej, 12)
        c.line_graph(4, c.top + 52, c.W - 8, c.bottom - c.top - 54, [x["top_kg"] for x in h], labels=True)


# ---------------------------------------------------------------- sincronización y ajustes
class SyncScreen(Screen):
    tick_every = 1

    def __init__(self, app):
        super().__init__(app)
        self._last = None

    def tick(self):
        cur = (self.app.sync.status, self.app.sync.busy)
        ch = cur != self._last
        self._last = cur
        return ch

    def on(self, ev):
        if ev in (OK, "ok_long"):
            a = self.app
            if a.usb_connected():
                a.usb.request_sync()
                a.toast("Pidiendo sync al PC…")
            elif not a.radio.wifi_on:
                a.toast("WiFi apagado: usa SINCRONIZAR al inicio")
            elif not a.sync.configured():
                a.toast("Sin WiFi: usa el cable USB")
            else:
                a.sync.start(force=True)
        elif ev in (BACK, "back_long"):
            self.app.pop()

    def draw(self, c):
        a = self.app
        c.header("SINCRONIZAR", a.hdr_right(short=True))
        c.text(4, c.top + 2, "Pendiente de subir: %d" % a.db.pending_count(), 12, True)
        c.text(4, c.top + 18, "Última sync: %s" % (a.db.meta("last_sync", "nunca")), 10)
        st = a.sync.status or ("Pulsa OK para sincronizar" if a.sync.configured() else "WiFi sin configurar")
        for i, ln in enumerate(c.wrap(("… " if a.sync.busy else "") + st, c.W - 8, 10)[:2]):
            c.text(4, c.top + 32 + i * 11, ln, 10)
        if a.usb_connected():
            c.text(4, c.top + 58, "PC conectado por USB: OK sincroniza", 9, True)
        else:
            c.text(4, c.top + 58, "Sin WiFi: cable USB al PC y", 9)
            c.text(4, c.top + 68, "ejecuta  pc_sync.py --watch", 9, True)
        c.footer(("", "", "OK sincr.", "< atrás"))


class ConfirmYN(Screen):
    def __init__(self, app, title, line, yes):
        super().__init__(app)
        self.title, self.line, self.yes = title, line, yes

    def draw(self, c):
        c.header(self.title, "")
        for i, ln in enumerate(c.wrap(self.line, c.W - 10, 12, True)[:4]):
            c.text(5, c.top + 8 + i * 15, ln, 12, True)
        c.footer(("", "", "OK sí", "< no"))

    def on(self, ev):
        if ev in (OK, "ok_long"):
            self.yes()
        elif ev in (BACK, "back_long"):
            self.app.pop()


class TimeSet(Screen):
    def __init__(self, app):
        super().__init__(app)
        n = datetime.now()
        self.v = [n.year, n.month, n.day, n.hour, n.minute]
        self.f = 0
        self.names = ["AÑO", "MES", "DÍA", "HORA", "MIN"]

    def on(self, ev):
        lim = [(2024, 2100), (1, 12), (1, 31), (0, 23), (0, 59)]
        if ev in (UP, DOWN, "up_hold", "down_hold"):
            d = 1 if ev.startswith("up") else -1
            lo, hi = lim[self.f]
            self.v[self.f] = (self.v[self.f] + d - lo) % (hi - lo + 1) + lo
        elif ev == OK:
            if self.f < 4:
                self.f += 1
            else:
                try:
                    dt = datetime(*self.v)
                except ValueError:
                    self.app.toast("Fecha no válida")
                    return
                self.app.set_clock(dt.timestamp())
                self.app.pop()
                self.app.toast("Hora guardada")
        elif ev == BACK:
            if self.f:
                self.f -= 1
            else:
                self.app.pop()

    def draw(self, c):
        c.header("FECHA Y HORA", "")
        w = (c.W - 8) // 5
        for i in range(5):
            c.box(4 + i * w, c.top + 8, w - 3, 42, self.names[i], "%02d" % (self.v[i] % 100) if i == 0 else "%02d" % self.v[i], i == self.f, 20)
        c.text(c.W // 2, c.top + 56, "El aparato no tiene reloj propio:", 9, anchor="ma")
        c.text(c.W // 2, c.top + 66, "se corrige solo al sincronizar.", 9, anchor="ma")
        c.footer(H_ADJ)


class Settings(ListScreen):
    def __init__(self, app):
        super().__init__(app, "AJUSTES")

    def items(self):
        a = self.app
        bat = a.battery_pct()
        ip = a.ip()
        return [
            ("Fecha y hora", datetime.now().strftime("%d/%m %H:%M") + ("" if a.time_ok else " ?"), lambda: a.push(TimeSet(a))),
            ("Batería", "%d %%" % bat if bat is not None else "sin dato", None),
            ("Red", ip or "sin IP", None),
            ("USB al PC", "conectado" if a.usb_connected() else "—", None),
            ("Refrescar pantalla", "", a.full_refresh),
            ("Apagar", "", lambda: a.push(ConfirmYN(a, "APAGAR", "¿Apagar el aparato?", a.shutdown))),
            ("Reiniciar", "", lambda: a.push(ConfirmYN(a, "REINICIAR", "¿Reiniciar el aparato?", a.reboot))),
        ]
