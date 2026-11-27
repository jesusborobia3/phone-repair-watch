"""Agregado por marca y tipo de aparato a partir de data/snapshot.json.

Métricas por marca (solo lo declarado en EPREL):
- models: número de modelos (última versión de cada uno);
- avg_index: índice de reparabilidad medio (escala del reglamento, 1-5 aprox.);
- link_url_pct[campo]: % de modelos con una URL (incluye marketplace) en ese campo;
- all_three_pct: % de modelos con URL en los tres campos;
- none_pct: % de modelos sin URL en ninguno de los tres;
- battery_user_pct: % con batería sustituible por el usuario.

El orden del ranking: all_three_pct (desc), avg_index (desc), models (desc).
"""
from collections import Counter, defaultdict

LINK_KEYS = ("prices", "repair", "parts")
URLISH = ("url", "marketplace")
MIN_MODELS_RANKED = 3  # las marcas con menos modelos salen aparte


def has_url(rec, key):
    return rec["links"][key]["kind"] in URLISH


def _pct(n, total):
    return round(100.0 * n / total, 1) if total else 0.0


def _display_name(names):
    """El nombre de marca más repetido; si empatan, el primero en orden."""
    c = Counter(n for n in names if n)
    if not c:
        return "Unknown"
    top = max(c.values())
    return sorted(n for n, k in c.items() if k == top)[0]


def aggregate(records, device_type=None):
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
    brands.sort(key=lambda b: (-b["all_three_pct"], -(b["avg_index"] or 0), -b["models"], b["brand_key"]))
    return brands


def totals(records, device_type=None):
    recs = [r for r in records if not device_type or r.get("device_type") == device_type]
    n = len(recs)
    return {
        "models": n,
        "brands": len({r["brand_key"] for r in recs}),
        "all_three_pct": _pct(sum(all(has_url(r, k) for k in LINK_KEYS) for r in recs), n),
        "none_pct": _pct(sum(not any(has_url(r, k) for k in LINK_KEYS) for r in recs), n),
        "link_kinds": {k: dict(Counter(r["links"][k]["kind"] for r in recs)) for k in LINK_KEYS},
    }
