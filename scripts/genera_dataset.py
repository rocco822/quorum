"""Generazione del dataset vero, in due fasi riprendibili.

    python scripts/genera_dataset.py base        # istanzia i template ed esegue ogni query gold
    python scripts/genera_dataset.py riformula   # 3 riformulazioni per domanda (50% GLM, 50% Large 4)
    python scripts/genera_dataset.py riformula --segui   # e continua finché la fase base è in corso
    python scripts/genera_dataset.py stato       # conteggi, nessuna chiamata

Se si interrompe (Ctrl-C, rete, firewall), lo stesso comando riprende da dove era.
File in data/dataset/: base.jsonl, scarti.jsonl, riformulazioni.jsonl.

Divisione (D32), decisa qui una volta per tutte:
  test_template     → template "solo_test": mai visti in training
  test_valori       → esempi con un deputato / cognome / provvedimento tenuto da parte (~15%)
  test_formulazione → ~8% degli altri esempi: template e valori noti, domanda nuova
  train             → tutto il resto (la validazione si ricava dopo, da qui)
"""
import argparse
import hashlib
import json
import os
import random
import sys
import time
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quorum import template  # noqa: E402
from quorum.cache import esegui_con_cache  # noqa: E402
from quorum.insegnante import LimiteSpesaSuperato, spesa_totale  # noqa: E402
from quorum.riformula import riformula_blocco  # noqa: E402
from quorum.sparql import B, D, G, R, X, Y, ErroreSparql, Troncato  # noqa: E402

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARTELLA = os.path.join(RADICE, "data", "dataset")
BASE, SCARTI, RIF = (os.path.join(CARTELLA, f) for f in ("base.jsonl", "scarti.jsonl", "riformulazioni.jsonl"))

PER_TEMPLATE = 70        # domande distinte per template (alcuni template ne ammettono meno)
PER_TEMPLATE_TEST = 30   # template solo test: servono solo per il livello 1, e sono spesso i più pesanti
TENTATIVI = 300          # istanziazioni massime per template
MAX_STESSA_DOMANDA = 8   # stessa frase, date "oggi" diverse: al massimo 8 volte
QUOTA_VALORI = 15        # % di entità tenute da parte per test_valori
QUOTA_FORMULAZIONE = 8   # % per test_formulazione
K = 3                    # riformulazioni per domanda
BLOCCO = 10
INSEGNANTI = {           # id pari → glm53, dispari → large4 (D31)
    0: ("glm53", "zai-glm-5-3", 0.8, "low"),
    1: ("large4", "mistral-large-4", 0.8, "low"),
}


def _h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16) % 100


def entita(es):
    """Le entità "nominate" di un esempio: sono quelle che si possono tenere da parte."""
    t = template.carica(es["template"])
    out = []
    for nome, spec in t["segnaposto"].items():
        v = es["valori"][nome]
        if spec["tipo"] == "deputato":
            out.append("dep:" + v["uri"])
        elif spec["tipo"] == "cognome":
            out.append("cog:" + v["testo"].lower())
        elif spec["tipo"] == "provvedimento":
            out.append("atto:" + v["uri"])
    return out


def divisione(es, t):
    if t["solo_test"]:
        return "test_template"
    if any(_h(e) < QUOTA_VALORI for e in entita(es)):
        return "test_valori"
    if _h("f:" + es["domanda"] + es["oggi"]) < QUOTA_FORMULAZIONE:
        return "test_formulazione"
    return "train"


def _leggi(p):
    """Legge un .jsonl ignorando righe troncate (es. Ctrl-C a metà scrittura)."""
    if not os.path.exists(p):
        return []
    out = []
    for r in open(p, encoding="utf-8"):
        try:
            out.append(json.loads(r))
        except ValueError:
            pass
    return out


def _scrivi(p, rec):
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def fase_base(seed, solo=None):
    os.makedirs(CARTELLA, exist_ok=True)
    gia = _leggi(BASE)
    fatti = Counter(e["template"] for e in gia)
    tentati = Counter(e["template"] for e in _leggi(SCARTI))
    prossimo_id = max((e["id"] for e in gia), default=0) + 1
    ids = solo or template.tutti()
    t0_tot = time.time()
    for n_t, tid in enumerate(ids, 1):
        t = template.carica(tid)
        quota = PER_TEMPLATE_TEST if t["solo_test"] else PER_TEMPLATE
        if fatti[tid] >= quota or fatti[tid] + tentati[tid] >= TENTATIVI:
            continue
        rng = random.Random(f"{seed}:{tid}")
        visti = {(e["domanda"], e["sparql"]) for e in gia if e["template"] == tid}
        frasi = Counter(e["domanda"] for e in gia if e["template"] == tid)
        print(f"\n{B}[{n_t}/{len(ids)}] {tid} — {t['titolo']}{X}  ({fatti[tid]} già fatti)")
        ok, scartati, nuove_q = fatti[tid], 0, 0
        for prova in range(TENTATIVI):
            if ok >= quota:
                break
            es = template.istanzia(t, rng)  # stesso seed → stessa sequenza: ripresa coerente
            chiave = (es["domanda"], es["sparql"])
            if chiave in visti or frasi[es["domanda"]] >= MAX_STESSA_DOMANDA:
                continue
            visti.add(chiave)
            try:
                col, righe, da_cache = esegui_con_cache(es["sparql"], timeout=t["timeout"])
            except (ErroreSparql, Troncato) as e:
                motivo = f"errore: {str(e)[:200]}"
                righe, da_cache, col = None, False, []
            else:
                motivo = None if (righe or t["vuoto_ammesso"]) else "vuoto"
            if not da_cache:
                nuove_q += 1
                time.sleep(1.0)  # gentilezza verso il server (D22)
            if motivo:
                scartati += 1
                _scrivi(SCARTI, {"template": tid, "domanda": es["domanda"], "oggi": es["oggi"], "motivo": motivo})
                if motivo.startswith("errore") and ("403" in motivo or "Forbidden" in motivo):
                    print(f"{R}Il firewall della Camera ci sta bloccando: mi fermo. Riprova tra un po'.{X}")
                    return
                continue
            es.update(id=prossimo_id, divisione=divisione(es, t), colonne=col, n_righe=len(righe))
            prossimo_id += 1
            frasi[es["domanda"]] += 1
            ok += 1
            _scrivi(BASE, es)
            print(f"\r  {G}{ok:3}{X} validi  {Y}{scartati:3}{X} scartati  {D}{nuove_q} query nuove, "
                  f"{(time.time() - t0_tot) / 60:5.1f} min{X}", end="", flush=True)
        print()
    stato()


def _base_in_corso():
    import subprocess
    return bool(subprocess.run(["pgrep", "-f", "genera_dataset.py base"], capture_output=True).stdout.strip())


def fase_riformula(segui=False):
    """Con segui=True ricomincia ogni 2 minuti finché la fase base è in esecuzione, poi un ultimo giro."""
    falliti = Counter()
    while True:
        in_corso = segui and _base_in_corso()
        if _giro_riformula(falliti) == "stop":
            break
        if not in_corso:
            break
        print(f"{D}  la fase base è ancora in corso: ricontrollo tra 2 minuti…{X}", flush=True)
        time.sleep(120)
    stato()


def _giro_riformula(falliti):
    base = _leggi(BASE)
    fatti = {r["id"] for r in _leggi(RIF)}
    for parita, (breve, modello, temp, eff) in INSEGNANTI.items():
        coda = [e for e in base if e["id"] % 2 == parita and e["id"] not in fatti and falliti[e["id"]] < 3]
        print(f"\n{B}{breve}{X} ({modello}): {len(coda)} domande, {(len(coda) + BLOCCO - 1) // BLOCCO} blocchi")
        for i in range(0, len(coda), BLOCCO):
            blocco = coda[i:i + BLOCCO]
            t0, s0 = time.time(), spesa_totale()
            try:
                ris, grezzo = riformula_blocco(modello, [(e["id"], e["domanda"]) for e in blocco], k=K,
                                               temperatura=temp, ragionamento=eff, scopo=f"dataset_{breve}")
            except LimiteSpesaSuperato as ex:
                print(f"{R}STOP: {ex}{X}")
                return "stop"
            except RuntimeError as ex:
                print(f"{R}  blocco fallito: {str(ex)[:120]}{X}")
                for e in blocco:
                    falliti[e["id"]] += 1
                continue
            for e in blocco:
                if e["id"] in ris:
                    _scrivi(RIF, {"id": e["id"], "insegnante": breve, "riformulazioni": ris[e["id"]]})
            mancanti = [e["id"] for e in blocco if e["id"] not in ris]
            for m in mancanti:
                falliti[m] += 1  # dopo 3 tentativi una domanda si lascia senza riformulazioni
            print(f"  {i // BLOCCO + 1:3}/{(len(coda) + BLOCCO - 1) // BLOCCO}  {len(blocco) - len(mancanti)}/{len(blocco)} ok"
                  f"  {time.time() - t0:5.1f} s  {spesa_totale() - s0:.4f} €  totale {spesa_totale():.2f} €"
                  + (f"  {Y}mancano {mancanti}{X}" if mancanti else ""), flush=True)


def stato():
    base, rif, scarti = _leggi(BASE), _leggi(RIF), _leggi(SCARTI)
    print(f"\n{B}Domande base: {len(base)}{X}  (scartate {len(scarti)}: "
          + ", ".join(f"{k} {v}" for k, v in Counter(s["motivo"].split(":")[0] for s in scarti).items()) + ")")
    for d, n in sorted(Counter(e["divisione"] for e in base).items()):
        print(f"  {d:18} {n:5}")
    pochi = sorted((n, t) for t, n in Counter(e["template"] for e in base).items() if n < 20)
    if pochi:
        print(f"{Y}  template con meno di 20 domande:{X} " + ", ".join(f"{t} ({n})" for n, t in pochi))
    print(f"Riformulate: {len(rif)}/{len(base)}  "
          + "  ".join(f"{k} {v}" for k, v in Counter(r["insegnante"] for r in rif).items()))
    print(f"Spesa API registrata: {spesa_totale():.2f} €")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("fase", choices=["base", "riformula", "stato"])
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--template", nargs="+", help="solo questi template (per prove)")
    ap.add_argument("--segui", action="store_true", help="riformula: continua finché la fase base è in corso")
    a = ap.parse_args()
    {"base": lambda: fase_base(a.seed, a.template), "riformula": lambda: fase_riformula(a.segui), "stato": stato}[a.fase]()
