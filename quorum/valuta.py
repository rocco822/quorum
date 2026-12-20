"""Accuratezza in esecuzione: il risultato della query generata coincide con quello della query gold?

Si confrontano i risultati come INSIEMI di righe: non contano l'ordine delle righe né quello delle
colonne, né i nomi delle colonne. I numeri si normalizzano ("12" = "12.0"), le entità HTML si decodificano.
"""
import functools
import html
import json
import os
import re

from quorum.cache import _chiave, esegui_con_cache
from quorum.sparql import ErroreSparql, Troncato

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOLD_ENDPOINT = os.path.join(RADICE, "data", "dataset", "gold_endpoint.jsonl")   # scritto da strumenti/gold_endpoint.py


def pulisci(testo):
    """Estrae la query: se c'è un blocco ``` prende il primo; toglie righe PREFIX (le aggiungiamo noi)."""
    blocco = re.search(r"```[a-zA-Z]*\s*\n(.*?)```", testo, re.S)
    testo = blocco.group(1) if blocco else re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", testo.strip())
    testo = "\n".join(r for r in testo.splitlines() if not r.strip().upper().startswith("PREFIX "))
    return testo.strip()


def _valore(v):
    v = html.unescape(v).strip()
    try:
        f = float(v)
        return str(int(f)) if f == int(f) else f"{f:.6g}"
    except ValueError:
        return v


def _insieme(righe):
    return {tuple(sorted(_valore(v) for v in r)) for r in righe}


def confronta(righe_gold, righe_pred):
    """Restituisce (esatto, f1) sulle righe."""
    g, p = _insieme(righe_gold), _insieme(righe_pred)
    if not g and not p:
        return True, 1.0
    comuni = len(g & p)
    if not comuni:
        return False, 0.0
    prec, rec = comuni / len(p), comuni / len(g)
    return g == p, 2 * prec * rec / (prec + rec)


def senza_contenuto(righe):
    """Risultato vuoto o fatto solo di zeri: lo indovina anche una query che non trova niente."""
    return all(v in ("", "0") for r in _insieme(righe) for v in r)


@functools.cache
def _gold_endpoint():
    with open(GOLD_ENDPOINT, encoding="utf-8") as f:
        return {x["chiave"]: x["righe"] for x in map(json.loads, f)}


def righe_endpoint(query):
    """Le righe che l'endpoint ha dato a una query gold dei test (None se non è tra quelle salvate)."""
    return _gold_endpoint().get(_chiave(query))


def gold_verificata(template, query, righe):
    """Il risultato della gold sulla copia locale è quello dell'endpoint? None se quello dell'endpoint manca.

    T75 vale come verificata: l'endpoint conta il valore vuoto in COUNT(DISTINCT) e dà 1 presenza in più a
    chi ha almeno un'assenza; la copia coincide con i voti nel CSV (741 righe su 741).
    """
    attese = righe_endpoint(query)
    return None if attese is None else template == "T75" or confronta(attese, righe)[0]


def esegui_sicuro(query, timeout=60, locale=None):
    """(righe, errore): non solleva mai eccezioni. Con `locale` (EsecutoreVirtuoso) non usa endpoint né cache."""
    if query.strip().upper() == "NON_RISPONDIBILE":
        return None, "NON_RISPONDIBILE"
    if locale:
        return locale.esegui(query)
    try:
        _, righe, _ = esegui_con_cache(query, timeout=timeout)
        return righe, None
    except (ErroreSparql, Troncato) as e:
        return None, str(e)[:200]
    except Exception as e:  # noqa: BLE001  (rete, risposte strane)
        return None, f"{type(e).__name__}: {str(e)[:150]}"
