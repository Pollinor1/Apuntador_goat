"""Reparto de carga en la máquina Prime. Port exacto de la lógica de tu app ENTRENA del móvil.

Pin 1 (centro) y pin 3 (arriba). [% centro, % arriba] por serie: S1 75/25, S2 50/50, S3 25/75.
La carga sube de 2,5 en 2,5 con discos de 20, 10, 5 y 2,5 kg. 'Remo bajo' tiene su reparto propio."""
import math

PRIME = [[75, 25], [50, 50], [25, 75]]
SPLITS = {"remo bajo": [[10, 90], [0, 100], [0, 100]]}
UNIT = 2.5
DISCOS = [20, 10, 5, 2.5]


def fmt(n):
    """Como fmt() del móvil: número con coma decimal, sin ceros sobrantes."""
    if n is None or n == "":
        return ""
    if isinstance(n, float) and n == int(n):
        n = int(n)
    return str(n).replace(".", ",")


def split_for(ej, i):
    s = SPLITS.get(str(ej or "").strip().lower())
    return (s or PRIME)[min(i, 3) - 1]


def discos(kg):
    r, out = kg, []
    for d in DISCOS:
        n = math.floor(r / d + 1e-9)
        out += [d] * n
        r -= n * d
    return " + ".join(fmt(d) for d in out)


def _js_round(x):
    return math.floor(x + 0.5)


def prime_split(i, kg, ej):
    """Devuelve None (sin peso), {'err':..} o dict(mid, top, tot, w, p)."""
    try:
        T = float(str(kg).replace(",", "."))
    except ValueError:
        return None
    if not T > 0:
        return None
    p = split_for(ej, i)
    U = _js_round(T / UNIT)
    w = []
    if U < 1:
        return {"err": "El mínimo es 2,5 kg por zona"}
    if p[0] == 0:
        mid, top = 0, U
    elif p[1] == 0:
        mid, top = U, 0
    elif U == 1:
        mid, top = 1, 0
        w.append("Con 2,5 kg solo cabe una zona: todo en el centro")
    else:
        x = U * p[0] / 100
        lo, hi = math.floor(x), math.ceil(x)
        if x - lo < hi - x:
            mid = lo
        elif x - lo > hi - x:
            mid = hi
        else:
            mid = hi if p[0] >= 50 else lo
        mid = min(max(mid, 1), U - 1)
        top = U - mid
    tot = (mid + top) * UNIT
    if abs(tot - T) > 0.01:
        w.append("Ajustado a " + fmt(tot) + " kg (la carga sube de 2,5 en 2,5)")
    return {"mid": mid * UNIT, "top": top * UNIT, "bot": 0, "tot": tot, "w": w, "p": p}
