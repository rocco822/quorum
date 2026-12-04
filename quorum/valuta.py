"""Accuratezza in esecuzione: il risultato della query generata coincide con quello della query gold?

Si confrontano i risultati come INSIEMI di righe: non contano l'ordine delle righe né quello delle
colonne, né i nomi delle colonne. I numeri si normalizzano ("12" = "12.0"), le entità HTML si decodificano.
"""
import html
import re

from quorum.cache import esegui_con_cache
from quorum.sparql import ErroreSparql, Troncato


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


def esegui_sicuro(query, timeout=60):
    """(righe, errore): non solleva mai eccezioni."""
    if query.strip().upper() == "NON_RISPONDIBILE":
        return None, "NON_RISPONDIBILE"
    try:
        _, righe, _ = esegui_con_cache(query, timeout=timeout)
        return righe, None
    except (ErroreSparql, Troncato) as e:
        return None, str(e)[:200]
    except Exception as e:  # noqa: BLE001  (rete, risposte strane)
        return None, f"{type(e).__name__}: {str(e)[:150]}"
