"""Confronta la copia locale con l'endpoint: riesegue le query gold e le paragona alla cache.

  python strumenti/verifica_copia.py [--per-template 3] [--secondi 15] [--processi 2] [--motore virtuoso|oxigraph]

Scrive il dettaglio in data/copia_locale_verifica_MOTORE.jsonl.
"""
import argparse
import collections
import json
import os
import sys
import threading
import time

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)
from quorum.cache import _chiave, _percorso  # noqa: E402
from quorum.locale import Esecutore, EsecutoreVirtuoso  # noqa: E402
from quorum.valuta import confronta  # noqa: E402

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-template", type=int, help="al massimo n query per template")
    ap.add_argument("--template", nargs="+", help="solo questi template")
    ap.add_argument("--secondi", type=int, default=15)
    ap.add_argument("--processi", type=int, default=2)
    ap.add_argument("--motore", choices=("virtuoso", "oxigraph"), default="virtuoso")
    a = ap.parse_args()
    viste, per_t, lavori = set(), collections.Counter(), []
    for liv in ("test_template", "test_valori", "test_formulazione"):
        for x in map(json.loads, open(os.path.join(RADICE, "data", "test", f"{liv}.jsonl"), encoding="utf-8")):
            k = _chiave(x["sparql"])
            if k in viste or (a.template and x["template"] not in a.template) or (a.per_template and per_t[x["template"]] >= a.per_template):
                continue
            viste.add(k)
            per_t[x["template"]] += 1
            lavori.append(x)
    t0, esiti = time.time(), []
    coda, blocco = iter(lavori), threading.Lock()

    def filo():
        e = (EsecutoreVirtuoso if a.motore == "virtuoso" else Esecutore)(a.secondi)
        while True:
            with blocco:
                x = next(coda, None)
            if x is None:
                return e.chiudi()
            attese = json.load(open(_percorso(_chiave(x["sparql"])), encoding="utf-8"))["righe"]
            t = time.time()
            righe, err = e.esegui(x["sparql"])
            ok, f1 = (False, 0.0) if err else confronta(attese, righe)
            esiti.append(dict(template=x["template"], id=x["id"], uguale=ok, f1=f1, errore=err, secondi=round(time.time() - t, 2),
                              n_attese=len(attese), n_locali=None if err else len(righe), query=x["sparql"],
                              attese=attese[:5], locali=(righe or [])[:5]))

    fili = [threading.Thread(target=filo) for _ in range(a.processi)]
    [f.start() for f in fili]
    [f.join() for f in fili]
    with open(os.path.join(RADICE, "data", f"copia_locale_verifica_{a.motore}.jsonl"), "w", encoding="utf-8") as f:
        f.writelines(json.dumps(e, ensure_ascii=False) + "\n" for e in esiti)
    t = collections.defaultdict(collections.Counter)
    for e in esiti:
        t[e["template"]]["uguali" if e["uguale"] else ("errore" if e["errore"] else "diverse")] += 1
    for k in sorted(t):
        if set(t[k]) != {"uguali"}:
            print(k, dict(t[k]))
    n = sum(e["uguale"] for e in esiti)
    print(f"uguali alla cache: {n}/{len(esiti)}; template tutti uguali: {sum(set(c) == {'uguali'} for c in t.values())}/{len(t)}; {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
