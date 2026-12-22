"""USB: aparato (UsbService) <-> pc_sync.py real por un par de pseudo-terminales, contra Code.gs simulado."""
import json, os, pty, subprocess, sys, tempfile, threading, time, tty
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "device"))
import db as dbm, sync, usblink, stats

node = subprocess.Popen(["node", os.path.join(HERE, "gas_server.js")], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
port = int(node.stdout.readline().split()[1]); URL = "http://127.0.0.1:%d/exec" % port
try:
    tmp = tempfile.mkdtemp()
    d = dbm.DB(os.path.join(tmp, "x.db"))
    d.save_exercise("2026-12-06", "TIRONES", "Remo bajo", [{"serie": 1, "kg": 40.0, "reps": 9, "rir": 0}])
    d.save_daily("2026-12-06", {"tipo": "Entreno", "entreno": "Tirones", "peso": 73.9})
    master, slave = pty.openpty(); tty.setraw(master); tty.setraw(slave)
    clock = []
    cfg = {"sync": {"url": "", "token": "secreto"}, "usb": {}}
    mgr = sync.SyncManager(d, cfg)
    svc = usblink.UsbService(d, cfg, mgr, os.path.join(tmp, "rep"), set_time=clock.append, io=usblink.LineIO(master))
    t = threading.Thread(target=svc.run, daemon=True); t.start()
    cfgf = os.path.join(tmp, "pc.json"); json.dump({"url": URL}, open(cfgf, "w"))
    pc = [sys.executable, os.path.join(HERE, "..", "pc", "pc_sync.py"), "--port", os.ttyname(slave), "--config", cfgf]
    r = subprocess.run(pc, capture_output=True, text=True, timeout=60)
    print(r.stdout.strip(), r.stderr.strip())
    assert r.returncode == 0, "pc_sync falló"
    assert d.pending_count() == 0, "quedan pendientes"
    assert clock and abs(clock[0] - time.time()) < 10, "no puso la hora"
    assert d.last_time("Remo bajo") is not None and d.meta("inicio") == "2026-09-21"
    print("ok  - sync por USB: sube, baja, pone la hora")
    r = subprocess.run(pc + ["--reporte", "11"], capture_output=True, text=True, timeout=30)
    assert "reporte de la semana 11" in r.stdout, r.stdout
    print("ok  - reporte para tu entrenador por USB")
    r = subprocess.run(pc + ["--export", os.path.join(tmp, "log.csv")], capture_output=True, text=True, timeout=30)
    assert "Remo bajo" in open(os.path.join(tmp, "log.csv"), encoding="utf-8").read()
    print("ok  - export CSV con fecha y hora")
    dump = json.load(__import__("urllib.request").request.urlopen("http://127.0.0.1:%d/dump" % port))
    assert any(row[3] == "Remo bajo" for row in dump["reg"]); print("ok  - llegó a la hoja simulada")
    # sin respuesta del PC: la sync falla limpia y no pierde nada
    d.save_daily("2026-12-05", {"tipo": "Descanso", "peso": 84.0})
    class Dead:
        def call(self, *a, **k): raise sync.SyncError("sin conexión")
    assert mgr.run_blocking(Dead()) is None and d.pending_count() == 1; print("ok  - sin conexión no pierde datos")
    # modo --watch: el aparato pide la sync desde su botón
    d.save_daily("2026-12-05", {"tipo": "Descanso", "peso": 74.2})
    w = subprocess.Popen([pc[0], "-u"] + pc[1:] + ["--watch"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    t0 = time.time()
    while d.pending_count() and time.time() - t0 < 30: time.sleep(0.3)
    if d.pending_count():
        w.terminate(); print("SALIDA PC:", w.stdout.read()); print("hilo vivo:", t.is_alive(), "pendientes", d.pending_count())
    assert d.pending_count() == 0, "watch no hizo la sync inicial"
    assert svc.connected, "el aparato no ve al PC"
    d.save_daily("2026-12-06", {"tipo": "Descanso", "peso": 84.3})
    svc.request_sync(); t0 = time.time()
    while d.pending_count() and time.time() - t0 < 30: time.sleep(0.3)
    if d.pending_count():
        w.terminate(); print("SALIDA PC:", w.stdout.read()); print("want:", svc.want, "connected", svc.connected, "hilo", t.is_alive(), [threading.active_count()])
    assert d.pending_count() == 0, "la sync pedida desde el aparato no llegó"
    w.terminate()
    print("ok  - --watch: sincroniza al conectar y cuando el aparato lo pide")
finally:
    node.terminate()
