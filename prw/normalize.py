"""Normaliza las fichas de EPREL y clasifica los tres enlaces obligatorios.

El anexo II del Reglamento (UE) 2023/1669 obliga a dar en la ficha un enlace web
a: precios orientativos de recambios sin impuestos, instrucciones de reparación y
disponibilidad de recambios. Aquí solo se describe lo que el fabricante declaró;
no se afirma ningún incumplimiento.
"""
import re

LINK_FIELDS = {
    "prices": "webLinkPretaxPrices",
    "repair": "webLinkRepairInstructions",
    "parts": "webLinkInfoSparePartsAvailability",
}

# Solo estos campos salen de la ficha original. Nada de contactDetails ni
# organisation (contienen nombres, teléfonos y correos de personas).
KEEP = {
    "eprelRegistrationNumber": "eprel_id",
    "productModelCoreId": "core_id",
    "versionNumber": "version",
    "supplierOrTrademark": "brand",
    "modelIdentifier": "model",
    "deviceType": "device_type",
    "repairabilityIndex": "repairability_index",
    "repairabilityClass": "repairability_class",
    "energyClass": "energy_class",
    "batteryUserReplaceable": "battery_user_replaceable",
    "minYearsSoftwareUpdates": "min_years_updates",
    "sparePartScore": "spare_part_score",
    "repairInfoScore": "repair_info_score",
}

MARKETPLACES = ("temu.", "aliexpress.", "amazon.", "ebay.", "shein.", "alibaba.")
URL_RE = re.compile(r"^(https?://)?([a-z0-9-]+\.)+[a-z]{2,}(/\S*)?$", re.I)


def classify_link(value):
    """Devuelve (categoría, url_normalizada).

    Categorías: url, marketplace, manual (remite al manual), placeholder
    («/», «-», «N/A»…), empty, other (texto que no es un enlace).
    """
    if value is None:
        return "empty", None
    v = str(value).strip()
    if not v:
        return "empty", None
    low = v.lower()
    if re.fullmatch(r"[\s/\\\-_.–—]*|n/?a|none|null|nil|tbd|0", low):
        return "placeholder", None
    if "manual" in low and not low.startswith(("http", "www.")):
        return "manual", None
    if URL_RE.match(v):
        url = v if low.startswith("http") else "https://" + v
        host = url.split("/")[2].lower()
        if any(m in host for m in MARKETPLACES):
            return "marketplace", url
        return "url", url
    return "other", None


def _brand_key(name):
    return re.sub(r"[^a-z0-9]+", "", (name or "").lower()) or "unknown"


def normalize(hits):
    """Una fila por modelo (productModelCoreId), la versión más alta."""
    best = {}
    for h in hits:
        if h.get("status") not in (None, "PUBLISHED") or h.get("blocked"):
            continue
        key = h.get("productModelCoreId") or h.get("eprelRegistrationNumber")
        if key in best and (best[key].get("versionNumber") or 0) >= (h.get("versionNumber") or 0):
            continue
        best[key] = h
    out = []
    for h in best.values():
        rec = {new: h.get(old) for old, new in KEEP.items()}
        rec["brand"] = (rec["brand"] or "").strip()
        rec["brand_key"] = _brand_key(rec["brand"])
        rec["links"] = {}
        for short, field in LINK_FIELDS.items():
            cat, url = classify_link(h.get(field))
            rec["links"][short] = {"kind": cat, "url": url}
        out.append(rec)
    out.sort(key=lambda r: (r["brand_key"], r["model"] or "", str(r["eprel_id"])))
    return out
