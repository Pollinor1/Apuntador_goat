"""Pantalla de fecha al pulsar Entrenar."""
import os, sys, tempfile
from datetime import datetime, date
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "device"))
import app as A, buttons as B
n = 0
def check(name, cond, extra=""):
    global n
    assert cond, "FALLO: %s %s" % (name, extra); n += 1; print("ok  -", name)
cfg = A.load_cfg(None)
cfg.update(data_dir=tempfile.mkdtemp(), assume_time_ok=True, menu_inicio=False)
cfg["display"].update(sim=True, sim_out=os.path.join(HERE, "..", "docs", "capturas_fecha")); cfg["usb"]["enabled"] = False; cfg["sync"]["auto"] = False
btn = B.FakeButtons(); app = A.App(cfg, btn)
clock = []
app.set_clock = lambda e: clock.append(e) or True
def press(*ev):
    btn.press(*ev); app.step(0.01)
def cur(): return type(app.screen).__name__
app.draw(full=True)
press("ok")
check("Entrenar abre la pantalla de fecha", cur() == "FechaAsk")
fa = app.screen
hoy = datetime.now()
check("sale con la fecha actual", fa.v == [hoy.day, hoy.month, hoy.year], fa.v)
press("ok_long")
check("fecha correcta: OK largo sigue sin tocar el reloj", cur() == "SessionPick" and not clock)
app.pop(); press("ok")           # vuelve a Home -> otra vez Entrenar
press("back"); press("ok")
fa = app.screen
check("de nuevo la pantalla de fecha", cur() == "FechaAsk")
# poner 31/01/2027: día +? mes -> enero, año 2027
fa.v = [15, 1, 2026]; fa.f = 0
for _ in range(16): press("up")                     # día 15 -> 31
check("día 31", fa.v[0] == 31, fa.v)
press("ok"); press("down")                          # mes: 1 -> 12
check("mes baja a 12", fa.v[1] == 12, fa.v)
press("down")                                       # mes 11 (30 días) -> el día se ajusta
check("día se ajusta al mes (30)", fa.v[:2] == [30, 11], fa.v)
press("ok"); press("up")                            # año +1
y = fa.v[2]
press("ok")                                         # confirma
check("pasa a elegir sesión", cur() == "SessionPick")
check("cambia el reloj", len(clock) == 1)
d = datetime.fromtimestamp(clock[0])
check("con la fecha elegida", (d.day, d.month, d.year) == (30, 11, y), (d.day, d.month, d.year))
print("\n%d comprobaciones OK" % n)
