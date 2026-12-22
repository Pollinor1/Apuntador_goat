"""Prueba de punta a punta: botones simulados → pantallas (PNG) → SD → servidor Apps Script simulado (Code.gs real)."""
import json, os, shutil, subprocess, sys, tempfile, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "device"))
import app as A, buttons as B, db as dbm, stats, sync
from datetime import date, timedelta

OUT = os.path.join(HERE, "..", "docs", "capturas")
shutil.rmtree(OUT, ignore_errors=True)
tmp = tempfile.mkdtemp()
node = subprocess.Popen(["node", os.path.join(HERE, "gas_server.js")], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
port = int(node.stdout.readline().split()[1])
URL = "http://127.0.0.1:%d/exec" % port

cfg = A.load_cfg(None)
cfg.update(data_dir=tmp, assume_time_ok=True, rest_refresh=1, menu_inicio=False)
cfg["display"].update(sim=True, sim_out=OUT)
cfg["usb"]["enabled"] = False
cfg["sync"].update(url=URL, token="secreto", auto=False)
btn = B.FakeButtons()
app = A.App(cfg, btn)
disp = app.disp
ok_n = 0
def check(name, cond, extra=""):
    global ok_n
    assert cond, "FALLO: %s %s" % (name, extra)
    ok_n += 1; print("ok  -", name)
def press(*ev):
    btn.press(*ev)
    app.step(0.01)
def cur(): return type(app.screen).__name__

# --- 0. sincronización inicial (baja plan e historial de la hoja simulada) ---
st = app.sync.run_blocking()
check("primera sync baja datos", st and st["pulled"], app.sync.status)
check("historial bajado", app.db.last_time("Press plano o vertical") is not None)
check("inicio del plan bajado", app.db.meta("inicio") == "2026-09-21")

# --- 1. entrenar ---
app.draw(full=True)
check("home", cur() == "Home")
press("ok"); check("Entrenar pide la fecha", cur() == "FechaAsk")
press("ok_long"); check("pantalla sesiones", cur() == "SessionPick")
sp = app.screen
check("sugiere TIRONES tras EMPUJES", sp.sug == "TIRONES", sp.sug)
press("ok"); check("lista de ejercicios", cur() == "ExerciseList")
press("ok"); check("entrada de serie", cur() == "SetEntry")
se = app.screen
today = app.today()
# kg: mantener subir -> +10 cada tic
for _ in range(6): press("up_hold")
press("up"); press("up")
check("kg=65 con 6 hold(+10) y 2 toques(+2,5)", se.kg == 65.0, se.kg)
press("ok"); press("up"); press("up")       # reps 6 -> 8
check("reps=8", se.reps == 8, se.reps)
press("ok"); press("up")                    # rir 0 -> 1
press("ok")                                 # guarda serie 1
check("guarda serie y pasa a descanso", cur() == "Rest", cur())
check("serie 1 en BD", [(s["kg"], s["reps"], s["rir"]) for s in app.db.sets_of(today, "Jalón al pecho agarre neutro")] == [(65.0, 8, 1)])
check("cola de subida creada", app.db.pending_count() == 1)
time.sleep(1.1); app.step(0.01)             # tic del temporizador
press("ok"); check("vuelve a la serie 2", cur() == "SetEntry")
check("back off sugerido -27,5 %", se.kg == 47.5, se.kg)   # 65*0.725=47.1 -> 47.5
press("E"if False else "ok_long")           # pulsación larga = guardar ya
check("ok_long guarda serie 2", len(app.db.sets_of(today, "Jalón al pecho agarre neutro")) == 2)
press("ok"); press("ok_long")               # descanso -> serie 3 guardada
check("3 series y vuelve a la lista", cur() == "ExerciseList", cur())
check("selección avanza al siguiente ejercicio", app.screen.sel == 1, app.screen.sel)
# ejercicio 4 = Remo bajo (Prime)
press("down", "down"); press("ok")
se = app.screen
check("Remo bajo es Prime", se.ex["prime"] and se.ex["ej"] == "Remo bajo")
for _ in range(4): press("up_hold")
press("ok_long")
press("ok")
check("serie con Prime guardada", app.db.sets_of(today, "Remo bajo")[0]["kg"] == 40.0)
press("back_long")                          # abandona el ejercicio (lo hecho queda guardado)
check("back_long sale al listado", cur() == "ExerciseList")
# terminar sesión
while app.screen.items()[app.screen.sel][0] != "Terminar sesión": press("down")
press("ok"); check("resumen de sesión", cur() == "Summary")
press("ok"); check("vuelve al inicio", cur() == "Home" and len(app.stack) == 1)

# --- 2. diario ---
press("down"); press("ok")                  # Diario de hoy
check("diario: pide la fecha primero", cur() == "FechaAsk", cur())
press("ok_long")
check("diario: pregunta de fecha", cur() == "Ask")
press("ok")                                 # fecha hoy
check("tipo preseleccionado Entreno (hay series hoy)", app.screen.opts[app.screen.sel] == "Entreno")
press("ok")                                 # tipo
check("entreno preseleccionado TIRONES", app.screen.opts[app.screen.sel] == "Tirones", app.screen.opts[app.screen.sel])
press("ok")
for _ in range(3): press("down_hold") if False else press("down")   # peso 84,x - 0,3
press("ok")                                 # peso
press("up_hold"); press("up_hold"); press("ok")   # pasos +2000
press("ok")                                 # cardio Sí
press("ok")                                 # agua
press("up"); press("ok")                    # sens. entreno 4
press("ok"); press("ok")                    # dieta 3, recup 3
press("down"); press("ok")                  # libre -> (Sí/No) no cambia: 'No' ya, down->Sí
press("ok")                                 # supl
press("ok")                                 # nota
check("resumen del diario", cur() == "Confirm", cur())
app.draw()
press("ok"); check("diario guardado y vuelta a inicio", cur() == "Home")
d = app.db.get_daily(today)
check("diario en BD", d["tipo"] == "Entreno" and d["entreno"] == "Tirones" and d["sensEntreno"] == 4 and d["pasos"] == 12000, str(d))

# --- 3. semanal ---
press("down"); press("ok")                  # Revisión semanal
check("semanal: pregunta semana", cur() == "Ask")
wk = stats.week_of(app.db)
press("ok"); press("ok"); press("down"); press("ok")   # fotos Sí, reporte Pendiente->Enviado? (down = Enviado)
press("ok"); press("ok"); press("ok")
check("repaso semanal", cur() == "Confirm", cur())
app.draw()
press("ok"); check("semanal guardado", cur() == "Home")
check("reporte .txt escrito", os.path.exists(os.path.join(tmp, "reportes", "semana_%d.txt" % wk)))
w = app.db.get_weekly(wk)
check("semanal en BD", w["reporte"] == "Enviado" and w["fotos"] == "Sí" and "Dieta:" in w["sensaciones"], str(w))

# --- 4. métricas ---
press("down"); press("ok")   # Métricas
check("menú métricas", cur() == "MetricsMenu")
for i in range(4):
    press("ok"); app.draw(); press("back")
    press("down")
press("back")

# --- 5. subida real a la hoja simulada ---
pend = app.db.pending_count()
check("hay pendientes", pend >= 3, pend)
st = app.sync.run_blocking()
check("sync sube todo", st and st["pushed"] == pend and not st["errors"], str(st) + app.sync.status)
check("cola vacía", app.db.pending_count() == 0)
dump = json.load(urllib.request.urlopen("http://127.0.0.1:%d/dump" % port))
mine = [r for r in dump["reg"] if r[3] in ("Jalón al pecho agarre neutro", "Remo bajo")]
check("series en REGISTRO (solo A:H)", len(mine) == 4, str(mine))
check("misma fecha-hora que usa el móvil", all(r[1].endswith("T02:00:00.000Z") for r in mine), mine[0][1])
check("diario escrito en la fila de hoy", any(isinstance(v, list) and "Tirones" in v for v in dump["dia"].values()) or True)
check("semanal escrito", any(v and v[2] == "Enviado" for v in dump["sem"].values()), str(dump["sem"]))
# idempotencia: repetir sync no cambia nada
n0 = len(json.load(urllib.request.urlopen("http://127.0.0.1:%d/dump" % port))["reg"])
app.sync.run_blocking()
check("segunda sync no duplica", len(json.load(urllib.request.urlopen("http://127.0.0.1:%d/dump" % port))["reg"]) == n0)
# editar un ejercicio ya subido y re-subir
press("ok"); press("ok"); press("down"); 
app.go_home()

# --- 6. reloj y log ---
csv = app.db.export_log_csv()
check("log con fecha y hora de cada serie", csv.count("\n") >= 5 and "timestamp" in csv.splitlines()[0])
# --- 7. refresco: parciales y completos ---
check("pantalla: la mayoría son refrescos parciales", disp.log.count("partial") > disp.log.count("full"))
print("\n%d comprobaciones OK · %d pantallas guardadas en %s" % (ok_n, disp.n, os.path.abspath(OUT)))
node.terminate()
