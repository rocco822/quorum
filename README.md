# quorum

Italian questions → SPARQL queries over the open data of the **Italian Chamber of Deputies**
(endpoint [dati.camera.it](https://dati.camera.it/sparql), OCD ontology, 19th legislature).

*[Versione italiana](README.it.md)*

A small local model, **Ministral 3 8B** fine-tuned with **LoRA** in MLX on a Mac, learns to
write the queries from a synthetic dataset that is verified against the live endpoint.
The metric is **execution accuracy**: the generated query must return the same results
as the gold query. This is a proof of concept: it shows what fine-tuning teaches and what it does not.

## Try it

`scripts/chiedi.py` takes a question in Italian, writes the query, runs it and prints the result. A real run, asking
"How many deputies does Fratelli d'Italia have?":

```
$ python scripts/chiedi.py "Quanti deputati ha Fratelli d'Italia?"
Attenzione: il modello è affidabile solo sui 65 tipi di domanda visti in training.

SELECT (COUNT(DISTINCT ?dep) AS ?deputati) WHERE {
?dep a ocd:deputato ;
ocd:rif_leg <http://dati.camera.it/ocd/legislatura.rdf/repubblica_19> ;
ocd:aderisce ?ad ;
ocd:rif_mandatoCamera ?m .
?ad ocd:rif_gruppoParlamentare ?g ; ocd:startDate ?inizio .
?g <http://purl.org/dc/terms/alternative> "FDI" .
?m ocd:startDate ?inizio_mandato .
OPTIONAL { ?ad ocd:endDate ?fine }
OPTIONAL { ?m ocd:endDate ?fine_mandato }
FILTER(STR(?inizio) <= "20261221" && (!BOUND(?fine) || STR(?fine) > "20261221"))
FILTER(STR(?inizio_mandato) <= "20261221" && (!BOUND(?fine_mandato) || STR(?fine_mandato) > "20261221"))
}
(generata in 20.8 s)

   deputati
   ────────
   116
```

The first line warns that the model is only reliable on the 65 question types seen in training. Without a question, the
script keeps asking for one, so the model loads only once. A query takes 10–30 seconds.

It needs the base model and the [adapter weights](https://huggingface.co/roccopan/quorum-ministral-3-8b-lora)
([Setup](#setup)), and the [local copy](copia_locale/README.md) of the data, started with `python copia_locale/virtuoso.py avvia`.
Without the copy you still see the query, but not the result.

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
| 5. checkpoint choice, on the validation set | `bash scripts/curva.sh` |
| 6. evaluation on the test sets | `python scripts/valuta_modello.py --nome lora_8b_test --adapter adapters/lora_8b`<br>`python scripts/valuta_modello.py --nome baseline_8b_3shot --shot 3` |
| 7. tables and charts | `python scripts/risultati.py && python scripts/grafici.py` |

Steps 1 and 2 resume where they stopped. `python scripts/genera_dataset.py stato` shows progress.
Steps 5 and 6 run the queries on a [local copy](copia_locale/README.md) of the data, because the Chamber's endpoint is
suspended; once it reopens, `--motore endpoint` uses it.

## Reproducing the experiment

`scripts/riproduci.py` redoes a step and compares the outcome with the one in git, without changing it:

| what | command | time | needs |
|---|---|---|---|
| tables and charts | `python scripts/riproduci.py numeri` | seconds | this repo only |
| query execution | `python scripts/riproduci.py valutazione` | ~2 minutes | [local copy](copia_locale/README.md) of the data |
| query generation | `python scripts/riproduci.py generazione` (`-n 2` for a sample) | ~10 hours | model and adapter |

The repo contains the dataset, the generated queries and the outcome of every question. The adapter weights are on
[Hugging Face](https://huggingface.co/roccopan/quorum-ministral-3-8b-lora) (step 4 trains them again, though they may
not come out identical). The copy of the data is too large to include, and it also needs two files of votes downloaded
before the suspension, so until the endpoint reopens only the first and third rows can be redone from scratch.

## Layout

The code, comments and docs are in Italian, like the task itself.

| folder | contents |
|---|---|
| `quorum/` | library: query execution (endpoint or local copy), templates and placeholders, teacher models (API), prompt, evaluation |
| `templates/` | the 75 question templates (phrasings + gold query with placeholders) |
| `scripts/` | the pipeline steps, from dataset generation to tables and charts |
| `copia_locale/` | the Chamber's data in a local Virtuoso |
| `strumenti/` | utilities: error analysis, SPARQL from the terminal, model download |
| `configs/` | `lora_8b.yaml` (training), `alias_gruppi.yaml` (group nicknames), `prezzi.yaml` (API prices, €) |
| `data/` | `dataset/` (questions, gold queries and the endpoint's answers); step 3 derives `mlx/` and `test/` |
| `docs/` | `RISULTATI.md` (results), `DECISIONI.md` (every design decision, numbered), `TIPI_DOMANDA.md` (question types), `DIFFICOLTA.md` (data pitfalls) |
| `esplorazione/` | preliminary work: data schema, first LoRA smoke test, choice of teacher models |
| `eval/` | generated queries and results, question by question (`*_locale`: run on the local copy) |
| `adapters/` | [adapter card](adapters/lora_8b/README.md) and settings; the weights are on [Hugging Face](https://huggingface.co/roccopan/quorum-ministral-3-8b-lora) |

## Setup

You need a Mac with Apple Silicon, and 48 GB of memory for training.

```
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # add MISTRAL_API_KEY (only needed for step 2)
brew install aria2
strumenti/scarica_modello.sh         # Ministral 3 8B (18 GB) into ~/local/modelli
hf download roccopan/quorum-ministral-3-8b-lora adapters.safetensors --local-dir adapters/lora_8b
```

## License

Code: [Apache 2.0](LICENSE). Data in `data/`, `eval/` and `esplorazione/*/risultati/`: from the Italian Chamber of Deputies,
[CC BY-SA 4.0](LICENSE-DATA.md).
