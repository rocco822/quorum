"""Il prompt del compito, identico in training e in valutazione.

Corto di proposito: ogni token del prompt di sistema si ripete in ogni esempio di training.
La data di "oggi" è nel prompt (D8/D28): il modello deve usarla per "quest'anno", "attualmente"...
"""
import datetime as dt
import re

from quorum.segnaposto import MESI

SISTEMA = ("Traduci la domanda in una query SPARQL per l'endpoint dei dati aperti della Camera dei deputati "
           "(dati.camera.it, ontologia OCD, XIX legislatura). I prefissi ocd, dc, foaf, rdf, rdfs, xsd sono già "
           "dichiarati. Oggi è il {oggi}. Rispondi solo con la query, oppure NON_RISPONDIBILE se i dati non "
           "permettono di rispondere.")


def oggi_testo(oggi_iso):
    d = dt.date.fromisoformat(oggi_iso)
    return f"{d.day} {MESI[d.month - 1]} {d.year}"


def messaggi(domanda, oggi_iso, risposta=None, esempi=()):
    """esempi: coppie (domanda, sparql) da mettere prima come dialogo (few-shot)."""
    m = [{"role": "system", "content": SISTEMA.format(oggi=oggi_testo(oggi_iso))}]
    for d, s in esempi:
        m += [{"role": "user", "content": d}, {"role": "assistant", "content": s}]
    m.append({"role": "user", "content": domanda})
    if risposta is not None:
        m.append({"role": "assistant", "content": risposta})
    return m


def compatta(sparql):
    """Toglie indentazione e spazi multipli: meno token da imparare, stessa query."""
    righe = (re.sub(r"[ \t]+", " ", r).strip() for r in sparql.splitlines())
    return "\n".join(r for r in righe if r)
