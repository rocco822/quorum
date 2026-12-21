"""Esegue le query SPARQL sulla copia locale dei dati della Camera (Virtuoso, cartella copia_locale/).

Gold e generata vanno eseguite tutte e due qui o tutte e due sull'endpoint, mai una per parte.
"""
import csv
import io
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from quorum.sparql import PREFISSI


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
    """Interroga il Virtuoso locale con gli stessi parametri usati per l'endpoint."""

    URL = "http://127.0.0.1:8890/sparql"

    def __init__(self, secondi=60, tentativi=3):
        self.secondi, self.tentativi = secondi, tentativi
        self.colonne = []   # nomi delle colonne dell'ultimo risultato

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
                self.colonne, *righe = csv.reader(io.StringIO(testo))
                return righe, None
        except urllib.error.HTTPError as e:
            return None, f"HTTP {e.code}: {e.read()[:300].decode('utf-8', 'replace')}"
        except (TimeoutError, OSError) as e:
            return None, f"timeout dopo {self.secondi}s" if "timed out" in str(e) else repr(e)[:200]
