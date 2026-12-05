# quorum

*[English version](README.md)*

Domande in italiano → query SPARQL sui dati aperti della **Camera dei deputati**
(endpoint [dati.camera.it](https://dati.camera.it/sparql), ontologia OCD, XIX legislatura).

Un modello piccolo e locale, **Ministral 3 8B** con fine-tuning **LoRA** in MLX su un Mac,
impara a scrivere le query a partire da un dataset sintetico verificato sull'endpoint vero.
La misura è l'**accuratezza in esecuzione**: la query generata deve restituire gli stessi
risultati della query gold.

> Stato (dicembre 2026): dataset in generazione. Baseline, training e valutazione da fare.

## Come funziona

```
templates/T*.yaml ──► domande base + query gold ──► esecuzione sull'endpoint ──► scarti
  (75 tipi di domanda)   (valori veri dai dati)        (tengo solo quelle che funzionano)
          │
          ▼
  riformulazioni (GLM 5.3 + Mistral Large 4, 50/50) ──► filtro: conservano nomi, date, numeri?
          │
          ▼
  train / valid (mlx-lm)  +  test su tre livelli ──► LoRA su Ministral 8B ──► valutazione
```

**I tre livelli di test** (D32 in `docs/DECISIONI.md`):

| livello | cosa misura |
|---|---|
| `test_template` | tipi di domanda mai visti in training (10 template solo test) |
| `test_valori` | deputati, cognomi e provvedimenti mai visti |
| `test_formulazione` | domande nuove su tipi e valori noti |

## Pipeline

Dalla radice della repo, con `source .venv/bin/activate`:

| passo | comando |
|---|---|
| 0. controllare un template | `python scripts/prova_template.py T05 -n 3` |
| 1. domande base e query gold | `python scripts/genera_dataset.py base` |
| 2. riformulazioni (API Mistral) | `python scripts/genera_dataset.py riformula` |
| 3. file per mlx-lm e test | `python scripts/costruisci_dataset.py` |
| 4. baseline / valutazione | `python scripts/valuta_modello.py --nome baseline_8b_3shot --shot 3` |
| 5. training LoRA | *da scrivere* |

I passi 1 e 2 riprendono da dove si erano fermati. `python scripts/genera_dataset.py stato`
mostra a che punto sono.

## Struttura

| cartella | contenuto |
|---|---|
| `quorum/` | libreria: endpoint SPARQL e cache, template e segnaposto, insegnanti (API), prompt, valutazione |
| `templates/` | i 75 template di domanda (frasi + query gold con segnaposto) |
| `scripts/` | i passi della pipeline |
| `strumenti/` | utilità: query SPARQL da terminale, download dei modelli, modelli e spesa API, rimozione di un template dal dataset |
| `configs/` | `lora_8b.yaml` (training), `alias_gruppi.yaml` (nomi d'uso dei gruppi), `prezzi.yaml` (prezzi API, €) |
| `data/` | `dataset/` (generato), `mlx/` e `test/` (derivati da `dataset/`) |
| `docs/` | `DECISIONI.md` (tutte le scelte, numerate), `TIPI_DOMANDA.md`, `DIFFICOLTA.md` |
| `esplorazione/` | il lavoro preliminare: schema dei dati, prima prova LoRA, scelta degli insegnanti |
| `eval/` | risultati delle valutazioni |
| `adapters/` | pesi LoRA (fuori da git) |

## Installazione

```
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # e inserire MISTRAL_API_KEY (serve solo per il passo 2)
strumenti/scarica_modello.sh         # Ministral 3 8B / 3B in ~/local/modelli
```
