"""Cache su file dei risultati SPARQL (D22): ogni query si esegue una volta sola.

Ogni risultato è un file JSON in cache/sparql/<2 caratteri>/<hash>.json con la query,
le colonne, le righe e quando è stata eseguita. Gli errori non vengono salvati,
così una query fallita si può riprovare.
"""
import hashlib
import json
import os
import re
import time

from quorum.sparql import esegui

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARTELLA = os.path.join(RADICE, "cache", "sparql")


def _chiave(query: str) -> str:
    normalizzata = re.sub(r"\s+", " ", query.strip())
    return hashlib.sha256(normalizzata.encode("utf-8")).hexdigest()


def _percorso(chiave: str) -> str:
    return os.path.join(CARTELLA, chiave[:2], chiave + ".json")


def esegui_con_cache(query: str, timeout: int = 120, forza: bool = False):
    """Come sparql.esegui, ma legge/scrive la cache. Restituisce (colonne, righe, da_cache)."""
    p = _percorso(_chiave(query))
    if not forza and os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        return d["colonne"], d["righe"], True
    colonne, righe = esegui(query, timeout=timeout)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"query": query, "colonne": colonne, "righe": righe,
                   "eseguita": time.strftime("%Y-%m-%d %H:%M:%S")}, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)
    return colonne, righe, False
