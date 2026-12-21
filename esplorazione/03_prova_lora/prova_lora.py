"""Prova del LoRA su Ministral 3 3B (fase 0, "smoke test").

NON è un esperimento: 16 esempi di training sono troppo pochi per imparare
davvero. Serve solo a verificare che tutta la catena funzioni:
caricamento del modello -> LoRA -> training -> generazione -> esecuzione SPARQL.

Passi:
  1. verifica che le 20 query gold in coppie.json funzionino
  2. carica il modello
  3. genera una risposta PRIMA del training
  4. aggiunge gli adapter LoRA e conta i parametri addestrabili
  5. training (vedi la loss scendere)
  6. genera DOPO il training ed esegue le query generate

Uso:
    python esplorazione/03_prova_lora/prova_lora.py
    python esplorazione/03_prova_lora/prova_lora.py --iters 100 --rank 32
"""
import argparse
import json
import os
import random
import re
import sys
import time

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
from mlx.utils import tree_flatten
from mlx_lm import generate, load
from mlx_lm.tuner.datasets import CacheDataset, ChatDataset
from mlx_lm.tuner.trainer import TrainingArgs, train
from mlx_lm.tuner.utils import linear_to_lora_layers

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(QUI)))  # radice della repo
from quorum.sparql import ErroreSparql, Troncato, esegui  # noqa: E402

MODELLO = os.path.expanduser("~/local/modelli/Ministral-3-3B-Instruct-2512-bf16")
COPPIE = os.path.join(QUI, "coppie.json")
ADAPTER = os.path.join(QUI, "adapter")

# domande tenute FUORI dal training: servono a vedere se il modello generalizza
INDICI_TEST = [2, 12, 15, 19]

SYSTEM = (
    "Traduci la domanda dell'utente in una query SPARQL per l'endpoint della Camera dei "
    "deputati (dati.camera.it, ontologia OCD). I prefissi ocd:, dc:, foaf:, rdf:, rdfs: e "
    "xsd: sono già dichiarati. Rispondi solo con la query, senza spiegazioni."
)

B, D, G, Y, R, X = "\033[1m", "\033[2m", "\033[32m", "\033[33m", "\033[31m", "\033[0m"


def titolo(n, testo):
    print(f"\n{B}{'═' * 78}\n[{n}/6] {testo}{X}")


def messaggi(domanda, risposta=None):
    m = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": domanda}]
    if risposta is not None:
        m.append({"role": "assistant", "content": risposta})
    return m


def pulisci(testo):
    """Toglie eventuali ``` e spazi attorno alla query generata."""
    testo = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", testo.strip())
    return testo.strip()


def come_insieme(righe):
    return {tuple(r) for r in righe}


def genera(model, tok, domanda, max_tokens=400):
    prompt = tok.apply_chat_template(messaggi(domanda), add_generation_prompt=True)
    return pulisci(generate(model, tok, prompt=prompt, max_tokens=max_tokens, verbose=False))


def confronta(query_generata, query_gold):
    """Esegue entrambe e confronta i risultati come insiemi (la metrica del progetto)."""
    try:
        _, attese = esegui(query_gold)
    except (ErroreSparql, Troncato) as e:
        return f"{R}gold fallita: {e}{X}"
    try:
        _, ottenute = esegui(query_generata, timeout=60)
    except (ErroreSparql, Troncato) as e:
        return f"{R}✗ la query generata non si esegue: {str(e)[:120]}{X}"
    if come_insieme(ottenute) == come_insieme(attese):
        return f"{G}✓ stesso risultato della query gold{X}"
    return f"{Y}✗ si esegue ma il risultato è diverso ({len(ottenute)} righe contro {len(attese)}){X}"


def mostra_generazioni(model, tok, coppie, indici, etichetta):
    for i in indici:
        c = coppie[i]
        dove = "fuori dal training" if i in INDICI_TEST else "vista nel training"
        print(f"\n{B}D:{X} {c['domanda']}  {D}({dove}){X}")
        t0 = time.time()
        q = genera(model, tok, c["domanda"])
        print(f"{D}--- {etichetta} ({time.time() - t0:.1f}s) ---{X}")
        print(q)
        print("→ " + confronta(q, c["sparql"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--iters", type=int, default=60)
    ap.add_argument("--rank", type=int, default=16)
    # in MLX "scale" è il fattore alpha/r della formula W + (alpha/r)·BA.
    # alpha=32 come in LoRA Without Regret → con rank 16, scale = 2.
    # (con scale=10, cioè alpha=160, la loss esplode al passo 15: provalo!)
    ap.add_argument("--scale", type=float, default=None, help="default: 32/rank")
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--batch", type=int, default=4)
    ap.add_argument("--salta-verifica", action="store_true")
    a = ap.parse_args()
    if a.scale is None:
        a.scale = 32 / a.rank

    coppie = json.load(open(COPPIE, encoding="utf-8"))
    train_idx = [i for i in range(len(coppie)) if i not in INDICI_TEST]

    # 1 ─ verifica delle query gold
    titolo(1, f"Verifico le {len(coppie)} query gold su dati.camera.it")
    if a.salta_verifica:
        print("   (saltata)")
    else:
        for i, c in enumerate(coppie):
            try:
                _, righe = esegui(c["sparql"])
                anteprima = ", ".join("/".join(r) for r in righe[:2])[:50]
                print(f"   {G}✓{X} {i:2d} {c['domanda'][:55]:55s} {D}{len(righe)} righe: {anteprima}{X}")
            except (ErroreSparql, Troncato) as e:
                print(f"   {R}✗ {i:2d} {c['domanda'][:55]} → {e}{X}")

    # 2 ─ caricamento
    titolo(2, "Carico Ministral 3 3B (bf16)")
    t0 = time.time()
    model, tok = load(MODELLO, tokenizer_config={"fix_mistral_regex": True})
    n_tot = sum(v.size for _, v in tree_flatten(model.parameters()))
    print(f"   caricato in {time.time() - t0:.1f}s — {n_tot / 1e9:.2f} miliardi di parametri, "
          f"{len(model.layers)} layer")

    # 3 ─ prima del training
    titolo(3, "Generazione PRIMA del training")
    mostra_generazioni(model, tok, coppie, [0, 15], "modello base")

    # 4 ─ LoRA
    titolo(4, f"Aggiungo LoRA: rank {a.rank}, scale {a.scale}, su tutti gli strati lineari")
    model.freeze()
    linear_to_lora_layers(model, len(model.layers), {"rank": a.rank, "scale": a.scale, "dropout": 0.0})
    n_train = sum(v.size for _, v in tree_flatten(model.trainable_parameters()))
    print(f"   parametri totali:      {n_tot:>14,}")
    print(f"   parametri addestrabili:{n_train:>14,}  ({100 * n_train / n_tot:.2f}%)")
    print(f"   {D}cioè le matrici A e B: per ogni matrice d×k se ne aggiungono r·(d+k){X}")

    # 5 ─ training
    titolo(5, f"Training: {len(train_idx)} esempi, {a.iters} passi, batch {a.batch}, lr {a.lr}")
    print(f"   {D}mask_prompt=True: la loss si calcola solo sulla query, non sulla domanda{X}")
    dati_train = [{"messages": messaggi(coppie[i]["domanda"], coppie[i]["sparql"])} for i in train_idx]
    dati_val = [{"messages": messaggi(coppie[i]["domanda"], coppie[i]["sparql"])} for i in INDICI_TEST]
    random.seed(0)
    random.shuffle(dati_train)
    ds_train = CacheDataset(ChatDataset(dati_train, tok, mask_prompt=True))
    ds_val = CacheDataset(ChatDataset(dati_val, tok, mask_prompt=True))
    os.makedirs(ADAPTER, exist_ok=True)
    args = TrainingArgs(
        batch_size=a.batch, iters=a.iters, val_batches=-1,
        steps_per_report=5, steps_per_eval=20, steps_per_save=a.iters,
        adapter_file=os.path.join(ADAPTER, "adapters.safetensors"), max_seq_length=1024,
    )
    model.train()
    t0 = time.time()
    train(model, optim.Adam(learning_rate=a.lr), ds_train, ds_val, args=args)
    model.eval()
    picco = getattr(mx, "get_peak_memory", None) or mx.metal.get_peak_memory
    print(f"   {G}training finito in {time.time() - t0:.0f}s, memoria di picco {picco() / 1e9:.1f} GB{X}")

    # 6 ─ dopo il training
    titolo(6, "Generazione DOPO il training")
    mostra_generazioni(model, tok, coppie, [0] + INDICI_TEST, "modello + LoRA")
    print(f"\n{B}Prova finita.{X} Adapter salvato in esplorazione/03_prova_lora/adapter/ (escluso da git).")
    print(f"{D}Con così pochi dati è normale che le domande 'fuori dal training' vadano male:"
          f" serve il dataset vero della fase 3.{X}")


if __name__ == "__main__":
    main()
