"""Esegue le query SPARQL in locale, quando l'endpoint della Camera non è disponibile.

Due motori sugli stessi dati:
- EsecutoreVirtuoso: strumenti/virtuoso.py, stesso motore dell'endpoint (da preferire);
- Esecutore: Oxigraph, strumenti/copia_locale.py. Differenze da Virtuoso: rifiuta `(STR(?x) AS ?x)`
  (qui si rinomina l'alias), la divisione tra interi dà un decimale, alcune query sui voti non finiscono.
In ogni caso gold e generata vanno eseguite sullo stesso motore, mai una qui e una in cache.
"""
import csv
import io
import multiprocessing as mp
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from quorum.sparql import PREFISSI

COPIA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "copia_locale")


def rinomina_alias(query):
    """(espressione con ?x AS ?x) -> (espressione con ?x AS ?x_out)"""
    out, fine = [], 0
    for m in re.finditer(r"\bAS\s+\?(\w+)\s*\)", query, re.I):
        livello, i = 1, m.start() - 1
        while i >= 0 and livello:
            livello += {")": 1, "(": -1}.get(query[i], 0)
            i -= 1
        if re.search(r"\?" + m[1] + r"\b", query[i + 1:m.start()]):
            out.append(query[fine:m.start()] + f"AS ?{m[1]}_out)")
            fine = m.end()
    return "".join(out) + query[fine:]


def _lavora(conn):
    from pyoxigraph import Store
    store = Store.read_only(COPIA)
    while True:
        q = conn.recv()
        try:
            r = store.query(PREFISSI + rinomina_alias(q))
            n = len(r.variables)
            conn.send(([["" if s[i] is None else s[i].value for i in range(n)] for s in r], None))
        except Exception as e:  # noqa: BLE001
            conn.send((None, f"{type(e).__name__}: {str(e)[:300]}"))


class Esecutore:
    """Esegue le query in un processo separato, che si può fermare se una è troppo lenta."""

    def __init__(self, secondi=60):
        self.secondi, self.p = secondi, None

    def esegui(self, query):
        """(righe, errore): non solleva eccezioni."""
        if self.p is None or not self.p.is_alive():
            self.conn, figlio = mp.Pipe()
            self.p = mp.Process(target=_lavora, args=(figlio,), daemon=True)
            self.p.start()
            figlio.close()   # così, se il processo muore, ce ne accorgiamo subito
        self.conn.send(query)
        try:
            if self.conn.poll(self.secondi):
                return self.conn.recv()
            errore = f"timeout dopo {self.secondi}s"
        except EOFError:
            errore = "il processo si è chiuso"
        self.chiudi()
        return None, errore

    def chiudi(self):
        if self.p:
            self.p.kill()
            self.p.join()
            self.p = None


def _chiusa(testo, i, apre, chiude):
    """Posizione della parentesi che chiude quella in testo[i] (o la fine del testo)."""
    livello = 0
    for j in range(i, len(testo)):
        livello += {apre: 1, chiude: -1}.get(testo[j], 0)
        if not livello:
            return j
    return len(testo)


def correggi_gruppi(query):
    """SELECT (STR(?d) AS ?g) ... GROUP BY ?d  ->  SELECT (MIN(STR(?d)) AS ?g) ... GROUP BY ?d

    Virtuoso 7.2.17 sbaglia se STR(?d) compare anche in un FILTER: dà a tutti i gruppi lo stesso valore
    (l'endpoint della Camera no). Dentro un gruppo ?d è costante, quindi MIN non cambia il significato.
    Si tocca solo ciò che usa variabili del GROUP BY: le query sbagliate devono restare sbagliate.
    """
    # stringhe, IRI e commenti sostituiti da spazi: stesse posizioni, niente parentesi ingannevoli
    nuda = re.sub(r"""<[^<>"{}\s]*>|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|#[^\n]*""", lambda m: " " * len(m[0]), query)
    inserti = []
    for sel in re.finditer(r"\bSELECT\b", nuda, re.I):
        i, espressioni = sel.end(), []
        while i < len(nuda) and nuda[i] != "{":
            if nuda[i] == "(":
                fine = _chiusa(nuda, i, "(", ")")
                espressioni.append((i + 1, fine))
                i = fine
            i += 1
        coda = nuda[_chiusa(nuda, i, "{", "}") + 1:].split("}")[0]
        gruppo = re.search(r"\bGROUP\s+BY\b(.*?)(?:\bHAVING\b|\bORDER\s+BY\b|\bLIMIT\b|\bOFFSET\b|$)", coda, re.I | re.S)
        if not gruppo:
            continue
        chiavi = gruppo[1]
        while "(" in chiavi:   # GROUP BY STR(?d): ?d non è una variabile del gruppo
            chiavi, prima = re.sub(r"\([^()]*\)", " ", chiavi), chiavi
            if chiavi == prima:
                break
        chiavi = set(re.findall(r"\?\w+", chiavi))
        for a, b in espressioni:
            m = re.match(r"(.*\))\s*AS\s+\?\w+\s*$", nuda[a:b], re.I | re.S)
            if m and not re.search(r"\b(COUNT|SUM|MIN|MAX|AVG|SAMPLE|GROUP_CONCAT)\s*\(", m[1], re.I):
                usate = set(re.findall(r"\?\w+", m[1]))
                if usate and usate <= chiavi:
                    inserti += [(a, "MIN("), (a + len(m[1]), ")")]
    for pos, testo in sorted(inserti, reverse=True):
        query = query[:pos] + testo + query[pos:]
    return query


class EsecutoreVirtuoso:
    """Come Esecutore, ma interroga il Virtuoso locale con gli stessi parametri usati per l'endpoint."""

    URL = "http://127.0.0.1:8890/sparql"

    def __init__(self, secondi=60, tentativi=3):
        self.secondi, self.tentativi = secondi, tentativi

    def acceso(self):
        return self.esegui("SELECT ?s WHERE { ?s a ocd:legislatura } LIMIT 1")[1] is None

    def esegui(self, query):
        """(righe, errore): non solleva eccezioni. Riprova gli errori passeggeri: ogni tanto Virtuoso dichiara un timeout (S1T00, S1TAT) dopo pochi secondi."""
        for i in range(self.tentativi):
            righe, errore = self._una_volta(correggi_gruppi(query))
            if not errore or not re.search(r"S1T00|S1TAT|deadlock|risposta inattesa|URLError|Connection|RemoteDisconnected", errore):
                break
            time.sleep(i)
        return righe, errore

    def _una_volta(self, query):
        dati = urllib.parse.urlencode({"default-graph-uri": "", "query": PREFISSI + query, "format": "text/csv"}).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(self.URL, data=dati, headers={"Accept": "*/*"}), timeout=self.secondi) as r:
                if r.headers.get("X-SQL-State"):
                    return None, "troncato: " + r.headers.get("X-SQL-Message", "")[:200]
                testo = r.read().decode("utf-8")
                if not testo.startswith('"'):   # manca l'intestazione: non è un risultato, nemmeno vuoto
                    return None, "risposta inattesa: " + testo[:200]
                return list(csv.reader(io.StringIO(testo)))[1:], None
        except urllib.error.HTTPError as e:
            return None, f"HTTP {e.code}: {e.read()[:300].decode('utf-8', 'replace')}"
        except (TimeoutError, OSError) as e:
            return None, f"timeout dopo {self.secondi}s" if "timed out" in str(e) else repr(e)[:200]

    def chiudi(self):
        pass
