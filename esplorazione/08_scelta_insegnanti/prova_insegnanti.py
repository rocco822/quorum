"""Prova dei modelli insegnanti: stesse 50 domande, 5 riformulazioni per modello.

    python esplorazione/08_scelta_insegnanti/prova_insegnanti.py genera     # chiama le API (costo stimato < 0,10 €)
    python esplorazione/08_scelta_insegnanti/prova_insegnanti.py metriche   # solo calcolo, nessuna chiamata

Risultati in risultati/: domande.jsonl, <modello>.jsonl.
"""
import argparse
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # radice della repo
from quorum.insegnante import LimiteSpesaSuperato, spesa_totale  # noqa: E402
from quorum.riformula import ancore, conserva, riformula_blocco, varieta  # noqa: E402
from quorum.sparql import B, D, G, R, X, Y  # noqa: E402
from quorum.template import carica, istanzia, tutti  # noqa: E402

CARTELLA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "risultati")
# nome breve → (modello API, temperatura, reasoning_effort)
MODELLI = {
    "small4": ("mistral-small-latest", 0.8, "none"),
    "large4": ("mistral-large-4", 0.8, "low"),
    "glm53": ("zai-glm-5-3", 0.8, "low"),
}
BLOCCO, K = 10, 5


def domande_base(n, seed):
    p = os.path.join(CARTELLA, "domande.jsonl")
    if os.path.exists(p) and os.path.getsize(p) > 0:
        return [json.loads(r) for r in open(p, encoding="utf-8")]
    rng = random.Random(seed)
    ids = [i for i in tutti() if not carica(i)["solo_test"]]
    scelti = sorted(rng.sample(ids, min(n, len(ids))))
    esempi = []
    for k, tid in enumerate(scelti, 1):
        e = istanzia(carica(tid), rng)
        e["id"] = k
        esempi.append(e)
        print(f"{D}{k:3} {tid}{X} {e['domanda']}")
    os.makedirs(CARTELLA, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        for e in esempi:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    return esempi


def genera(esempi, quali):
    for breve in quali:
        modello, temp, eff = MODELLI[breve]
        p = os.path.join(CARTELLA, f"{breve}.jsonl")
        fatti = {json.loads(r)["id"] for r in open(p, encoding="utf-8")} if os.path.exists(p) else set()
        da_fare = [e for e in esempi if e["id"] not in fatti]
        print(f"\n{B}{breve}{X} ({modello}): {len(da_fare)} domande da riformulare")
        for i in range(0, len(da_fare), BLOCCO):
            blocco = da_fare[i:i + BLOCCO]
            t0, s0 = time.time(), spesa_totale()
            try:
                ris, grezzo = riformula_blocco(modello, [(e["id"], e["domanda"]) for e in blocco], k=K,
                                               temperatura=temp, ragionamento=eff, scopo=f"prova_{breve}")
            except LimiteSpesaSuperato as ex:
                print(f"{R}STOP: {ex}{X}")
                return
            except RuntimeError as ex:  # errore persistente: salto il blocco, si recupera rilanciando
                print(f"{R}  blocco {i // BLOCCO + 1} fallito: {str(ex)[:120]}{X}")
                continue
            if not ris:
                print(f"{R}  risposta non in JSON valido:{X} {grezzo[:200]!r}")
                continue
            with open(p, "a", encoding="utf-8") as f:
                for e in blocco:
                    if e["id"] in ris:
                        f.write(json.dumps({"id": e["id"], "riformulazioni": ris[e["id"]]}, ensure_ascii=False) + "\n")
            mancanti = [e["id"] for e in blocco if e["id"] not in ris]
            print(f"  blocco {i // BLOCCO + 1}: {len(blocco) - len(mancanti)}/{len(blocco)} ok  "
                  f"{time.time() - t0:5.1f} s  {spesa_totale() - s0:.4f} €"
                  + (f"  {Y}mancano {mancanti}{X}" if mancanti else ""))
    print(f"\nSpesa totale registrata: {G}{spesa_totale():.4f} €{X}")


def metriche(esempi):
    per_id = {e["id"]: e for e in esempi}
    print(f"\n{'modello':8} {'domande':>7} {'riform.':>7} {'conservate':>11} {'distinct-2':>10} {'distanza':>8} {'doppioni':>8} {'n≠5':>4}")
    perdite = {}
    for breve in MODELLI:
        p = os.path.join(CARTELLA, f"{breve}.jsonl")
        if not os.path.exists(p):
            continue
        righe = [json.loads(r) for r in open(p, encoding="utf-8")]
        tot = ok = dop = storti = 0
        d2 = dist = 0.0
        for r in righe:
            e, rif = per_id[r["id"]], r["riformulazioni"]
            anc = ancore(e)
            for x in rif:
                persi = conserva(x, anc)
                tot += 1
                ok += not persi
                if persi:
                    perdite.setdefault(breve, []).append((e["domanda"], x, persi))
            v = varieta(e["domanda"], rif)
            d2, dist, dop = d2 + v["distinct2"], dist + v["distanza"], dop + v["doppioni"]
            storti += len(rif) != K
        n = max(1, len(righe))
        print(f"{breve:8} {len(righe):7} {tot:7} {ok / max(1, tot):10.1%} {d2 / n:10.2f} {dist / n:8.2f} {dop:8} {storti:4}")
    for breve, lista in perdite.items():
        print(f"\n{B}{breve}{X}: riformulazioni che hanno perso informazioni (prime 6 di {len(lista)})")
        for orig, x, persi in lista[:6]:
            print(f"  {D}{orig}{X}\n  → {x}  {R}{', '.join(persi)}{X}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("azione", choices=["genera", "metriche"])
    ap.add_argument("--modelli", nargs="+", default=list(MODELLI), choices=list(MODELLI))
    ap.add_argument("-n", type=int, default=50)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    es = domande_base(a.n, a.seed)
    if a.azione == "genera":
        genera(es, a.modelli)
    metriche(es)
