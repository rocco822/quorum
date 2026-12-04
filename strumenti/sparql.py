"""Esegue una query SPARQL sull'endpoint della Camera e stampa il risultato.

Uso:
    python strumenti/sparql.py esplorazione/02_tour_xix/risultati/07_stessa_persona_piu_legislature.rq
    python strumenti/sparql.py -q 'SELECT ?s WHERE { ?s a ocd:gruppoParlamentare } LIMIT 5'

I prefissi (ocd:, dc:, foaf:, rdf:, rdfs:, xsd:) sono aggiunti in automatico
se la query non li dichiara già.
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # radice della repo
from quorum.sparql import esegui, ErroreSparql, Troncato, stampa_tabella  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?", help="file .rq con la query")
    ap.add_argument("-q", "--query", help="query scritta direttamente")
    ap.add_argument("-n", "--righe", type=int, default=30, help="righe da mostrare (default 30)")
    a = ap.parse_args()
    if not (a.file or a.query):
        ap.error("serve un file .rq oppure -q 'QUERY'")
    q = a.query or open(a.file, encoding="utf-8").read()
    t0 = time.time()
    try:
        col, righe = esegui(q, prefissi="PREFIX ocd:" not in q)
    except (ErroreSparql, Troncato) as e:
        sys.exit(f"ERRORE: {e}")
    print(f"{len(righe)} righe in {time.time() - t0:.1f}s\n")
    stampa_tabella(col, righe, max_righe=a.righe)


if __name__ == "__main__":
    main()
