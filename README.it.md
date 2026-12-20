# quorum

*[English version](README.md)*

Domande in italiano → query SPARQL sui dati aperti della **Camera dei deputati**
(endpoint [dati.camera.it](https://dati.camera.it/sparql), ontologia OCD, XIX legislatura).

Un modello piccolo e locale, **Ministral 3 8B** con fine-tuning **LoRA** in MLX su un Mac,
impara a scrivere le query a partire da un dataset sintetico verificato sull'endpoint vero.
La misura è l'**accuratezza in esecuzione**: la query generata deve restituire gli stessi
risultati della query gold.

## Risultati

![Accuratezza sui tre livelli di test: LoRA e modello senza fine-tuning](docs/grafici/livelli.png)

<!-- tabella:livelli -->
| cosa cambia rispetto al training | 8B + LoRA | 8B senza fine-tuning, 3 esempi |
| --- | --- | --- |
| tipi di domanda mai visti | **3,9% (11/279)** | 0,0% (0/279) |
| deputati e provvedimenti mai visti | **97,4% (228/234)** | 1,3% (3/234) |
| domande nuove su tipi noti | **98,9% (274/277)** | 1,4% (4/277) |
<!-- fine -->

Dopo il fine-tuning il modello risponde quasi sempre giusto ai 65 tipi di domanda visti in training, anche con
deputati, provvedimenti e formulazioni nuovi. **Non generalizza però ai tipi di domanda mai visti**: circa un
errore su quattro è la copia di una query di training che risponde a un'altra domanda, altrettanti usano proprietà
che nei dati non esistono.

Errori, modo di contare e limiti sono in [`docs/RISULTATI.md`](docs/RISULTATI.md).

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

**I tre livelli di test** (D32 in `docs/DECISIONI.md`), 1.042 domande in tutto:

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
| 4. training LoRA (~10 ore) | `python scripts/addestra.py --config configs/lora_8b.yaml` |
| 5. scelta del checkpoint, sulla validazione | `bash strumenti/curva.sh` |
| 6. valutazione sui test | `python scripts/valuta_modello.py --nome lora_8b_test --adapter adapters/lora_8b`<br>`python scripts/valuta_modello.py --nome baseline_8b_3shot --shot 3` |
| 7. tabelle e grafici | `python strumenti/risultati.py && python strumenti/grafici.py` |

I passi 1 e 2 riprendono da dove si erano fermati. `python scripts/genera_dataset.py stato`
mostra a che punto sono. I passi 5 e 6 eseguono le query sulla copia locale dei dati (vedi sotto) o, con
`--motore endpoint`, su dati.camera.it.

## Rifare l'esperimento

`scripts/riproduci.py` rifà i passi e confronta il risultato con quello in git, senza modificarlo:

| cosa | comando | tempo | cosa serve |
|---|---|---|---|
| tabelle e grafici | `python scripts/riproduci.py numeri` | secondi | solo la repo |
| esecuzione delle query | `python scripts/riproduci.py valutazione` | ~2 minuti | copia locale dei dati |
| generazione delle query | `python scripts/riproduci.py generazione` | ~10 ore | modello e adapter |
| un campione della generazione | `python scripts/riproduci.py generazione -n 2` | minuti | modello e adapter |

Nella repo ci sono il dataset, le query generate, i risultati domanda per domanda e quelli che l'endpoint aveva dato
alle query gold. Versioni delle librerie e revisione del modello sono fissate; `data/impronte.sha256` ha gli hash
di modello, adapter, dump e copia locale. Il training ha un seed fisso, ma non abbiamo verificato che ridia
gli stessi pesi.

**Non ancora pubblicati:** l'adapter (178 MB) e i file della copia locale (420 MB). Senza il primo bisogna rifare il
training; senza i secondi bisogna ricostruire la copia, oppure usare `--motore endpoint`.

### Copia locale dei dati

L'endpoint della Camera è sospeso, con riapertura annunciata entro il 25 gennaio 2027. La copia usa lo stesso motore,
Virtuoso, e ascolta solo su questo computer (D35):

```
brew install virtuoso
python strumenti/scarica_dump.py                      # dump RDF da dati.camera.it, ~105 MB
python strumenti/virtuoso.py prepara CARTELLA_VOTI    # scrive i file da caricare
python strumenti/virtuoso.py avvia
python strumenti/virtuoso.py carica                   # 48 milioni di triple, ~1 minuto
python strumenti/verifica_copia.py                    # query gold: uguali all'endpoint 910 su 1.023
```

`CARTELLA_VOTI` contiene `votazioni.csv` e `voti_deputati.csv`, con i voti individuali che nei dump non ci sono. I dump
cambiano nel tempo: quelli di oggi possono dare una copia un po' diversa. `python strumenti/virtuoso.py ferma` la spegne.

## Struttura

| cartella | contenuto |
|---|---|
| `quorum/` | libreria: endpoint SPARQL e cache, copia locale, template e segnaposto, insegnanti (API), prompt, valutazione |
| `templates/` | i 75 template di domanda (frasi + query gold con segnaposto) |
| `scripts/` | i passi della pipeline |
| `strumenti/` | utilità: copia locale dei dati, tabelle e grafici, analisi degli errori, query SPARQL da terminale, download dei modelli |
| `configs/` | `lora_8b.yaml` (training), `alias_gruppi.yaml` (nomi d'uso dei gruppi), `prezzi.yaml` (prezzi API, €) |
| `data/` | `dataset/` (generato, con i risultati dell'endpoint), `mlx/` e `test/` (derivati da `dataset/`) |
| `docs/` | `RISULTATI.md`, `DECISIONI.md` (tutte le scelte, numerate), `TIPI_DOMANDA.md`, `DIFFICOLTA.md` |
| `esplorazione/` | il lavoro preliminare: schema dei dati, prima prova LoRA, scelta degli insegnanti |
| `eval/` | query generate e risultati di ogni valutazione (`*_locale`: eseguite sulla copia locale) |
| `adapters/` | pesi LoRA (fuori da git) |

## Installazione

Serve un Mac con Apple Silicon; per il training 48 GB di memoria.

```
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # e inserire MISTRAL_API_KEY (serve solo per il passo 2)
brew install aria2
strumenti/scarica_modello.sh         # Ministral 3 8B (18 GB) in ~/local/modelli
```
