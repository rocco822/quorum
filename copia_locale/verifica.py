"""Controlla la copia locale: riesegue le query gold dei test e le confronta con le risposte dell'endpoint.

    python copia_locale/verifica.py [--template T19 T75] [--secondi 60] [--processi 2]

Sulla copia del dicembre 2026: 911 uguali su 1.023. I motivi delle differenze sono in D35 (docs/DECISIONI.md).
"""
import argparse
import collections
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)
from quorum.cache import _chiave  # noqa: E402
from quorum.locale import EsecutoreVirtuoso  # noqa: E402
from quorum.valuta import confronta, righe_endpoint  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", nargs="+", help="solo questi template")
    ap.add_argument("--secondi", type=int, default=60)
    ap.add_argument("--processi", type=int, default=2)
    a = ap.parse_args()
    e = EsecutoreVirtuoso(a.secondi)
    if not e.acceso():
        sys.exit("il Virtuoso locale è spento: python copia_locale/virtuoso.py avvia")
    viste, lavori = set(), []
    for liv in ("test_template", "test_valori", "test_formulazione"):
        for x in map(json.loads, open(os.path.join(RADICE, "data", "test", f"{liv}.jsonl"), encoding="utf-8")):
            k = _chiave(x["sparql"])
            if k in viste or (a.template and x["template"] not in a.template):
                continue
            viste.add(k)
            lavori.append(x)
    t0 = time.time()

    def esito(x):
        righe, errore = e.esegui(x["sparql"])
        return x["template"], "errore" if errore else "uguali" if confronta(righe_endpoint(x["sparql"]), righe)[0] else "diverse"

    with ThreadPoolExecutor(a.processi) as p:
        esiti = list(p.map(esito, lavori))
    t = collections.defaultdict(collections.Counter)
    for template, come in esiti:
        t[template][come] += 1
    for k in sorted(t):
        if set(t[k]) != {"uguali"}:
            print(k, dict(t[k]))
    n = sum(come == "uguali" for _, come in esiti)
    print(f"uguali all'endpoint: {n}/{len(esiti)} ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
