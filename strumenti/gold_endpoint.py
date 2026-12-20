"""Salva in git i risultati che l'endpoint della Camera ha dato alle query gold dei test.

    python strumenti/gold_endpoint.py

Legge cache/sparql/ (fuori da git) e scrive data/dataset/gold_endpoint.jsonl. Serve a chi non ha la cache per
controllare la copia locale (quorum/valuta.py: gold_verificata). Da rilanciare solo se cambiano i test.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quorum.cache import _chiave, _percorso  # noqa: E402
from quorum.valuta import GOLD_ENDPOINT, RADICE  # noqa: E402

voci, mancano = {}, set()
for liv in ("test_template", "test_valori", "test_formulazione", "valid_esecuzione"):
    with open(os.path.join(RADICE, "data", "test", f"{liv}.jsonl"), encoding="utf-8") as f:
        for x in map(json.loads, f):
            k = _chiave(x["sparql"])
            if not os.path.exists(_percorso(k)):
                mancano.add(x["id"])
                continue
            with open(_percorso(k), encoding="utf-8") as c:
                d = json.load(c)
            voci[k] = dict(chiave=k, template=x["template"], eseguita=d["eseguita"], righe=d["righe"])
if mancano:
    sys.exit(f"{len(mancano)} query gold non sono in cache: non scrivo niente ({sorted(mancano)[:5]}...)")
with open(GOLD_ENDPOINT, "w", encoding="utf-8") as f:
    f.writelines(json.dumps(voci[k], ensure_ascii=False) + "\n" for k in sorted(voci))
print(f"{len(voci)} risultati in {os.path.relpath(GOLD_ENDPOINT, RADICE)} ({os.path.getsize(GOLD_ENDPOINT) / 1e6:.1f} MB)")
