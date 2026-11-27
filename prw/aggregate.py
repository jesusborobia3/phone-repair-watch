"""Agregado por marca y tipo de aparato a partir de data/snapshot.json.

Métricas por marca (solo lo declarado en EPREL):
- models: número de modelos (última versión de cada uno);
- avg_index: índice de reparabilidad medio (escala del reglamento, 1-5 aprox.);
- link_url_pct[campo]: % de modelos con una URL (incluye marketplace) en ese campo;
- all_three_pct: % de modelos con URL en los tres campos;
- none_pct: % de modelos sin URL en ninguno de los tres;
- battery_user_pct: % con batería sustituible por el usuario.

Si se pasa checks (data/linkcheck.json → "checked"), además:
- all_three_ok_pct: % de modelos cuyas tres URL respondieron 2xx;
- broken_pct: % de modelos con al menos una URL que da 404/410, otro error HTTP
  o no responde en dos comprobaciones seguidas (los 401/403/429 cuentan como
  «no verificable» y un primer fallo como «unconfirmed»; ninguno de los dos es roto).

El orden del ranking: all_three_pct (desc), avg_index (desc), models (desc).
"""
from collections import Counter, defaultdict

LINK_KEYS = ("prices", "repair", "parts")
URLISH = ("url", "marketplace")
MIN_MODELS_RANKED = 3  # las marcas con menos modelos salen aparte


def has_url(rec, key):
    return rec["links"][key]["kind"] in URLISH


BROKEN = ("not_found", "http_error", "unreachable")
CONFIRM_STREAK = 2  # igual que checklinks.CONFIRM_STREAK


def link_state(rec, key, checks):
    """Estado de la URL de un campo: None si no hay URL; «unchecked» si no está en caché."""
    url = rec["links"][key].get("url")
    if not url or rec["links"][key]["kind"] not in URLISH:
        return None
    if not checks or url not in checks:
        return "unchecked"
    c = checks[url]
    if c["state"] in BROKEN and c.get("fail_streak", 1) < CONFIRM_STREAK:
        return "unconfirmed"
    return c["state"]


def _pct(n, total):
    return round(100.0 * n / total, 1) if total else 0.0


def _display_name(names):
    """El nombre de marca más repetido; si empatan, el primero en orden."""
    c = Counter(n for n in names if n)
    if not c:
        return "Unknown"
    top = max(c.values())
    return sorted(n for n, k in c.items() if k == top)[0]


def aggregate(records, device_type=None, checks=None):
    groups = defaultdict(list)
    for r in records:
        if device_type and r.get("device_type") != device_type:
            continue
        groups[r["brand_key"]].append(r)
    brands = []
    for key, recs in groups.items():
        n = len(recs)
        idx = [r["repairability_index"] for r in recs
               if isinstance(r.get("repairability_index"), (int, float))]
        kinds = {k: Counter(r["links"][k]["kind"] for r in recs) for k in LINK_KEYS}
        brands.append({
            "brand_key": key,
            "brand": _display_name(r["brand"] for r in recs),
            "models": n,
            "avg_index": round(sum(idx) / len(idx), 2) if idx else None,
            "link_url_pct": {k: _pct(sum(has_url(r, k) for r in recs), n) for k in LINK_KEYS},
            "link_kinds": {k: dict(v) for k, v in kinds.items()},
            "all_three_pct": _pct(sum(all(has_url(r, k) for k in LINK_KEYS) for r in recs), n),
            "none_pct": _pct(sum(not any(has_url(r, k) for k in LINK_KEYS) for r in recs), n),
            "battery_user_pct": _pct(sum(bool(r.get("battery_user_replaceable")) for r in recs), n),
            "ranked": n >= MIN_MODELS_RANKED,
        })
        if checks:
            st = [[link_state(r, k, checks) for k in LINK_KEYS] for r in recs]
            brands[-1]["all_three_ok_pct"] = _pct(sum(all(x == "ok" for x in s3) for s3 in st), n)
            brands[-1]["broken_pct"] = _pct(sum(any(x in BROKEN for x in s3) for s3 in st), n)
    brands.sort(key=lambda b: (-b["all_three_pct"], -(b["avg_index"] or 0), -b["models"], b["brand_key"]))
    return brands


def totals(records, device_type=None, checks=None):
    recs = [r for r in records if not device_type or r.get("device_type") == device_type]
    n = len(recs)
    out = {
        "models": n,
        "brands": len({r["brand_key"] for r in recs}),
        "all_three_pct": _pct(sum(all(has_url(r, k) for k in LINK_KEYS) for r in recs), n),
        "none_pct": _pct(sum(not any(has_url(r, k) for k in LINK_KEYS) for r in recs), n),
        "link_kinds": {k: dict(Counter(r["links"][k]["kind"] for r in recs)) for k in LINK_KEYS},
    }
    if checks:
        st = [[link_state(r, k, checks) for k in LINK_KEYS] for r in recs]
        out["all_three_ok_pct"] = _pct(sum(all(x == "ok" for x in s3) for s3 in st), n)
        out["broken_pct"] = _pct(sum(any(x in BROKEN for x in s3) for s3 in st), n)
        out["url_states"] = dict(Counter(x for s3 in st for x in s3 if x))
    return out
