"""Valutazione alla cieca delle riformulazioni dei tre insegnanti.

    python esplorazione/08_scelta_insegnanti/valuta_alla_cieca.py          # 20 domande; si può interrompere e riprendere
    python esplorazione/08_scelta_insegnanti/valuta_alla_cieca.py --svela  # mostra solo il risultato

Per ogni domanda vedi l'originale e tre gruppi di riformulazioni (A, B, C) in ordine casuale.
Scrivi un voto da 1 a 5 per ciascun gruppo (qualità + varietà + naturalezza), poi
eventualmente le lettere dei gruppi con almeno un ERRORE DI SIGNIFICATO. Esempi:
    4 3 5        → voti, nessun errore
    4 2 5 b      → il gruppo B contiene una riformulazione che cambia il senso
    s            → salta la domanda          q → esci (i voti dati restano salvati)
"""
import argparse
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # radice della repo
from quorum.sparql import B, D, G, R, X, Y  # noqa: E402

CARTELLA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "risultati")
MODELLI = ["small4", "large4", "glm53"]
FILE_VOTI = os.path.join(CARTELLA, "valutazione.jsonl")


def carica():
    domande = {json.loads(r)["id"]: json.loads(r) for r in open(os.path.join(CARTELLA, "domande.jsonl"), encoding="utf-8")}
    rif = {}
    for m in MODELLI:
        for r in open(os.path.join(CARTELLA, f"{m}.jsonl"), encoding="utf-8"):
            r = json.loads(r)
            rif.setdefault(r["id"], {})[m] = r["riformulazioni"]
    comuni = sorted(i for i, d in rif.items() if len(d) == len(MODELLI))
    return domande, rif, comuni


def svela():
    if not os.path.exists(FILE_VOTI):
        print("Nessun voto ancora.")
        return
    voti = [json.loads(r) for r in open(FILE_VOTI, encoding="utf-8")]
    print(f"\n{B}Risultato su {len(voti)} domande{X}\n{'modello':8} {'voto medio':>10} {'errori di senso':>16} {'preferito':>10}")
    for m in MODELLI:
        v = [x["voti"][m] for x in voti]
        err = sum(m in x["errori"] for x in voti)
        pref = sum(x["voti"][m] == max(x["voti"].values()) for x in voti)
        print(f"{m:8} {sum(v) / len(v):10.2f} {err:16} {pref:10}")


def main(n, seed):
    domande, rif, comuni = carica()
    rng = random.Random(seed)
    scelte = sorted(rng.sample(comuni, min(n, len(comuni))))
    fatte = {json.loads(r)["id"] for r in open(FILE_VOTI, encoding="utf-8")} if os.path.exists(FILE_VOTI) else set()
    for k, i in enumerate(scelte, 1):
        if i in fatte:
            continue
        ordine = MODELLI[:]
        random.Random(seed * 1000 + i).shuffle(ordine)  # stesso ordine se riprendi
        print(f"\n{D}── {k}/{len(scelte)} ──────────────────────────────────────────{X}")
        print(f"{B}Originale:{X} {domande[i]['domanda']}")
        for lettera, m in zip("ABC", ordine):
            print(f"\n {Y}{lettera}{X}")
            for x in rif[i][m]:
                print(f"   • {x}")
        while True:
            r = input(f"\n{G}voti A B C [+ lettere con errori di senso] (s=salta, q=esci): {X}").strip().lower()
            if r == "q":
                svela()
                return
            if r == "s":
                break
            p = r.split()
            try:
                numeri = [int(x) for x in p[:3]]
                errori = set("".join(p[3:]))
                assert len(numeri) == 3 and all(1 <= x <= 5 for x in numeri) and errori <= set("abc")
            except (ValueError, AssertionError):
                print(f"{R}formato: tre numeri da 1 a 5, poi eventuali lettere (es. 4 2 5 b){X}")
                continue
            mappa = dict(zip("abc", ordine))
            rec = {"id": i, "voti": {mappa[l]: v for l, v in zip("abc", numeri)},
                   "errori": sorted(mappa[l] for l in errori)}
            with open(FILE_VOTI, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
            break
    svela()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=20)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--svela", action="store_true")
    a = ap.parse_args()
    svela() if a.svela else main(a.n, a.seed)
