"""Normaliza las fichas de EPREL y clasifica los tres enlaces obligatorios.

El anexo II del Reglamento (UE) 2023/1669 obliga a dar en la ficha un enlace web
a: precios orientativos de recambios sin impuestos, instrucciones de reparación y
disponibilidad de recambios. Aquí solo se describe lo que el fabricante declaró;
no se afirma ningún incumplimiento.
"""
import re

from .brands import brand_key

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
# Dominios reservados para ejemplos (RFC 2606): son un relleno, no un enlace.
PLACEHOLDER_HOSTS = {"example.com", "www.example.com", "example.org", "www.example.org", "example.net", "www.example.net"}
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
        if host.split(":")[0] in PLACEHOLDER_HOSTS:
            return "placeholder", None
        if any(m in host for m in MARKETPLACES):
            return "marketplace", url
        return "url", url
    return "other", None


_brand_key = brand_key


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


def refresh(records):
    """Reaplica la clave de marca y la clasificación de URL a una instantánea ya
    guardada, para que los cambios de alias o de reglas no exijan descargar otra vez."""
    for r in records:
        r["brand_key"] = brand_key(r.get("brand"))
        for ln in r["links"].values():
            if ln.get("url"):
                kind, url = classify_link(ln["url"])
                if kind in ("url", "marketplace"):
                    ln["kind"], ln["url"] = kind, url
                else:
                    ln["kind"], ln["url"] = kind, None
    return records
