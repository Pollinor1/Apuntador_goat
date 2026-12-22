"""Selector de inicio: APUNTAR / SINCRONIZAR / APAGAR, WiFi y Bluetooth, cabecera sin reloj."""
import os, shutil, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "device"))
import app as A, buttons as B

OUT = os.path.join(HERE, "..", "docs", "capturas_inicio")
shutil.rmtree(OUT, ignore_errors=True)
node = subprocess.Popen(["node", os.path.join(HERE, "gas_server.js")], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
port = int(node.stdout.readline().split()[1])
n_ok = 0
def check(name, cond, extra=""):
    global n_ok
    assert cond, "FALLO: %s %s" % (name, extra)
    n_ok += 1; print("ok  -", name)
try:
    cfg = A.load_cfg(None)
    cfg.update(data_dir=tempfile.mkdtemp(), assume_time_ok=True)
    cfg["display"].update(sim=True, sim_out=OUT)
    cfg["usb"]["enabled"] = False
    cfg["sync"].update(url="http://127.0.0.1:%d/exec" % port, token="secreto", auto=True)
    btn = B.FakeButtons()
    app = A.App(cfg, btn)
    cmds = []
    app.radio.real = True
    app.radio.run = lambda c, t=15: cmds.append(" ".join(c))
    app.radio.conectado = staticmethod(lambda: True)
    shut = []
    app.shutdown = lambda: shut.append(1)
    app.draw(full=True)
    def press(*ev):
        btn.press(*ev); app.step(0.01)
    def cur(): return type(app.screen).__name__

    check("arranca en el selector", cur() == "Inicio")
    check("al arrancar el WiFi sigue encendido", app.radio.wifi_on)
    check("cabecera sin reloj", ":" not in app.hdr_right(), app.hdr_right())
    check("no hay sync automática al arrancar", app.boot_sync_done)

    # --- SINCRONIZAR ---
    press("down"); press("ok")
    check("SINCRONIZAR abre el modo sync", cur() == "ModoSync")
    check("enciende el WiFi", "rfkill unblock wifi" in cmds and app.radio.wifi_on)
    for _ in range(100):
        if not app.screen.ocupado(): break
        time.sleep(0.1)
    check("sincroniza solo y termina", app.sync.status.startswith("OK"), app.sync.status)
    app.screen.tick(); app.draw()
    press("ok")
    check("OK apaga", shut == [1])
    press("back")
    check("ATRÁS vuelve al selector", cur() == "Inicio")
    check("al volver, WiFi apagado", not app.radio.wifi_on and "rfkill block wifi" in cmds)

    # --- APUNTAR ---
    press("up"); press("ok")
    check("APUNTAR abre el menú principal", cur() == "Home")
    check("WiFi y Bluetooth apagados", not app.radio.wifi_on and "rfkill block bluetooth" in cmds)
    t0 = app.sync.last_try
    app.after_save(force=True)
    check("sin WiFi no intenta sincronizar", app.sync.last_try == t0 and not app.sync.busy)
    check("el menú principal ya no tiene Sincronizar", "Sincronizar" not in [i[0] for i in app.screen.items()])
    app.draw()
    press("back")
    check("ATRÁS en el menú principal vuelve al selector", cur() == "Inicio")

    # --- APAGAR ---
    press("down"); press("down"); press("ok")
    check("APAGAR pide confirmación", cur() == "ConfirmYN")
    press("back")
    check("cancelar vuelve al selector", cur() == "Inicio")

    # --- ModoSync sin WiFi ---
    app.radio.conectado = staticmethod(lambda: False)
    app.radio.esperar = lambda timeout=45, stop=lambda: False: False
    app.screen.sel = 1; press("ok")
    for _ in range(50):
        if not app.screen.ocupado(): break
        time.sleep(0.1)
    check("sin WiFi lo dice", "Sin WiFi" in app.screen.estado(), app.screen.estado())
    app.draw()
    press("back")
    check("se puede salir", cur() == "Inicio")
    print("\n%d comprobaciones OK" % n_ok)
finally:
    node.terminate()
