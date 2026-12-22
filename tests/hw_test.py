"""Hardware simulado: librería oficial de Waveshare (la incluida) + gpiozero con pines falsos; botones con pulsación corta/larga."""
import os, sys, time, types
os.environ["GPIOZERO_PIN_FACTORY"] = "mock"
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "device"))
sent = {"n": 0}
class SpiDev:
    max_speed_hz = 0; mode = 0
    def open(self, *a): pass
    def close(self): pass
    def writebytes(self, d): sent["n"] += len(d)
    def writebytes2(self, d): sent["n"] += len(d)
sys.modules["spidev"] = types.SimpleNamespace(SpiDev=SpiDev)
import subprocess
_real = subprocess.Popen
class _Fake:
    def __init__(self, *a, **k): pass
    def communicate(self): return ("Model : Raspberry Pi Zero W Rev 1.1\n", None)
def _popen(cmd, *a, **k): return _Fake() if "cpuinfo" in str(cmd) else _real(cmd, *a, **k)
subprocess.Popen = _popen          # solo para que la librería crea que está en una Raspberry
from PIL import Image
import display, buttons
from gpiozero import Device
from gpiozero.pins.mock import MockFactory
img = Image.new("L", (250, 122), 255).point(lambda p: 0, mode="1")
for model in ["epd2in13_V4", "epd2in13_V3", "epd2in13_V2", "epd2in9_V2"]:
    Device.pin_factory = MockFactory()
    try:
        d = display.WaveshareDisplay(model, full_every=3)
    except Exception as e:
        print("FALLO", model, e); raise
    im = Image.new("1", (d.W, d.H), 1)
    for i in range(6): d.show(im, full=False)
    d.sleep()
    d.show(im)  # despierta de nuevo
    print("ok  -", model, "%dx%d" % (d.W, d.H), "parcial" if d.has_partial else "solo completo", "· bytes SPI:", sent["n"])
# botones con pines simulados (arriba/abajo = GPIO27/GPIO22, los pines físicos 13 y 15)
UP, DOWN = 27, 22
Device.pin_factory = MockFactory()
b = buttons.Buttons({"up": UP, "down": DOWN, "ok": 13, "back": 19}, hold=0.5)
pf = Device.pin_factory
def push(pin, secs):
    p = pf.pin(pin); p.drive_low(); time.sleep(secs); p.drive_high(); time.sleep(0.15)
push(13, 0.12); push(19, 0.12); push(13, 0.8); push(19, 0.8); push(UP, 1.0); push(DOWN, 0.12)
evs = b.drain()
print(evs)
assert evs[:4] == ["ok", "back", "ok_long", "back_long"], evs
assert evs.count("up_hold") >= 2 and "up" not in evs and evs[-1] == "down", evs
print("ok  - botones: corta / larga / mantener repite")
