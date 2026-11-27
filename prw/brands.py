"""Clave de marca: unifica variantes del mismo fabricante.

EPREL deja escribir la marca a mano, así que la misma empresa aparece como
«DOOGEE», «Doogee» y «Shenzhen DOOGEE Hengtong Technology CO.,LTD». La clave se
calcula en dos pasos:

1. minúsculas, solo letras y números, sin la forma jurídica final
   (co ltd, limited, gmbh, inc, s.r.o., b.v., sp. z o.o.…);
2. una tabla de alias revisada a mano (ALIASES) para los casos que no se
   resuelven solos. Solo se unen nombres que son claramente la misma empresa;
   las submarcas con nombre propio (POCO, REDMI, Black Shark…) no se tocan
   salvo que la variante sea la razón social de esa misma submarca.
"""
import re
import unicodedata

_LEGAL_SUFFIX = re.compile(
    r"(coltd|colimited|companylimited|company|limited|ltd|gmbh|inc|lnc|llc|sro|bv|srl|spzoo)$"
)

# variante (clave tras el paso 1) -> clave canónica
ALIASES = {
    "shenzhendoogeehengtongtechnology": "doogee",
    "nubiatechnology": "nubia",
    "xiaomicommunications": "xiaomi",
    "blacksharktechnologiesnanchang": "blackshark",
    "agmmobile": "agm",
    "jcbphone": "jcb",
    "vekfu1pc": "vekfulpc",
    "shenzhenlageniotechnology": "lagenio",
    "shenzhenpeichengtechnology": "peicheng",
    "shenzhenviqeetechnology": "viqee",
    "chuwlinnovationandtechnologyshenzhen": "chuwi",
    "solanamobile": "solana",
    "shenzhenshilangweishundianzikeji": "shenzhenlangweishunelectronictechnology",
}


def base_key(name):
    s = unicodedata.normalize("NFKC", name or "").lower()
    s = re.sub(r"[\s,.]co\.?\s*$", "", s)  # «… Technology Co.» (palabra suelta)
    s = re.sub(r"[^a-z0-9]+", "", s)
    prev = None
    while s and s != prev:
        prev = s
        s = _LEGAL_SUFFIX.sub("", s) if len(s) > 4 else s
    return s or "unknown"


def brand_key(name):
    k = base_key(name)
    return ALIASES.get(k, k)
