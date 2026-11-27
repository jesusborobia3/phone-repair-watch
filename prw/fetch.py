"""Descarga las fichas de móviles y tabletas (Reglamento (UE) 2023/1669) de EPREL.

Guarda una instantánea normalizada en data/snapshot.json, SIN datos de contacto
(nombres, teléfonos, correos ni direcciones): solo los campos que usa el ranking.
"""
import json
import os
import sys
import time
import urllib.request

from .normalize import normalize

LIST_URL = ("https://eprel.ec.europa.eu/api/products/smartphonestablets20231669"
            "?_page={page}&_limit=100")
HEADERS = {
    # El listado público devuelve 403 sin Referer. Es la misma cabecera que envía
    # la web de EPREL; la vía oficial es la clave de la API pública (pendiente).
    "Referer": "https://eprel.ec.europa.eu/screen/product/smartphonestablets20231669",
    "Accept": "application/json",
    "User-Agent": "phone-repair-watch/0.1 (+open data ranking)",
}


def headers():
    """Cabeceras de la petición. Con EPREL_API_KEY en el entorno se usa la clave
    de la API pública (cabecera x-api-key); sin ella, el Referer de la web."""
    h = dict(HEADERS)
    key = os.environ.get("EPREL_API_KEY", "").strip()
    if key:
        h.pop("Referer", None)
        h["x-api-key"] = key
    return h


def fetch_all(pause=1.0, max_pages=100):
    hits, size = [], None
    h = headers()
    for page in range(1, max_pages + 1):
        req = urllib.request.Request(LIST_URL.format(page=page), headers=h)
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.load(r)
        size = data.get("size")
        if not data.get("hits"):
            break
        hits.extend(data["hits"])
        time.sleep(pause)
    return size, hits


def main(out="data/snapshot.json"):
    size, hits = fetch_all()
    records = normalize(hits)
    snap = {
        "source": "EPREL, https://eprel.ec.europa.eu/",
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "reported_size": size,
        "raw_hits": len(hits),
        "records": records,
    }
    with open(out, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=1, sort_keys=True)
    print(f"{len(hits)} fichas bajadas de {size}; {len(records)} modelos tras deduplicar -> {out}")


if __name__ == "__main__":
    main(*sys.argv[1:])
