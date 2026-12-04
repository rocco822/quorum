"""Prova uno o più template: genera qualche esempio, esegue la query gold e mostra il risultato.

Controlli automatici su ogni esempio:
  - nessun segnaposto rimasto non sostituito
  - la query gold si esegue senza errori
  - il risultato non è vuoto (salvo `vuoto_ammesso: true` nel template)

Uso (dalla radice della repo):
    python scripts/prova_template.py T01              # 5 esempi
    python scripts/prova_template.py T05 T21 -n 3
    python scripts/prova_template.py --tutti -n 2
    python scripts/prova_template.py T05 --oggi 2023-06-01   # fissa la data di riferimento
"""
import argparse
import datetime as dt
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quorum import template  # noqa: E402
from quorum.cache import esegui_con_cache  # noqa: E402
from quorum.sparql import B, D, G, R, X, Y, ErroreSparql, Troncato, stampa_tabella  # noqa: E402


def sospetti_doppioni(righe):
    """Righe che coincidono con un'altra su tutti i campi non vuoti (tipico di F1/F26)."""
    for i, a in enumerate(righe):
        for j, b in enumerate(righe):
            if i != j and a != b and all(x == y or x == "" or y == "" for x, y in zip(a, b)):
                return True
    return len({tuple(r) for r in righe}) < len(righe)


def prova(id_t, n, rng, oggi):
    t = template.carica(id_t)
    print(f"\n{B}{'═' * 78}\n{t['id']} — {t['titolo']}  (livello {t['livello']}"
          f"{', solo test' if t['solo_test'] else ''}){X}")
    ok = vuoti = 0
    for i in range(n):
        try:
            es = template.istanzia(t, rng, oggi)
        except Exception as e:  # noqa: BLE001
            print(f"   {R}✗ errore nel riempimento: {e}{X}")
            continue
        print(f"\n{B}[{i + 1}/{n}]{X} {D}oggi = {es['oggi']}{X}")
        print(f"{B}D:{X} {es['domanda']}")
        print(f"{D}{es['sparql']}{X}")
        if "[[" in es["sparql"] or "[[" in es["domanda"]:
            print(f"   {R}✗ segnaposto non sostituito{X}")
            continue
        t0 = time.time()
        try:
            col, righe, da_cache = esegui_con_cache(es["sparql"], timeout=t["timeout"])
        except (ErroreSparql, Troncato) as e:
            print(f"   {R}✗ la query gold non si esegue: {str(e)[:300]}{X}")
            continue
        fonte = "cache" if da_cache else f"{time.time() - t0:.1f}s"
        if not righe and not t["vuoto_ammesso"]:
            print(f"   {R}✗ risultato vuoto ({fonte}){X}")
            continue
        if sospetti_doppioni(righe):
            print(f"   {R}✗ righe doppie o quasi doppie: manca DISTINCT/STR() o serve un GROUP BY ({fonte}){X}")
            stampa_tabella(col, righe, max_righe=8)
            continue
        vuoti += not righe
        print(f"   {G}✓ {len(righe)} righe ({fonte}){X}")
        stampa_tabella(col, righe, max_righe=8)
        ok += 1
        if not da_cache:
            time.sleep(1.0)  # gentilezza verso il server (D22)
    colore = G if ok == n else Y
    print(f"\n{colore}{t['id']}: {ok}/{n} esempi validi{X}")
    if n >= 2 and vuoti * 2 > n:
        print(f"{Y}⚠ {t['id']}: {vuoti}/{n} risultati vuoti: controlla il percorso nei dati{X}")
    return ok, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("template", nargs="*", help="es. T01 T05")
    ap.add_argument("--tutti", action="store_true")
    ap.add_argument("-n", type=int, default=5)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--oggi", help="data di riferimento fissa AAAA-MM-GG (default: casuale)")
    a = ap.parse_args()
    ids = template.tutti() if a.tutti else a.template
    if not ids:
        ap.error("indica uno o più template, oppure --tutti")
    rng = random.Random(a.seed)
    oggi = dt.date.fromisoformat(a.oggi) if a.oggi else None
    tot_ok = tot = 0
    for id_t in ids:
        ok, n = prova(id_t, a.n, rng, oggi)
        tot_ok, tot = tot_ok + ok, tot + n
    print(f"\n{B}Totale: {tot_ok}/{tot} esempi validi{X}")


if __name__ == "__main__":
    main()
