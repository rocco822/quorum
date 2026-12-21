# Decisioni di progetto

Registro delle scelte fatte, con il motivo. Ogni voce: **cosa** è stato deciso,
**perché**, e cosa è stato scartato. Le voci superate restano, con il rimando a quella nuova.

---

## Modello e training

**D1 — Famiglia di modelli: Ministral 3 (dic. 2025), Instruct, bf16.**
Apache 2.0, conversione MLX disponibile, architettura supportata da `mlx_lm`.
Instruct (non Base, non Reasoning): serve una query, non un ragionamento lungo.
Scartati: Mistral Small 4 (119B MoE, ~60 GB anche in 4 bit, non entra in 48 GB).

**D2 — 3B per le prove, 8B come modello principale, 14B solo come piano B.**
Il 3B fa girare un esperimento in pochi minuti; l'8B è il compromesso qualità/costo.

**D3 — Training in bf16, non in 4 bit.**
Con 48 GB non serve comprimere il modello base; il 4 bit (QLoRA) peggiora un po'
la qualità. Il 4 bit può servire alla fine, per distribuire la demo,
misurando quanto si perde.

**D4 — LoRA su tutti gli strati lineari (attenzione + MLP), `scale = 32/r`.**
Da *LoRA Without Regret* (Thinking Machines, 2025): con dataset piccoli-medi LoRA
eguaglia il full fine-tuning se applicato a tutte le matrici. `scale` in MLX è α/r:
con α=160 la loss esplode (verificato nella prova), con α=32 scende liscia.

**D5 — Tokenizer caricato con `fix_mistral_regex=True`.**
I file del tokenizer di Mistral hanno una regex errata che spezza male il testo.

## Dataset

**D6 — Generazione ibrida: query da template fissi, domande riformulate da un
modello insegnante** (all'inizio Mistral Small 4; poi GLM 5.3 e Mistral Large 4, D31).
Le query vengono dai template, controllati (D30) e riempiti con valori veri del database;
l'insegnante varia solo l'italiano. Scartato per ora: far scrivere le query all'insegnante (Self-Instruct puro), perché una query può eseguirsi e dare il
risultato sbagliato senza che un filtro se ne accorga. Possibile esperimento futuro.

**D7 — Tre livelli di test, misurati separatamente.**
1. stessi template, valori nuovi;
2. stessi template, domande riformulate diversamente;
3. template mai visti in training (generalizzazione vera, stile Spider).
In più è previsto un test "umano", con domande scritte da persone: non ancora fatto.

**D8 — Domande relative al tempo: sì, con la data nel prompt.**
Il prompt di sistema contiene sempre la data ("Oggi è il 4 dicembre 2026"). In training la data
varia casualmente da esempio a esempio, così il modello impara a leggerla invece di
memorizzarne una. "L'ultima votazione" non richiede la data (ORDER BY DESC LIMIT 1).

**D9 — Domande impossibili: il modello lo dice, con un formato fisso.**
`NON_RISPONDIBILE: <motivo>` (es. dati del Senato, informazioni che non esistono).
Il formato fisso permette di misurare rifiuti giusti e rifiuti sbagliati.
*Non ancora realizzata: il prompt lo chiede, ma nel dataset non ci sono esempi e il modello non
l'ha imparato. Su 7 domande impossibili ha sempre scritto una query.*

**D10 — Dizionario degli alias** per gruppi e partiti ("PD", "Partito Democratico",
"dem" → `PD-IDP`), usato dall'insegnante nelle riformulazioni.

**D11 — Ambito iniziale: Camera dei deputati, XIX legislatura.**
Le votazioni del Senato sono su un altro endpoint (`dati.senato.it`) con un'altra
ontologia: estensione futura.

## Interpretazione delle domande

**D12 — Identificare un provvedimento: parole chiave ora, RAG dopo.**
Fase 1: il modello cerca per parole chiave nel titolo (`CONTAINS`).
Fase 2: un passaggio di ricerca prima del modello trova gli atti candidati e li
mette nel prompt (retrieval-augmented generation).

**D13 — Titolo di studio: tre categorie.**
- *laureato*: la descrizione contiene laurea, dottorato, PhD, oppure una professione
  che richiede la laurea (avvocato, ingegnere, medico, architetto, notaio, professore...);
- *non laureato*: contiene esplicitamente "diploma di" e nessun segnale di laurea;
- *non determinabile*: tutto il resto (es. "Imprenditore", "Parlamentare") e i deputati
  senza descrizione.
"Ingegnere" = laurea in ingegneria (uso informale, non l'abilitazione all'albo).

**D14 — "Chi ha promosso la votazione X" = chi ha firmato l'atto o l'emendamento votato.**
Le votazioni non hanno un promotore: ce l'hanno gli atti (`primo_firmatario`,
`altro_firmatario`) e gli emendamenti (firmatario nella descrizione).

**D15 — "Il gruppo più contrario": percentuale sui voti del gruppo, ma la query
restituisce sia il numero sia la percentuale**, ordinando per percentuale.
Così il confronto è equo tra gruppi grandi e piccoli, e chi legge vede entrambi i dati.

**D16 — "Incarico di un deputato" cerca in tre posti:** incarichi nel gruppo
(`ocd:incarico`), cariche negli organi/commissioni (`ocd:ufficioParlamentare`),
incarichi di governo (`ocd:membroGoverno`).

## Regole per scrivere le query gold

**D17 — Regola anti-doppioni** (molte triple sono caricate due volte):
- contare: `COUNT(DISTINCT ?x)`;
- restituire testi: `SELECT DISTINCT (STR(?x) AS ?y)` (su Virtuoso DISTINCT da solo
  non basta con i letterali);
- ordinare: DISTINCT in una sottoquery, `ORDER BY` fuori.

**D18 — Le query si confrontano come insiemi di righe**, eseguendo gold e generata
nello stesso momento (così i dati che cambiano nel tempo non rompono la valutazione).

**D19 — Sempre filtrare per legislatura**: le query globali vanno in timeout.

**D20 — Ricerca per parole chiave "ingenua" con REGEX sulla lettera accentata**
(`REGEX(?titolo, "sanit(à|&agrave;)", "i")`), finché non arriva il RAG (D12).
Scartato `REPLACE` annidato su tutti i codici HTML: query troppo lunghe per il modello.
Quando arriva il RAG si rifà il training e si confrontano le due versioni.

**D21 — Strategia per le query sui voti individuali (60 milioni di triple):**
1. partire sempre dall'entità più selettiva (un deputato: 0,8 s; un gruppo: pochi secondi);
2. per le domande aggregate usare i totali già presenti nella votazione
   (`ocd:favorevoli`, `ocd:presenti`...) invece di contare i voti individuali;
3. confrontare le date sempre con `STR()`: `STR(?d) >= "20250301"`;
4. limite pratico: gruppo × mese sì (7 s), gruppo × anno no (bloccato dal firewall).
   Le domande "gruppo in un anno" si rispondono con i totali (punto 2) o non si generano.

**D22 — Niente copia locale del database: si usa l'endpoint pubblico, con garbo.**
*Superata da D35 per la valutazione; resta valida per la generazione del dataset.*
Valutata e scartata una copia locale della XIX in un triple store (Oxigraph):
aumenta la complessità e sposta il focus del progetto dal modello all'infrastruttura,
e per la demo il limite dell'endpoint pubblico resterebbe comunque.
Al suo posto:
- cache su file dei risultati (ogni query si esegue una volta sola);
- pausa tra le richieste e generazione in sessioni brevi;
- i template "gruppo × periodo" si generano solo su un mese (T64): un anno intero viene
  bloccato dal firewall.
Conseguenza: la valutazione esegue gold e generata nello stesso momento (D18 resta valida).

**D23 — Legislature passate fuori ambito**, salvo le domande facili sull'anagrafica
(in quali legislature è stato deputato X, chi era già deputato, quante donne nella
legislatura N). Le votazioni di altre legislature → `NON_RISPONDIBILE`.

**D24 — 10 template di solo test** (livello 3 di D7), marcati 🧪 in TIPI_DOMANDA.md,
ciascuno composto da pezzi visti in training. L'undicesimo previsto, T79, è tra le estensioni future (D26).

**D25 — "La votazione su X" = il voto finale dell'atto X**, salvo che la domanda
indichi altro (emendamento, articolo, fiducia).

**D26 — I tipi pesanti (T30, T31, T33, T78, T79, T80) sono rimandati** a quando
ci sarà un accesso più stabile ai dati: sezione "Estensioni future" di TIPI_DOMANDA.md.

## Scrittura dei template

**D27 — Classifiche e massimi senza ambiguità.**
- "Il/la più ..." (una sola risposta): si calcola il massimo e si restituiscono TUTTI gli
  elementi che lo raggiungono (parità comprese), invece di `ORDER BY ... LIMIT 1`, che a
  parità sceglierebbe a caso (T46, T47, T73).
- "I primi N": `ORDER BY` con uno spareggio esplicito (URI o cognome), così il risultato
  è deterministico (T11, T74). In valutazione, per queste domande, andrà confrontato
  l'insieme dei valori del criterio, non necessariamente le identità a parità di valore.

**D28 — "Oggi" vale per tutte le domande (estensione di D8).** Anche le domande senza
periodo ("quanti deputati ha il M5S", "chi è il ministro della Giustizia") si riferiscono
alla data del prompt: composizioni, incarichi e mandati sono quelli in corso a quella data.

**D29 — Timeout per template.** Default 45 s. T32 (dissenso dal gruppo) ne dichiara 90:
calcola due volte i conteggi per gruppo. T76 (dissenso di un deputato in un periodo)
spostato tra le estensioni future: richiede il voto prevalente del gruppo su ogni votazione
del periodo, troppo pesante per l'endpoint pubblico.

**D30 — I template si validano con controlli incrociati tra loro**, oltre che con i
controlli automatici: es. donne + uomini in carica = 399 = somma dei gruppi (T08, T05);
subentrati 17 e usciti 18 con le stesse date (T82, T38); alla prima legislatura 205 +
già nella XVIII 164 ≤ 400 (T70, T29).

## Dataset

**D31 — Insegnanti: 50% GLM 5.3 e 50% Mistral Large 4.** Prova su 50 domande × 5
riformulazioni per modello (`esplorazione/08_scelta_insegnanti/prova_insegnanti.py`, `esplorazione/08_scelta_insegnanti/valuta_alla_cieca.py`):

| modello | errori di senso (controllo a mano) | voto alla cieca (20 domande) | costo / 10 domande | tempo / 10 domande |
|---|---|---|---|---|
| Mistral Small 4 | ~10/245 (4%) | 2,80 | 0,0007 $ | ~8 s |
| Mistral Large 4 | 0/250 | 3,35 | ~0,022 $ | ~40 s |
| GLM 5.3 | 0/250 | 3,35 | ~0,0056 $ | ~5 s |

Small 4 escluso: trasforma i riferimenti relativi ("lo scorso anno") in anni precisi,
cioè un fatto inventato, e perde parole chiave e numeri. Large 4 e GLM sono pari, anche
nel confronto domanda per domanda (9 vittorie a testa, 2 pareggi): si usano entrambi,
per avere due stili diversi e più varietà. Assegnazione: id pari a GLM, id dispari a Large 4.
Il ragionamento è al minimo (`reasoning_effort=low`; su Large 4 non si può spegnere).
Lezione di metodo: il voto alla cieca non vede gli errori che richiedono di conoscere la
query (es. «africano» → "legge africana" perde la parola cercata nel titolo); il controllo
automatico delle ancore non vede la naturalezza. Servono tutti e due.
Termini d'uso: GLM 5.3 ha una licenza aperta che non dice nulla sugli output. Nei termini
commerciali di Mistral (versione del 25/9/2026, letti il 21/12/2026) gli output sono di chi li genera, e il divieto
di usarli per addestrare modelli concorrenti riguarda solo le immagini. Large 4 è in anteprima,
quindi Mistral può usare i prompt per addestrare i suoi modelli: va bene, sono dati pubblici.

**D32 — Divisione del dataset, decisa al momento della generazione** (`scripts/genera_dataset.py`):
- `test_template`: i template solo test (livello 1 di valutazione: tipi di domanda mai visti);
- `test_valori`: esempi che contengono un deputato, un cognome o un provvedimento tenuto
  da parte, con hash dell'entità < 15% (livello 2: valori mai visti);
- `test_formulazione`: circa l'8% dei restanti (livello 3: domanda nuova su tipo e valori noti);
- `train`: il resto; la validazione si ricava da qui.
L'assegnazione dipende da un hash, non da un seed: è stabile anche se si rigenera.
Ogni query gold viene eseguita sull'endpoint, e le domande che danno errore o risultato
vuoto (salvo `vuoto_ammesso`) finiscono in `scarti.jsonl`. Fino a 70 domande per template,
al massimo 8 con la stessa frase (date "oggi" diverse), 3 riformulazioni per domanda.

## Training

**D33 — Training LoRA di Ministral 3 8B: configurazione e cosa è successo** (`configs/lora_8b.yaml`,
log completo in `eval/lora_8b/training_log.txt`, grafico in `docs/grafici/loss.png`).
- LoRA su **tutti i 34 strati** e su tutti i lineari (q, k, v, o, gate, up, down), rank 16,
  α = 32 (`scale: 2`): 44,6 M parametri addestrabili, 0,525% del modello. I default di mlx-lm
  (16 strati, `scale: 20`, lr 1e-5) non vanno bene qui: con `scale: 20` la loss esplodeva già sul 3B.
- `mask_prompt: true`: la loss conta solo i token della query (in media 186 su 311 per esempio).
- Adam, lr 1e-4, 50 passi di warmup, poi coseno fino a 1e-5; batch 4; **3.250 passi ≈ 1,06 epoche**
  su 12.281 esempi. Circa 10,7 s a passo, ~70 token/s: **9 ore e 38 minuti** (02:19 → 11:57).
- **`grad_checkpoint` è necessario.** Senza, le attivazioni di 34 strati × batch 4 × ~760 token
  si aggiungono ai 17 GB dei pesi e si superano i 48 GB ("Insufficient Memory" al passo 6).
  Con il checkpoint: ~20 GB in tutto.
- **Tokenizer.** `mlx_lm.lora` da terminale carica il tokenizer di Ministral senza
  `fix_mistral_regex=True`, mentre la valutazione lo carica corretto: training e valutazione
  avrebbero tokenizzato lo stesso testo in modo diverso. `scripts/addestra.py` chiama mlx-lm
  con il tokenizer corretto.
- **Alimentazione.** Con l'alimentatore da 61 W il Mac consumava più di quanto riceveva
  (batteria in scarica a ~0,7-1 A): sarebbe arrivata a zero prima della fine. Con quello
  da 96 W nessun problema. Per training lunghi serve un alimentatore da almeno ~70 W.
- **Loss.** Validazione: 1,44 → 0,054 (passo 250) → 0,035 (500), poi piatta tra 0,031 e 0,037
  fino alla fine, senza risalite (nessun overfitting), con la train loss allo stesso livello.
  Sui template visti la loss si satura in ~500 passi (~2.000 esempi); se i passi successivi
  servono lo dice l'accuratezza in esecuzione dei checkpoint (`scripts/curva.sh`), non la loss.
- Il checkpoint si sceglie con l'accuratezza in esecuzione sulla **validazione**
  (`data/test/valid_esecuzione.jsonl`, 173 domande), mai sul test.

## Valutazione

**D35 — Copia locale dei dati in Virtuoso, per la valutazione** (`copia_locale/`). Nel dicembre 2026 l'endpoint della Camera è
stato sospeso per manutenzione (riapertura annunciata entro il 25 gennaio 2027), con i dataset già pronti e
le query ancora da valutare. Gold e generate si eseguono tutte e due sulla copia, mai una qui e una là.
- **Fonti.** I dump RDF della XIX su dati.camera.it; i voti individuali, che nei dump non ci sono, da un CSV
  scaricato dall'endpoint prima della sospensione; le adesioni ai gruppi, che nei dump sono citate ma non descritte, ricostruite in
  `data/adesioni_xix.csv` dai risultati di T26 e dai voti.
- **Motore.** Virtuoso, lo stesso dell'endpoint. Provato prima Oxigraph: su 1.023 query gold distinte 160
  andavano in timeout e altre davano risultati diversi per differenze tra i motori (divisione tra interi, ambito dei FILTER).
- **Controllo.** Ogni query gold è confrontata con il risultato che aveva dato l'endpoint: 955 domande su 1.042
  sono verificate, e solo quelle entrano nei risultati. Le altre 87 dipendono quasi tutte da dati che mancano (deputati
  delle legislature precedenti, motivo dell'assenza, relatori delle leggi) o registrati in modo diverso.
- **Difetto di Virtuoso 7.2.17.** `SELECT (STR(?d) AS ?g) ... GROUP BY ?d`, con `STR(?d)` anche in un FILTER, dà
  lo stesso valore a tutti i gruppi. `quorum/locale.py` riscrive l'espressione con `MIN(...)`, che non cambia il
  significato. Ogni tanto (poche query su mille) una fallisce per un timeout casuale: viene ritentata.
- **T75, dove sbaglia l'endpoint.** In `COUNT(DISTINCT ?x)` conta anche il valore vuoto: 1 presenza in più a chi ha
  almeno un'assenza. La copia coincide con i voti nel CSV su tutte le 741 righe, quindi T75 vale come verificata.

**D36 — Nei risultati contano solo le gold verificate e non vuote.** Se la gold non ha righe (o ha solo zeri), una
query sbagliata che non trova niente risulta esatta. Contando anche quei casi, sui template mai visti il modello
senza fine-tuning avrebbe il 17,6% e il LoRA l'8,8%; senza, 0% e 3,9%. Il conteggio completo resta in
`docs/RISULTATI.md`.

## Estensioni future

**D34 — RAG e validatore: dopo il fine-tuning, come versioni successive.** Spunto: Emonet et al.,
*LLM-based SPARQL Query Generation from Natural Language over Federated Knowledge Graphs*
(ISWC 2024, arXiv 2410.06062). Senza fine-tuning, recuperano esempi domanda/query e lo schema
(ShEx dalle descrizioni VoID) e validano la query contro lo schema, rimandando gli errori al modello.
Con gpt-4o funziona (34/39), con Llama 3.1 8B no (3/39): è proprio lo spazio di questo progetto,
un modello piccolo e locale. Da provare dopo:
1. **Baseline "8B + RAG di esempi"**: i k esempi di training più simili alla domanda (BM25 o
   embedding) al posto dei 3 fissi. Risponde a "il fine-tuning serve, o bastava recuperare gli esempi?".
2. **Validatore**: proprietà e classi OCD esistenti, query eseguibile; se no, si rimanda l'errore
   al modello e si riprova. Utile soprattutto sui template mai visti.
3. **RAG sulle entità**: trovare il provvedimento giusto quando l'utente non usa la parola
   esatta del titolo (SQLite FTS5, `html.unescape` sui titoli: è la fase 2 di D12 e D20).
