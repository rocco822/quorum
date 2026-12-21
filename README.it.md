# quorum

*[English version](README.md)*

Domande in italiano → query SPARQL sui dati aperti della **Camera dei deputati**
(endpoint [dati.camera.it](https://dati.camera.it/sparql), ontologia OCD, XIX legislatura).

Un modello piccolo e locale, **Ministral 3 8B** con fine-tuning **LoRA** in MLX su un Mac,
impara a scrivere le query a partire da un dataset sintetico verificato sull'endpoint vero.
La misura è l'**accuratezza in esecuzione**: la query generata deve restituire gli stessi
risultati della query gold. È un proof of concept: mostra cosa il fine-tuning insegna e cosa no.

## Provalo

`scripts/chiedi.py` prende una domanda in italiano, scrive la query, la esegue e stampa il risultato. Un'esecuzione vera:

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

Senza domanda lo script continua a chiederne, così il modello si carica una volta sola. Per ogni query servono 10-30
secondi.

Servono il modello base e i [pesi dell'adapter](https://huggingface.co/roccopan/quorum-ministral-3-8b-lora)
([Installazione](#installazione)), e la [copia locale](copia_locale/README.md) dei dati, da avviare con
`python copia_locale/virtuoso.py avvia`. Senza la copia si vede comunque la query, ma non il risultato.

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
  (75 tipi di domanda)   (valori veri dai dati)        (restano solo quelle che funzionano)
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
| 5. scelta del checkpoint, sulla validazione | `bash scripts/curva.sh` |
| 6. valutazione sui test | `python scripts/valuta_modello.py --nome lora_8b_test --adapter adapters/lora_8b`<br>`python scripts/valuta_modello.py --nome baseline_8b_3shot --shot 3` |
| 7. tabelle e grafici | `python scripts/risultati.py && python scripts/grafici.py` |

I passi 1 e 2 riprendono da dove si erano fermati. `python scripts/genera_dataset.py stato`
mostra a che punto sono. I passi 5 e 6 eseguono le query sulla [copia locale](copia_locale/README.md)
dei dati, perché l'endpoint della Camera è sospeso; quando riapre, `--motore endpoint` usa quello.

## Rifare l'esperimento

`scripts/riproduci.py` rifà un passo e lo confronta con i risultati in git, senza modificarli:

| cosa | comando | tempo | cosa serve |
|---|---|---|---|
| tabelle e grafici | `python scripts/riproduci.py numeri` | secondi | solo la repo |
| esecuzione delle query | `python scripts/riproduci.py valutazione` | ~2 minuti | [copia locale](copia_locale/README.md) dei dati |
| generazione delle query | `python scripts/riproduci.py generazione` (`-n 2` per un campione) | ~10 ore | modello e adapter |

Nella repo ci sono il dataset, le query generate e i risultati domanda per domanda. I pesi dell'adapter sono su
[Hugging Face](https://huggingface.co/roccopan/quorum-ministral-3-8b-lora) (il passo 4 li riaddestra, ma non è detto che
vengano identici). La copia dei dati è troppo grande per la repo, e per farla servono anche due file di voti scaricati
prima della sospensione: finché l'endpoint non riapre, da zero si possono rifare solo la prima e la terza riga.

## Struttura

| cartella | contenuto |
|---|---|
| `quorum/` | libreria: esecuzione delle query (endpoint o copia locale), template e segnaposto, insegnanti (API), prompt, valutazione |
| `templates/` | i 75 template di domanda (frasi + query gold con segnaposto) |
| `scripts/` | i passi della pipeline, dalla generazione del dataset a tabelle e grafici |
| `copia_locale/` | i dati della Camera in un Virtuoso locale |
| `strumenti/` | utilità: analisi degli errori, query SPARQL da terminale, download del modello |
| `configs/` | `lora_8b.yaml` (training), `alias_gruppi.yaml` (nomi d'uso dei gruppi), `prezzi.yaml` (prezzi API, €) |
| `data/` | `dataset/` (domande, query gold e risposte dell'endpoint); `mlx/` e `test/` si ricavano con il passo 3 |
| `docs/` | `RISULTATI.md`, `DECISIONI.md` (tutte le scelte, numerate), `TIPI_DOMANDA.md`, `DIFFICOLTA.md` |
| `esplorazione/` | il lavoro preliminare: schema dei dati, prima prova LoRA, scelta degli insegnanti |
| `eval/` | query generate e risultati, domanda per domanda (`*_locale`: eseguite sulla copia locale) |
| `adapters/` | [scheda](adapters/lora_8b/README.md) e impostazioni dell'adapter; i pesi sono su [Hugging Face](https://huggingface.co/roccopan/quorum-ministral-3-8b-lora) |

## Installazione

Serve un Mac con Apple Silicon; per il training 48 GB di memoria.

```
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # e inserire MISTRAL_API_KEY (serve solo per il passo 2)
brew install aria2
strumenti/scarica_modello.sh         # Ministral 3 8B (18 GB) in ~/local/modelli
hf download roccopan/quorum-ministral-3-8b-lora adapters.safetensors --local-dir adapters/lora_8b
```

## Licenza

Codice: [Apache 2.0](LICENSE). Dati in `data/`, `eval/` ed `esplorazione/*/risultati/`: della Camera dei deputati,
[CC BY-SA 4.0](LICENSE-DATA.md).
