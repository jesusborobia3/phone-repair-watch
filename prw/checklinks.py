"""Comprueba si las URL declaradas en EPREL abren.

    python3 -m prw.checklinks [snapshot] [caché] [--max-age-days 7]

Para cada URL distinta hace un HEAD y, si el servidor no lo admite o falla, un
GET (lee como mucho 64 KB). Sigue redirecciones. Entre dos peticiones al mismo
dominio espera PER_HOST_DELAY segundos. Los resultados se guardan en
data/linkcheck.json y no se repiten hasta que caducan.

Estados:
- ok: responde 2xx (tras redirecciones);
- not_found: 404 o 410;
- blocked: 401, 403, 429 o una redirección que no se puede seguir (bucle con
  cookies, inicio de sesión): el servidor rechaza a los robots y no se sabe si abre;
- http_error: cualquier otro 4xx o 5xx;
- unreachable: DNS, conexión, TLS o tiempo de espera.

Un fallo (not_found, http_error, unreachable) solo se da por confirmado cuando
se repite en dos comprobaciones seguidas separadas al menos RECHECK_HOURS: la
caché guarda fail_streak. Las URL que han fallado una vez se vuelven a mirar
pasado ese plazo, aunque no haya caducado la semana.
"""
import json
import os
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request

UA = "Mozilla/5.0 (compatible; PhoneRepairWatch-linkcheck/0.1)"
TIMEOUT = 20
PER_HOST_DELAY = 2.0
MAX_READ = 65536
STATES = ("ok", "not_found", "blocked", "http_error", "unreachable")
BROKEN = ("not_found", "http_error", "unreachable")
RECHECK_HOURS = 20
CONFIRM_STREAK = 2


def state_for_code(code):
    if 200 <= code < 300:
        return "ok"
    if code in (404, 410):
        return "not_found"
    if code in (401, 403, 429) or 300 <= code < 400:
        return "blocked"
    return "http_error"


def _request(url, method):
    req = urllib.request.Request(url, method=method, headers={
        "User-Agent": UA, "Accept": "text/html,application/pdf,*/*;q=0.8"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        if method == "GET":
            resp.read(MAX_READ)
        return resp.status, resp.geturl()


def check_url(url, opener=_request):
    """Devuelve {"state", "code", "final_url", "error"}."""
    last = None
    for method in ("HEAD", "GET"):
        try:
            code, final = opener(url, method)
            res = {"state": state_for_code(code), "code": code, "final_url": final, "error": None}
        except urllib.error.HTTPError as ex:
            res = {"state": state_for_code(ex.code), "code": ex.code, "final_url": None, "error": None}
        except (urllib.error.URLError, socket.timeout, TimeoutError, ssl.SSLError,
                ConnectionError, ValueError, OSError) as ex:
            reason = getattr(ex, "reason", ex)
            res = {"state": "unreachable", "code": None, "final_url": None,
                   "error": type(reason).__name__ + ": " + str(reason)[:120]}
        if res["state"] == "ok":
            return res
        last = res
    return last


def collect_urls(records):
    urls = set()
    for r in records:
        for ln in r["links"].values():
            if ln.get("url"):
                urls.add(ln["url"])
    return sorted(urls)


def _host(url):
    return url.split("/")[2].lower() if "//" in url else url


def interleave_hosts(urls):
    """Reparte las URL por turnos entre dominios para no esperar en fila."""
    by_host = {}
    for u in urls:
        by_host.setdefault(_host(u), []).append(u)
    out, queues = [], [list(v) for _, v in sorted(by_host.items())]
    while queues:
        for q in queues:
            out.append(q.pop(0))
        queues = [q for q in queues if q]
    return out


def load_cache(path):
    if not os.path.exists(path):
        return {"checked": {}}
    with open(path, encoding="utf-8") as f:
        cache = json.load(f)
    for v in cache["checked"].values():  # por si cambian las reglas de estado
        if v.get("code"):
            v["state"] = state_for_code(v["code"])
    return cache


def run(urls, cache, max_age_days=7, now=None, checker=check_url, sleep=time.sleep, log=None):
    """Comprueba las URL que no están en caché o han caducado. Modifica cache."""
    now = now or time.time()
    def due(u):
        prev = cache["checked"].get(u)
        if not prev:
            return True
        age = now - prev.get("checked_ts", 0)
        if prev.get("state") in BROKEN and prev.get("fail_streak", 1) < CONFIRM_STREAK:
            return age > RECHECK_HOURS * 3600
        return age > max_age_days * 86400

    todo = [u for u in urls if due(u)]
    todo = interleave_hosts(todo)
    last_hit = {}
    for i, url in enumerate(todo, 1):
        host = _host(url)
        wait = PER_HOST_DELAY - (time.time() - last_hit.get(host, 0))
        if wait > 0:
            sleep(wait)
        res = checker(url)
        last_hit[host] = time.time()
        prev = cache["checked"].get(url) or {}
        if res["state"] in BROKEN:
            # Las entradas antiguas no traen fail_streak: si fallaron, cuentan como 1.
            res["fail_streak"] = prev.get("fail_streak", 1) + 1 if prev.get("state") in BROKEN else 1
        else:
            res["fail_streak"] = 0
        res["checked_ts"] = int(now)
        res["checked_at"] = time.strftime("%Y-%m-%d", time.gmtime(now))
        cache["checked"][url] = res
        if log:
            log(f"[{i}/{len(todo)}] {res['state']:<11} {res['code'] or '':<4} {url}")
    cache["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))
    return len(todo)


def save_cache(cache, path):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(tmp, path)


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    max_age = 7
    if "--max-age-days" in argv:
        max_age = float(argv[argv.index("--max-age-days") + 1])
        args = [a for a in args if a != argv[argv.index("--max-age-days") + 1]]
    snap = args[0] if args else "data/snapshot.json"
    cache_path = args[1] if len(args) > 1 else "data/linkcheck.json"
    with open(snap, encoding="utf-8") as f:
        records = json.load(f)["records"]
    from .normalize import refresh
    refresh(records)
    cache = load_cache(cache_path)
    n = run(collect_urls(records), cache, max_age, log=lambda s: print(s, flush=True))
    save_cache(cache, cache_path)
    from collections import Counter
    c = Counter(v["state"] for v in cache["checked"].values())
    print(f"checked {n} URLs; cache: {dict(c)}")


if __name__ == "__main__":
    main(sys.argv[1:])
