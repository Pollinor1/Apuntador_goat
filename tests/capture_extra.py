"""Capturas extra: fuerza por ejercicio, sincronización, texto del reporte."""
import os, subprocess, sys, tempfile, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "device"))
import app as A, buttons as B
OUT = os.path.join(HERE, "..", "docs", "capturas_extra"); shutil.rmtree(OUT, ignore_errors=True)
node = subprocess.Popen(["node", os.path.join(HERE, "gas_server.js")], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
port = int(node.stdout.readline().split()[1])
try:
    cfg = A.load_cfg(None); cfg.update(data_dir=tempfile.mkdtemp(), assume_time_ok=True)
    cfg["display"].update(sim=True, sim_out=OUT); cfg["usb"]["enabled"] = False
    cfg["sync"].update(url="http://127.0.0.1:%d/exec" % port, token="secreto", auto=False)
    b = B.FakeButtons(); a = A.App(cfg, b)
    a.sync.run_blocking()
    def p(*e): b.press(*e); a.step(0.01)
    p("down","down","down","down"); p("ok")           # Sincronizar
    p("ok"); a.step(0.01); import time; time.sleep(1.2); a.step(1.2)
    p("back")
    p("up"); p("ok")                                 # Métricas (sube desde Sincronizar)
    p("down","down","down"); p("ok"); p("ok")        # Fuerza → primer ejercicio
    print(sorted(os.listdir(OUT))[-3:])
finally:
    node.terminate()
