#!/usr/bin/env python3
"""Pantalla de inicio: se dibuja en cuanto arranca el sistema, antes de que cargue el programa principal,
para saber que la Raspberry está encendida y arrancando (tarda ~1 minuto).

Diseño: libreta con una pesa a la izquierda, "APUNTADOR" y "ENTRENOS" a la derecha, y abajo la barra de estado.
Si pones un archivo  splash.png  junto a este script (tu logo, cualquier tamaño, mejor en blanco y negro),
se usa en lugar del dibujo por defecto.   Probar sin pantalla:  python3 splash.py --sim"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def cfg_pantalla():
    d = {"model": "epd2in13_V4", "rotate": 0}
    try:
        d.update(json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8")).get("display", {}))
    except Exception:
        pass
    return d


def libreta(d, x, y, w=76, h=84):
    """Libreta con espiral, una pesa en la portada y unas líneas de apuntes."""
    d.rectangle([x, y, x + w, y + h], fill=0)                        # tapa
    d.rectangle([x + 10, y + 6, x + w - 5, y + h - 6], fill=255)      # hoja
    for i in range(7):                                                # anillas de la espiral
        yy = y + 8 + i * 11
        d.rectangle([x - 4, yy, x + 14, yy + 4], fill=0)
        d.rectangle([x + 2, yy + 1, x + 8, yy + 3], fill=255)
    px = x + 19                                                       # pesa dibujada en la hoja
    cy = y + 22
    d.line([px + 8, cy, px + 36, cy], fill=0, width=3)
    for xa, hh in ((px, 18), (px + 5, 12), (px + 34, 12), (px + 40, 18)):
        d.rectangle([xa, cy - hh // 2, xa + 3, cy + hh // 2], fill=0)
    for i in range(3):                                                # líneas de apuntes
        yy = y + 44 + i * 10
        d.line([px - 2, yy, x + w - 11 - (i == 2) * 18, yy], fill=0, width=2)


def imagen(W=250, H=122):
    from PIL import Image, ImageDraw
    import ui
    im = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    f = lambda s, b=True: ui.font(s, b)
    logo = os.path.join(HERE, "splash.png")
    ybar = H - 24                                   # banda negra inferior
    if os.path.exists(logo):
        lg = Image.open(logo).convert("RGBA")
        fondo = Image.new("RGBA", lg.size, (255, 255, 255, 255))
        lg = Image.alpha_composite(fondo, lg).convert("L")
        lg.thumbnail((W - 8, ybar - 6))
        im.paste(lg, ((W - lg.width) // 2, (ybar - lg.height) // 2))
    else:
        d.rectangle([2, 2, W - 3, ybar - 5], outline=0, width=2)           # marco
        libreta(d, 16, (ybar - 84) // 2 - 1)
        cx = 160
        d.text((cx, 34), "APUNTADOR", font=f(19), fill=0, anchor="mm")
        d.line([108, 50, 212, 50], fill=0, width=2)
        d.rectangle([104, 58, 216, 82], fill=0)                             # ENTRENOS en negativo
        d.text((cx, 70), "ENTRENOS", font=f(15), fill=255, anchor="mm")
    d.rectangle([0, ybar, W, H], fill=0)
    d.text((W // 2, ybar + 12), "Iniciando…  espera ~1 min", font=f(14), fill=255, anchor="mm")
    return im.point(lambda p: 255 if p > 140 else 0, mode="1")


def main():
    sim = "--sim" in sys.argv
    try:
        from display import SimDisplay, WaveshareDisplay
        if sim:
            disp = SimDisplay(250, 122, os.path.join(HERE, "sim_out"))
        else:
            for _ in range(60):                       # el SPI tarda unos segundos en aparecer al arrancar
                if os.path.exists("/dev/spidev0.0"):
                    break
                time.sleep(0.5)
            c = cfg_pantalla()
            disp = WaveshareDisplay(c.get("model", "epd2in13_V4"), c.get("rotate", 0), 10, c.get("lib_path"))
        disp.show(imagen(disp.W, disp.H), full=True, name="inicio")
        disp.sleep()
    except Exception as e:                            # nunca debe impedir el arranque
        print("splash: no se pudo dibujar:", e, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
