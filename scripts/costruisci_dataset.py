"""Dai file generati (data/dataset/) ai file per mlx-lm (data/mlx/) e ai test (data/test/).

    python scripts/costruisci_dataset.py

- train/valid: ogni domanda base con tutte le sue frasi (originale + riformulazioni che
  conservano le informazioni). La validazione è il 5% delle domande base di training,
  con tutte le loro frasi: niente frasi della stessa domanda divise tra train e valid.
- le query in uscita sono compattate (niente indentazione): il modello impara meno token.
- test: una sola frase per domanda base, una riformulazione (non la frase del template),
  in tre file, uno per livello (D32).
- valid_esecuzione: le domande base della validazione nello stesso formato dei test, per
  scegliere il checkpoint con l'accuratezza in esecuzione (e non con il test).
- data/dataset/gold_endpoint.jsonl: le risposte dell'endpoint alle query gold dei test, prese dalla cache.
"""
import hashlib
import json
import os
import random
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quorum.cache import _chiave, _percorso  # noqa: E402
from quorum.prompt import compatta, messaggi  # noqa: E402
from quorum.riformula import ancore, conserva, norm  # noqa: E402
from quorum.sparql import B, D, G, X, Y  # noqa: E402
from quorum.valuta import GOLD_ENDPOINT  # noqa: E402

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORG = os.path.join(RADICE, "data", "dataset")
MLX = os.path.join(RADICE, "data", "mlx")
TEST = os.path.join(RADICE, "data", "test")
QUOTA_VALID = 5


def _h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16) % 100


def leggi(nome):
    """Ignora un'eventuale ultima riga a metà (se la generazione sta ancora scrivendo)."""
    out = []
    for r in open(os.path.join(SORG, nome), encoding="utf-8"):
        try:
            out.append(json.loads(r))
        except ValueError:
            pass
    return out


def salva_gold_endpoint(domande):
    """Le risposte dell'endpoint vanno in git: servono a controllare la copia locale (gold_verificata)."""
    voci = {}
    for x in domande:
        k = _chiave(x["sparql"])
        if not os.path.exists(_percorso(k)):
            return print(f"{D}gold_endpoint.jsonl resta com'è: non tutte le query gold sono in cache{X}")
        with open(_percorso(k), encoding="utf-8") as f:
            d = json.load(f)
        voci[k] = dict(chiave=k, template=x["template"], eseguita=d["eseguita"], righe=d["righe"])
    with open(GOLD_ENDPOINT, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(voci[k], ensure_ascii=False) + "\n" for k in sorted(voci))


def main():
    base = leggi("base.jsonl")
    rif = {r["id"]: r for r in leggi("riformulazioni.jsonl")}
    os.makedirs(MLX, exist_ok=True)
    os.makedirs(TEST, exist_ok=True)
    tenute, scartate, senza_rif = Counter(), Counter(), 0
    uscite = {"train": [], "valid": [], "test_template": [], "test_valori": [], "test_formulazione": [],
              "valid_esecuzione": []}
    for e in base:
        r = rif.get(e["id"])
        if r is None:
            senza_rif += 1
        anc = ancore(e)
        buone, visti = [], {norm(e["domanda"]).strip(" ?.")}
        for x in (r["riformulazioni"] if r else []):
            k = norm(x).strip(" ?.")
            if k in visti:
                continue
            visti.add(k)
            if conserva(x, anc):
                scartate[r["insegnante"]] += 1
            else:
                buone.append(x)
                tenute[r["insegnante"]] += 1
        if e["divisione"] == "train":
            dest = "valid" if _h(f"v:{e['id']}") < QUOTA_VALID else "train"
            for frase in [e["domanda"]] + buone:
                uscite[dest].append({"messages": messaggi(frase, e["oggi"], risposta=compatta(e["sparql"]))})
        if e["divisione"] != "train" or dest == "valid":
            # una frase per domanda base, come nei test; la validazione va in valid_esecuzione
            nome = e["divisione"] if e["divisione"] != "train" else "valid_esecuzione"
            frase = random.Random(e["id"]).choice(buone) if buone else e["domanda"]
            uscite[nome].append({k: e[k] for k in ("id", "template", "oggi", "sparql", "n_righe")}
                                          | {"domanda": frase, "domanda_template": e["domanda"],
                                             "riformulata": bool(buone)})
    rng = random.Random(0)
    for nome in ("train", "valid"):
        rng.shuffle(uscite[nome])
        with open(os.path.join(MLX, f"{nome}.jsonl"), "w", encoding="utf-8") as f:
            for x in uscite[nome]:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
    test = ("test_template", "test_valori", "test_formulazione", "valid_esecuzione")
    for nome in test:
        with open(os.path.join(TEST, f"{nome}.jsonl"), "w", encoding="utf-8") as f:
            for x in uscite[nome]:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")

    salva_gold_endpoint([x for nome in test for x in uscite[nome]])
    print(f"{B}Riformulazioni{X} (filtro ancore):")
    for m in sorted(set(tenute) | set(scartate)):
        tot = tenute[m] + scartate[m]
        print(f"  {m:8} tenute {tenute[m]:5}  scartate {scartate[m]:4} ({scartate[m] / max(1, tot):.1%})")
    if senza_rif:
        print(f"  {Y}{senza_rif} domande base senza riformulazioni (rilancia `genera_dataset.py riformula`){X}")
    print(f"\n{B}File{X}")
    for nome, righe in uscite.items():
        cartella = "data/mlx" if nome in ("train", "valid") else "data/test"
        print(f"  {cartella}/{nome}.jsonl  {len(righe):6} esempi")
    caratteri = sum(len(json.dumps(x, ensure_ascii=False)) for x in uscite["train"])
    print(f"\n{D}Stima: ~{caratteri / 3.2 / 1e6:.1f} M token per epoca di training (≈ 3,2 caratteri per token){X}")
    print(f"{G}Fatto.{X}")


if __name__ == "__main__":
    main()
