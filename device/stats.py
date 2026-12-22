"""Métricas y reporte semanal calculados en local con lo que hay en la SD (funcionan sin WiFi)."""
from datetime import date, datetime, timedelta


def tonum(v):
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace(".", "").replace(",", ".")) if ("," in str(v) and "." in str(v)) else float(str(v).replace(",", "."))
    except ValueError:
        return None


def es(n, dec=1, miles=False):
    """Número a la española: 84,2 · 13.935"""
    if n is None:
        return "-"
    s = ("{:,.%df}" % dec).format(n)
    if miles:
        s = s.replace(",", "X").replace(".", ",").replace("X", ".")
    else:
        s = s.replace(",", "").replace(".", ",") if dec else s.replace(",", "")
    return s


def avg(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def d2s(d):
    return d.strftime("%Y-%m-%d")


def s2d(s):
    return datetime.strptime(s, "%Y-%m-%d").date()


def e1rm(kg, reps):
    """Misma fórmula que la hoja: kg*(1+reps/30)."""
    if kg is None or reps is None:
        return None
    return round(kg * (1 + reps / 30.0), 1)


# ------------- semanas -------------
def inicio(db):
    v = db.meta("inicio")
    if v:
        return s2d(v)
    ds = sorted(db.all_daily())
    return s2d(ds[0]) if ds else date.today()


def week_of(db, d=None):
    d = d or date.today()
    return max(1, (d - inicio(db)).days // 7 + 1)


def week_range(db, n):
    a = inicio(db) + timedelta(days=7 * (n - 1))
    return a, a + timedelta(days=6)


def week_summary(db, n):
    a, b = week_range(db, n)
    daily = db.all_daily()
    rows = [daily.get(d2s(a + timedelta(days=i)), {}) for i in range(7)]
    pesos = [tonum(r.get("peso")) for r in rows]
    pesos = [p for p in pesos if p]
    pasos = [tonum(r.get("pasos")) for r in rows]
    pasos = [p for p in pasos if p is not None]
    s = {
        "semana": n, "del": d2s(a), "al": d2s(b),
        "pesoMedio": avg(pesos), "pesoMin": min(pesos) if pesos else None, "pesoMax": max(pesos) if pesos else None,
        "pesajes": len(pesos),
        "pasosMedios": avg(pasos), "dias12k": sum(1 for p in pasos if p >= 12000),
        "diasEntreno": sum(1 for r in rows if r.get("tipo") == "Entreno"),
        "cardio": sum(1 for r in rows if r.get("cardio") == "Sí"),
        "agua": avg([tonum(r.get("agua")) for r in rows]),
        "sensEntreno": avg([tonum(r.get("sensEntreno")) for r in rows]),
        "sensDieta": avg([tonum(r.get("sensDieta")) for r in rows]),
        "recup": avg([tonum(r.get("recup")) for r in rows]),
        "libres": sum(1 for r in rows if r.get("libre") == "Sí"),
    }
    if n > 1:
        prev = week_summary_light(db, n - 1)
        s["delta"] = (s["pesoMedio"] - prev) if (s["pesoMedio"] and prev) else None
    else:
        s["delta"] = None
    vol = volume_between(db, d2s(a), d2s(b))
    s.update(vol)
    return s


def week_summary_light(db, n):
    a, _ = week_range(db, n)
    daily = db.all_daily()
    pesos = [tonum(daily.get(d2s(a + timedelta(days=i)), {}).get("peso")) for i in range(7)]
    return avg([p for p in pesos if p])


def volume_between(db, d1, d2):
    with db.lock:
        rows = db.c.execute("SELECT date, ses, kg, reps FROM sets WHERE date BETWEEN ? AND ?", (d1, d2)).fetchall()
    vol = sum((r["kg"] or 0) * (r["reps"] or 0) for r in rows)
    ses = {(r["date"], r["ses"]) for r in rows}
    return {"volumen": vol, "series": len(rows), "sesiones": len(ses)}


# ------------- ejercicios -------------
def exercise_history(db, ej, limit=12):
    with db.lock:
        rows = db.c.execute("SELECT date, serie, kg, reps FROM sets WHERE ej=? ORDER BY date, serie", (ej,)).fetchall()
    by = {}
    for r in rows:
        by.setdefault(r["date"], []).append(r)
    out = []
    for d in sorted(by):
        sets = by[d]
        top = max(sets, key=lambda r: (r["kg"] or 0))
        out.append({"date": d, "top_kg": top["kg"], "top_reps": top["reps"],
                    "e1rm": max((e1rm(r["kg"], r["reps"]) or 0) for r in sets),
                    "vol": sum((r["kg"] or 0) * (r["reps"] or 0) for r in sets), "n": len(sets)})
    return out[-limit:] if limit else out


def exercise_summary(db, ej):
    h = exercise_history(db, ej, 0)
    if not h:
        return None
    last = h[-1]
    best = max(h, key=lambda x: x["e1rm"])
    prev = h[-2] if len(h) > 1 else None
    return {"last": last, "best": best, "prev": prev, "veces": len(h),
            "prog": (last["top_kg"] - prev["top_kg"]) if prev else None}


def is_pr(db, ej, date_, kg, reps):
    """¿Esta serie mejora el mejor 1RM estimado de antes de hoy?"""
    h = [x for x in exercise_history(db, ej, 0) if x["date"] < date_]
    return bool(h) and (e1rm(kg, reps) or 0) > max(x["e1rm"] for x in h)


def weight_series(db, days=28):
    daily = db.all_daily()
    out = []
    for i in range(days - 1, -1, -1):
        d = d2s(date.today() - timedelta(days=i))
        p = tonum(daily.get(d, {}).get("peso"))
        out.append((d, p))
    return out


def streak_info(db):
    """Sesiones esta semana natural (lunes) y días desde el último entreno."""
    with db.lock:
        r = db.c.execute("SELECT MAX(date) d FROM sets").fetchone()
    last = r["d"] if r else None
    return {"ultimo": last, "hace": (date.today() - s2d(last)).days if last else None}


# ------------- reporte para tu entrenador -------------
def report_text(db, n, w=None):
    s = week_summary(db, n)
    w = w if w is not None else db.get_weekly(n)
    L = ["Buenas, reporte de la semana %d." % n, ""]
    if s["pesoMedio"]:
        d = ""
        if s["delta"] is not None:
            d = " (%s%s vs semana anterior)" % ("+" if s["delta"] >= 0 else "", es(s["delta"]))
        L.append("Peso medio: %s kg%s." % (es(s["pesoMedio"]), d))
    L.append("Pasos de media: %s. Días de 12k o más: %d." % (es(s["pasosMedios"], 0, True), s["dias12k"]))
    L.append("Entrenos: %d. Cardio: %d días." % (s["diasEntreno"], s["cardio"]))
    if s["agua"]:
        L.append("Agua media: %s L." % es(s["agua"]))
    L.append("Del 1 al 5: entreno %s, dieta %s, recuperación %s." % (es(s["sensEntreno"]), es(s["sensDieta"]), es(s["recup"])))
    L.append("Comidas libres: %d." % s["libres"])
    if w.get("fotos"):
        L.append("Fotos: %s." % ("hechas" if w["fotos"] == "Sí" else "pendientes"))
    sens = w.get("sensaciones")
    if sens:
        L.append("")
        L.extend(sens.split("\n"))
    if w.get("ajustes"):
        L.append("")
        L.append(w["ajustes"])
    return "\n".join(L)
