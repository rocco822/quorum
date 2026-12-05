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

> Status (December 2026): dataset being generated. Baseline, training and evaluation to do.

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

**Three test levels**, measured separately (D32 in `docs/DECISIONI.md`):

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
| 4. baseline / evaluation | `python scripts/valuta_modello.py --nome baseline_8b_3shot --shot 3` |
| 5. LoRA training | *to do* |

Steps 1 and 2 resume where they stopped. `python scripts/genera_dataset.py stato` shows progress.

## Layout

The code, comments and docs are in Italian, like the task itself.

| folder | contents |
|---|---|
| `quorum/` | library: SPARQL endpoint and cache, templates and placeholders, teacher models (API), prompt, evaluation |
| `templates/` | the 75 question templates (phrasings + gold query with placeholders) |
| `scripts/` | the pipeline steps |
| `strumenti/` | utilities: SPARQL from the terminal, model download, API models and spending, removing a template from the dataset |
| `configs/` | `lora_8b.yaml` (training), `alias_gruppi.yaml` (group nicknames), `prezzi.yaml` (API prices, €) |
| `data/` | `dataset/` (generated), `mlx/` and `test/` (derived from `dataset/`) |
| `docs/` | `DECISIONI.md` (every design decision, numbered), `TIPI_DOMANDA.md` (question types), `DIFFICOLTA.md` (data pitfalls) |
| `esplorazione/` | preliminary work: data schema, first LoRA smoke test, choice of teacher models |
| `eval/` | evaluation results |
| `adapters/` | LoRA weights (not in git) |

## Setup

```
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # add MISTRAL_API_KEY (only needed for step 2)
strumenti/scarica_modello.sh         # Ministral 3 8B / 3B into ~/local/modelli
```
