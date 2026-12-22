"""Dibujo sobre una imagen PIL en blanco y negro. Todo se calcula con el tamaño real de la pantalla."""
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
# Liberation Sans: muy bien "hinteada" (ajustada a la rejilla de píxeles), se lee mucho mejor en pantallas pequeñas.
# Si faltara, se usa DejaVu Condensed.
_FD = os.path.join(HERE, "fonts")
FONT_R = os.path.join(_FD, "LiberationSans-Regular.ttf")
FONT_B = os.path.join(_FD, "LiberationSans-Bold.ttf")
if not os.path.exists(FONT_R):
    FONT_R = os.path.join(_FD, "DejaVuSansCondensed.ttf")
    FONT_B = os.path.join(_FD, "DejaVuSansCondensed-Bold.ttf")
_cache = {}


def font(size, bold=False):
    k = (size, bold)
    if k not in _cache:
        _cache[k] = ImageFont.truetype(FONT_B if bold else FONT_R, size, layout_engine=ImageFont.Layout.BASIC)
    return _cache[k]


class Canvas:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.img = Image.new("L", (W, H), 255)
        self.d = ImageDraw.Draw(self.img)
        self.d.fontmode = "1"                  # letras sin suavizado: bordes limpios en blanco y negro
        self.HDR = 16
        self.FTR = 12 if H >= 110 else 10
        self.top = self.HDR + 1
        self.bottom = H - self.FTR - 1          # límite inferior del cuerpo

    # --- texto ---
    def tw(self, s, size=11, bold=False):
        return self.d.textlength(s, font=font(size, bold))

    def fit(self, s, width, size=11, bold=False):
        s = str(s)
        if self.tw(s, size, bold) <= width:
            return s
        while s and self.tw(s + "…", size, bold) > width:
            s = s[:-1]
        return s + "…"

    def text(self, x, y, s, size=11, bold=False, fill=0, anchor="la", width=None):
        if width is not None:
            s = self.fit(s, width, size, bold)
        self.d.text((x, y), str(s), font=font(size, bold), fill=fill, anchor=anchor)

    def wrap(self, s, width, size=11, bold=False):
        lines = []
        for para in str(s).split("\n"):
            cur = ""
            for w in para.split(" "):
                t = (cur + " " + w).strip()
                if self.tw(t, size, bold) <= width or not cur:
                    cur = t
                else:
                    lines.append(cur)
                    cur = w
            lines.append(cur)
        return lines

    # --- bloques ---
    def header(self, left, right="", flash=False):
        self.d.rectangle([0, 0, self.W, self.HDR - 1], fill=0)
        rw = 0
        if right:
            # hora y batería en un recuadro BLANCO con letra negra en negrita: el texto blanco fino sobre negro no se lee en e-ink
            rw = self.tw(right, 11, True) + 8
            self.d.rectangle([self.W - rw - 1, 1, self.W - 2, self.HDR - 2], fill=255)
            self.text(self.W - 1 - rw // 2 - 1, 2, right, 11, True, 0, anchor="ma")
        self.text(3, 1, left, 12, True, 255, width=self.W - rw - 10)

    def footer(self, hints):
        """hints: 4 etiquetas, una por botón, repartidas en el ancho."""
        y = self.H - self.FTR
        self.d.line([0, y - 1, self.W, y - 1], fill=0)
        n = len(hints)
        for i, h in enumerate(hints):
            cx = int((i + 0.5) * self.W / n)
            self.text(cx, y, h, 10 if self.FTR >= 12 else 9, False, 0, anchor="ma")

    def row(self, y, h, left, right="", sel=False, size=11, bold=False):
        if sel:
            self.d.rectangle([0, y, self.W, y + h - 1], fill=0)
        col = 255 if sel else 0
        rw = self.tw(right, size - 1) + 6 if right else 0
        self.text(4, y + (h - size) // 2 - 1, left, size, bold, col, width=self.W - rw - 8)
        if right:
            self.text(self.W - 4, y + (h - size) // 2, right, size - 1, False, col, anchor="ra")

    def box(self, x, y, w, h, label, value, focus=False, vsize=26):
        if focus:
            self.d.rectangle([x, y, x + w - 1, y + h - 1], fill=0)
        else:
            self.d.rectangle([x, y, x + w - 1, y + h - 1], outline=0, width=1)
        col = 255 if focus else 0
        self.text(x + w // 2, y + 2, label, 9, False, col, anchor="ma")
        self.text(x + w // 2, y + 11, value, vsize, True, col, anchor="ma", width=w - 4)

    def line_graph(self, x, y, w, h, vals, labels=True):
        """vals: lista de floats o None. Dibuja línea + puntos; ejes mínimos."""
        pts = [(i, v) for i, v in enumerate(vals) if v is not None]
        self.d.rectangle([x, y, x + w, y + h], outline=0)
        if len(pts) < 1:
            self.text(x + w // 2, y + h // 2 - 5, "sin datos", 10, anchor="ma")
            return
        lo = min(v for _, v in pts)
        hi = max(v for _, v in pts)
        if hi - lo < 0.5:
            hi, lo = hi + 0.25, lo - 0.25
        pad = 4
        n = max(len(vals) - 1, 1)
        xy = [(x + pad + (w - 2 * pad) * i / n, y + h - pad - (h - 2 * pad) * (v - lo) / (hi - lo)) for i, v in pts]
        if len(xy) > 1:
            self.d.line(xy, fill=0, width=1)
        for px, py in xy:
            self.d.ellipse([px - 1.5, py - 1.5, px + 1.5, py + 1.5], fill=0)
        if labels:
            self.text(x + w - 2, y + 1, "%.1f".replace(".", ",") % hi if False else ("%.1f" % hi).replace(".", ","), 8, anchor="ra")
            self.text(x + w - 2, y + h - 10, ("%.1f" % lo).replace(".", ","), 8, anchor="ra")

    def bars(self, x, y, w, h, vals, labels=None):
        if not vals:
            return
        mx = max(vals) or 1
        n = len(vals)
        bw = (w - 2) / n
        for i, v in enumerate(vals):
            bh = int((h - 10) * v / mx)
            x0 = x + 1 + i * bw
            self.d.rectangle([x0 + 1, y + h - 10 - bh, x0 + bw - 2, y + h - 10], fill=0)
            if labels:
                self.text(x0 + bw / 2, y + h - 9, labels[i], 8, anchor="ma")

    def to_1bit(self, rotate=0):
        im = self.img if not rotate else self.img.rotate(rotate)
        return im.point(lambda p: 255 if p > 150 else 0, mode="1")
