"""Pantalla: adaptador para las e-ink de Waveshare (cualquier modelo de la librería) y simulador en PNG."""
import importlib
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


class SimDisplay:
    """Sin hardware: guarda cada refresco como PNG (para probar y para ver las pantallas)."""
    def __init__(self, W=250, H=122, outdir=None):
        self.W, self.H = W, H
        self.outdir = outdir
        self.n = 0
        self.last = None
        self.log = []          # ('full'|'partial', n)
        if outdir:
            os.makedirs(outdir, exist_ok=True)

    def show(self, img, full=False, name=None):
        self.n += 1
        self.last = img
        self.log.append("full" if full else "partial")
        if self.outdir:
            img.convert("L").resize((self.W * 3, self.H * 3), 0).save(os.path.join(self.outdir, "%03d_%s.png" % (self.n, name or "pantalla")))

    def sleep(self):
        self.log.append("sleep")


class WaveshareDisplay:
    def __init__(self, model="epd2in13_V4", rotate=0, full_every=10, lib_path=None):
        for p in [lib_path, os.path.join(HERE, "vendor")]:
            if p and p not in sys.path:
                sys.path.insert(0, p)
        mod = importlib.import_module("waveshare_epd." + model)
        self.epd = mod.EPD()
        a, b = self.epd.width, self.epd.height
        self.W, self.H = max(a, b), min(a, b)          # siempre en horizontal
        self.rotate = rotate
        self.full_every = full_every
        self.has_partial = hasattr(self.epd, "displayPartial")
        self.has_base = hasattr(self.epd, "displayPartBaseImage")
        import inspect
        # el 2,13" V2 pide init(FULL_UPDATE) / init(PART_UPDATE); el resto init() a secas
        self.init_arg = "update" in inspect.signature(self.epd.init).parameters
        self.awake = False
        self.base_set = False
        self.partials = 0
        self.last = None

    def _init(self, part=False):
        if self.init_arg:
            self.epd.init(self.epd.PART_UPDATE if part else self.epd.FULL_UPDATE)
        else:
            self.epd.init()

    def _wake(self):
        self._init()
        self.awake = True
        self.base_set = False

    def _buf(self, img):
        im = img.rotate(self.rotate) if self.rotate else img
        if self.epd.width > self.epd.height:            # panel nativo horizontal (p. ej. 4.2")
            return self.epd.getbuffer(im)
        return self.epd.getbuffer(im)                    # panel vertical: la librería gira la imagen horizontal

    def show(self, img, full=False, name=None):
        if not self.awake:
            self._wake()
            full = True
        buf = self._buf(img)
        use_partial = (not full and self.has_partial and self.base_set and self.partials < self.full_every)
        if use_partial:
            self.epd.displayPartial(buf)
            self.partials += 1
        else:
            if self.has_base:
                if self.init_arg and self.awake and self.partials:
                    self._init()                         # volver al modo de refresco completo
                self.epd.displayPartBaseImage(buf)      # refresco completo + fija la base para los parciales
                if self.init_arg:
                    self._init(part=True)
                self.base_set = True
            else:
                self.epd.display(buf)
            self.partials = 0
        self.last = img

    def sleep(self):
        if self.awake:
            try:
                self.epd.sleep()
            finally:
                self.awake = False


def make_display(cfg):
    d = cfg["display"]
    if d.get("sim"):
        return SimDisplay(d.get("w", 250), d.get("h", 122), d.get("sim_out"))
    return WaveshareDisplay(d.get("model", "epd2in13_V4"), d.get("rotate", 0), d.get("full_every", 10), d.get("lib_path"))
