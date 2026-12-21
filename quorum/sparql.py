"""Client per l'endpoint SPARQL della Camera (Virtuoso) + stampa a tabella.

Riprende le convenzioni di votazioniGraph/scarica_votazioni.py:
- parametro format=text/csv e default-graph-uri vuoto
- limite di 10.000 righe per risposta
- header X-SQL-State = risultato troncato per timeout
- 403/429/503 = troppe richieste: attendere e rallentare
"""
import csv
import io
import time
import urllib.error
import urllib.parse
import urllib.request

ENDPOINT = "https://dati.camera.it/sparql"
UA = "quorum/0.1 (progetto di ricerca text-to-SPARQL su open data Camera)"

PREFISSI = """PREFIX ocd: <http://dati.camera.it/ocd/>
PREFIX dc: <http://purl.org/dc/elements/1.1/>
PREFIX foaf: <http://xmlns.com/foaf/0.1/>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
"""

_pausa = 0.3

# colori ANSI per il terminale
B, D, G, Y, R, X = "\033[1m", "\033[2m", "\033[32m", "\033[33m", "\033[31m", "\033[0m"


class ErroreSparql(Exception):
    pass


class Troncato(Exception):
    """Il server ha restituito un risultato parziale (timeout di Virtuoso)."""


def esegui(query: str, timeout: int = 120, tentativi: int = 5, prefissi: bool = True):
    """Esegue una SELECT e restituisce (colonne, righe) come liste di stringhe."""
    global _pausa
    if prefissi:
        query = PREFISSI + query
    url = ENDPOINT + "?" + urllib.parse.urlencode(
        {"default-graph-uri": "", "query": query, "format": "text/csv"})
    ultimo = None
    for i in range(tentativi):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/csv"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                if r.headers.get("X-SQL-State"):
                    raise Troncato(r.headers.get("X-SQL-Message", ""))
                testo = r.read().decode("utf-8")
            break
        except urllib.error.HTTPError as e:
            corpo = e.read()[:800].decode("utf-8", "replace")
            if e.code in (400, 404, 500):
                raise ErroreSparql(f"HTTP {e.code}: {corpo}")
            ultimo = f"HTTP {e.code}"
            _pausa = min(3.0, _pausa * 2)
            if i + 1 < tentativi:
                time.sleep(60 * (i + 1))
        except (TimeoutError, OSError) as e:
            # un timeout di lettura vuol dire query troppo pesante: riprovare serve a poco
            lento = isinstance(e, TimeoutError) or "timed out" in str(e)
            if lento and i >= 1:
                raise ErroreSparql(f"timeout dopo {timeout}s (query troppo pesante)")
            ultimo = repr(e)
            if i + 1 < tentativi:
                time.sleep(5 * 2 ** i)
    else:
        raise ErroreSparql(f"fallita dopo {tentativi} tentativi: {ultimo}")
    time.sleep(_pausa)
    if not testo.startswith('"'):
        if not testo.strip():
            return [], []
        raise ErroreSparql("risposta inattesa: " + testo[:300])
    righe = list(csv.reader(io.StringIO(testo)))
    return righe[0], righe[1:]

def stampa_tabella(colonne, righe, max_righe=15, larghezza=38):
    if not righe:
        print(f"   {Y}(nessun risultato){X}")
        return
    def corto(s):
        s = s.replace("\n", " ").strip()
        s = s.replace("http://dati.camera.it/ocd/", "ocd:")
        return s if len(s) <= larghezza else s[: larghezza - 1] + "…"
    larg = [max(len(c), *(len(corto(r[i])) for r in righe[:max_righe])) for i, c in enumerate(colonne)]
    print("   " + B + " │ ".join(c.ljust(w) for c, w in zip(colonne, larg)) + X)
    print("   " + "─┼─".join("─" * w for w in larg))
    for r in righe[:max_righe]:
        print("   " + " │ ".join(corto(v).ljust(w) for v, w in zip(r, larg)))
    if len(righe) > max_righe:
        print(f"   {D}… altre {len(righe) - max_righe} righe nel CSV{X}")
