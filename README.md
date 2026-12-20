# quorum

Italian questions → SPARQL queries over the open data of the **Italian Chamber of Deputies**
(endpoint [dati.camera.it](https://dati.camera.it/sparql), OCD ontology, 19th legislature).

*[Versione italiana](README.it.md)*

A small local model, **Ministral 3 8B** fine-tuned with **LoRA** in MLX on a Mac, learns to
write the queries from a synthetic dataset that is verified against the live endpoint.
The metric is **execution accuracy**: the generated query must return the same results
as the gold query.

```
Q:  Quanti deputati ha Fratelli d'Italia?          ("How many deputies does Fratelli d'Italia have?")
A:  SELECT (COUNT(DISTINCT ?dep) AS ?deputati) WHERE { ?dep a ocd:deputato ; ocd:aderisce ?ad ... }
```

## Results

![Accuracy on the three test levels: LoRA and the model without fine-tuning](docs/grafici/levels.png)

<!-- tabella:levels -->
| what differs from training | 8B + LoRA | 8B without fine-tuning, 3-shot |
| --- | --- | --- |
| unseen question types | **3.9% (11/279)** | 0.0% (0/279) |
| unseen deputies and bills | **97.4% (228/234)** | 1.3% (3/234) |
| new questions of known types | **98.9% (274/277)** | 1.4% (4/277) |
<!-- fine -->

After fine-tuning, the model is almost always right on the 65 question types it was trained on, even with
unseen deputies, bills and phrasings. **It does not generalize to unseen question types**: about one error in
four is a copy of a training query that answers a different question, and about as many use properties that do not
exist in the data.

These are the 790 questions (out of 1,042) whose gold query returns a non-empty result that matches the one the
public endpoint gave. When the right answer is empty, a wrong query that finds nothing also counts as correct.
Error analysis, counting rules and limits are in [`docs/RISULTATI.md`](docs/RISULTATI.md) (in Italian).

## How it works

```
templates/T*.yaml ──► seed questions + gold queries ──► run on the endpoint ──► discards
  (75 question types)   (real values from the data)       (keep only queries that work)
          │
          ▼
  paraphrases (GLM 5.3 + Mistral Large 4, 50/50) ──► filter: names, dates, numbers preserved?
          │
          ▼
  train / valid (mlx-lm)  +  three-level test set ──► LoRA on Ministral 8B ──► evaluation
```

- **Templates, not free generation.** Each of the 75 question types is a hand-written
  template: a few Italian phrasings plus a gold SPARQL query with placeholders (deputy,
  parliamentary group, bill, time period…). Placeholders are filled with real values pulled
  from the data, and every gold query is executed on the endpoint: queries that fail or
  return nothing are discarded.
- **Paraphrases from two teacher models.** GLM 5.3 and Mistral Large 4 each rewrite half of
  the questions, three times, in different registers (including "typed in a hurry").
  An automatic check drops paraphrases that lose information, e.g. a surname, a number,
  or "last year" turned into a specific year. The two teachers were picked in a blind
  comparison against Mistral Small 4 (see `esplorazione/08_scelta_insegnanti/`).
- **Relative dates.** The system prompt contains a random "today" date, so the model learns
  to resolve "this year", "last month" or "currently" against it.

**Three test levels**, 1,042 questions in all, measured separately (D32 in `docs/DECISIONI.md`):

| level | what it measures |
|---|---|
| `test_template` | question types never seen in training (10 test-only templates) |
| `test_valori` | unseen deputies, surnames and bills |
| `test_formulazione` | new questions about known types and values |

All phrasings of one seed question stay on the same side of the train/test split, so a
test question is never just a reworded training example.

## Pipeline

From the repo root, with `source .venv/bin/activate`:

| step | command |
|---|---|
| 0. check a template | `python scripts/prova_template.py T05 -n 3` |
| 1. seed questions and gold queries | `python scripts/genera_dataset.py base` |
| 2. paraphrases (Mistral API) | `python scripts/genera_dataset.py riformula` |
| 3. mlx-lm files and test sets | `python scripts/costruisci_dataset.py` |
| 4. LoRA training (~10 hours) | `python scripts/addestra.py --config configs/lora_8b.yaml` |
| 5. checkpoint choice, on the validation set | `bash strumenti/curva.sh` |
| 6. evaluation on the test sets | `python scripts/valuta_modello.py --nome lora_8b_test --adapter adapters/lora_8b`<br>`python scripts/valuta_modello.py --nome baseline_8b_3shot --shot 3` |
| 7. tables and charts | `python strumenti/risultati.py && python strumenti/grafici.py` |

Steps 1 and 2 resume where they stopped. `python scripts/genera_dataset.py stato` shows progress.
Steps 5 and 6 run the queries on the local copy of the data (see below) or, with `--motore endpoint`, on dati.camera.it.

## Reproducing the experiment

`scripts/riproduci.py` redoes a step and compares the outcome with the one in git, without changing it:

| what | command | time | needs |
|---|---|---|---|
| tables and charts | `python scripts/riproduci.py numeri` | seconds | this repo only |
| query execution | `python scripts/riproduci.py valutazione` | ~2 minutes | local copy of the data |
| query generation | `python scripts/riproduci.py generazione` | ~10 hours | model and adapter |
| a sample of the generation | `python scripts/riproduci.py generazione -n 2` | minutes | model and adapter |

The repo contains the dataset, the generated queries, the outcome of every question and the results the public endpoint
gave for the gold queries. Library versions and model revision are pinned; `data/impronte.sha256` has the hashes of
model, adapter, dumps and local copy. Training uses a fixed seed, but we have not checked that it gives the same
weights again.

**Not published yet:** the adapter (178 MB) and the local-copy files (420 MB). Without the former you have to retrain;
without the latter you have to rebuild the copy, or use `--motore endpoint`.

### Local copy of the data

The Chamber's endpoint is suspended and due to reopen by 25 January 2027. The local copy uses the same engine,
Virtuoso, and only listens on your own machine (D35):

```
brew install virtuoso
python strumenti/scarica_dump.py                      # RDF dumps from dati.camera.it, ~105 MB
python strumenti/virtuoso.py prepara VOTES_FOLDER     # writes the files to load
python strumenti/virtuoso.py avvia                    # start
python strumenti/virtuoso.py carica                   # load 48 million triples, ~1 minute
python strumenti/verifica_copia.py                    # gold queries: 910 of 1,023 match the endpoint
```

`VOTES_FOLDER` holds `votazioni.csv` and `voti_deputati.csv`, the individual votes that are not in the dumps. The dumps
change over time, so today's may give a slightly different copy. `python strumenti/virtuoso.py ferma` stops it.

## Layout

The code, comments and docs are in Italian, like the task itself.

| folder | contents |
|---|---|
| `quorum/` | library: SPARQL endpoint and cache, local copy, templates and placeholders, teacher models (API), prompt, evaluation |
| `templates/` | the 75 question templates (phrasings + gold query with placeholders) |
| `scripts/` | the pipeline steps |
| `strumenti/` | utilities: local copy of the data, tables and charts, error analysis, SPARQL from the terminal, model download |
| `configs/` | `lora_8b.yaml` (training), `alias_gruppi.yaml` (group nicknames), `prezzi.yaml` (API prices, €) |
| `data/` | `dataset/` (generated, with the endpoint's results), `mlx/` and `test/` (derived from `dataset/`) |
| `docs/` | `RISULTATI.md` (results), `DECISIONI.md` (every design decision, numbered), `TIPI_DOMANDA.md` (question types), `DIFFICOLTA.md` (data pitfalls) |
| `esplorazione/` | preliminary work: data schema, first LoRA smoke test, choice of teacher models |
| `eval/` | generated queries and results of every evaluation (`*_locale`: run on the local copy) |
| `adapters/` | LoRA weights (not in git) |

## Setup

You need a Mac with Apple Silicon, and 48 GB of memory for training.

```
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # add MISTRAL_API_KEY (only needed for step 2)
brew install aria2
strumenti/scarica_modello.sh         # Ministral 3 8B (18 GB) into ~/local/modelli
```
