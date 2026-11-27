"""Histórico semanal: un resumen pequeño por semana ISO en data/history/.

    python3 -m prw.history [snapshot] [linkcheck] [carpeta]

Cada archivo se llama AAAA-Www.json (semana ISO de la fecha de la instantánea)
y guarda, por tipo de aparato, los totales y unas pocas cifras por marca.
Si se vuelve a ejecutar en la misma semana, se sobrescribe ese archivo: vale
la última instantánea de la semana. Así el histórico crece unos 50 kB por semana (unos 2,5 MB al año).
"""
import json
import os
import re
import sys
from datetime import datetime

from .aggregate import aggregate, totals
from .normalize import refresh

DEVICE_TYPES = ("SMARTPHONE", "TABLET")
BRAND_FIELDS = ("models", "avg_index", "all_three_pct", "none_pct", "all_three_ok_pct", "broken_pct")
TOTAL_FIELDS = ("models", "brands", "all_three_pct", "none_pct", "all_three_ok_pct", "broken_pct")
WEEK_RE = re.compile(r"^(\d{4})-W(\d{2})\.json$")


def iso_week(ts):
    """'2026-11-27T…' → '2026-W48'."""
    d = datetime.fromisoformat(ts.replace("Z", "+00:00")[:25]).date()
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def summarize(records, fetched_at, checks=None):
    out = {"week": iso_week(fetched_at), "fetched_at": fetched_at,
           "links_checked": bool(checks), "device_types": {}}
    for dt in DEVICE_TYPES:
        t = totals(records, dt, checks)
        if not t["models"]:
            continue  # sin modelos no hay porcentaje: mejor «sin dato» que un 0 %
        brands = {b["brand_key"]: {k: b[k] for k in BRAND_FIELDS if k in b}
                  for b in aggregate(records, dt, checks)}
        out["device_types"][dt] = {"totals": {k: t[k] for k in TOTAL_FIELDS if k in t},
                                   "brands": brands}
    return out


def record(snapshot_path, history_dir, checks_path=None):
    with open(snapshot_path, encoding="utf-8") as f:
        snap = json.load(f)
    checks = None
    if checks_path and os.path.exists(checks_path):
        from .checklinks import load_cache
        checks = load_cache(checks_path).get("checked") or None
    s = summarize(refresh(snap["records"]), snap["fetched_at"], checks)
    os.makedirs(history_dir, exist_ok=True)
    path = os.path.join(history_dir, s["week"] + ".json")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    os.replace(tmp, path)
    return path


def load_history(history_dir):
    """Lista de resúmenes ordenada por semana; ignora archivos con otro nombre."""
    if not history_dir or not os.path.isdir(history_dir):
        return []
    weeks = sorted(n for n in os.listdir(history_dir) if WEEK_RE.match(n))
    out = []
    for n in weeks:
        with open(os.path.join(history_dir, n), encoding="utf-8") as f:
            out.append(json.load(f))
    return out


def series(history, device_type, field, brand_key=None):
    """[(semana, valor)] de un total o de una marca; las semanas sin dato se saltan."""
    pts = []
    for h in history:
        d = h.get("device_types", {}).get(device_type)
        if not d:
            continue
        src = d["totals"] if brand_key is None else d["brands"].get(brand_key)
        if src and src.get(field) is not None:
            pts.append((h["week"], src[field]))
    return pts


def delta(history, device_type, field, brand_key=None):
    """Cambio entre las dos últimas semanas con dato, o None."""
    pts = series(history, device_type, field, brand_key)
    if len(pts) < 2:
        return None
    return round(pts[-1][1] - pts[-2][1], 1)


if __name__ == "__main__":
    snap = sys.argv[1] if len(sys.argv) > 1 else "data/snapshot.json"
    chk = sys.argv[2] if len(sys.argv) > 2 else "data/linkcheck.json"
    out = sys.argv[3] if len(sys.argv) > 3 else "data/history"
    print("history:", record(snap, out, chk))
