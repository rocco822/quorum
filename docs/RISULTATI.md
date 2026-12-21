# Risultati

Ministral 3 8B, con e senza fine-tuning LoRA, su 1.042 domande di test. Le tabelle sono scritte da
`python scripts/risultati.py` a partire dai file in `eval/`: non vanno modificate a mano.

## In breve

![Accuratezza sui tre livelli di test](grafici/livelli.png)

<!-- tabella:livelli -->
| cosa cambia rispetto al training | 8B + LoRA | 8B senza fine-tuning, 3 esempi |
| --- | --- | --- |
| tipi di domanda mai visti | **3,9% (11/279)** | 0,0% (0/279) |
| deputati e provvedimenti mai visti | **97,4% (228/234)** | 1,3% (3/234) |
| domande nuove su tipi noti | **98,9% (274/277)** | 1,4% (4/277) |
<!-- fine -->

- **Sui tipi di domanda visti in training il LoRA sbaglia circa due domande su cento**, anche quando il
  deputato, il provvedimento o la formulazione sono nuovi. Senza fine-tuning lo stesso modello, con 3 esempi
  nel prompt, non ci riesce quasi mai.
- **Sui tipi di domanda mai visti il LoRA non generalizza.** Delle 11 risposte giuste, le 6 di T72 lo sono per
  caso: la query usa la data di oggi invece di quella chiesta, e il gruppo era lo stesso nelle due date.
  Restano 5 risposte davvero corrette su 279.

Il modello ha imparato bene 65 tipi di domanda, non come si scrive una query in generale.

## Cosa succede sui tipi mai visti

<!-- tabella:mai_visti -->
| tipo | domanda | giuste | struttura copiata da un tipo di training | proprietà inesistenti | non eseguibili |
| --- | --- | --- | --- | --- | --- |
| T13 | Laureati e non laureati alla Camera | 0/24 | – | 4 | 12 |
| T19 | Come ha votato un deputato su un provvedimento | 0/67 | 1 da T60 | 36 | 1 |
| T27 | Eletti con una lista e ora in un altro gruppo | 0/37 | 25 da T26, 1 da T82 | 2 | 5 |
| T32 | Chi ha votato diversamente dal proprio gruppo su un provvedimento | 0/15 | 11 da T17 | 1 | 1 |
| T48 | Percentuale di donne in un gruppo | 0/30 | 3 da T05 | 2 | 6 |
| T66 | Su quali provvedimenti ha presentato emendamenti un deputato | 0/17 | 12 da T68 | 3 | – |
| T72 | In quale gruppo era un deputato a una certa data | 6/30 | – | 2 | – |
| T73 | Il deputato con più interrogazioni in un periodo | 5/30 | – | 11 | – |
| T75 | Presenza alle votazioni dei deputati che sono nel governo | 0/29 | 14 da T25, 5 da T65 | – | 14 |
|  | **totale** | **11/279** | **72** | **61** | **39** |
<!-- fine -->

Le ultime tre colonne contano le risposte sbagliate e possono sovrapporsi. "Struttura copiata" vuol dire che
la query è identica a una di training, a parte i valori e i nomi delle variabili. "Proprietà inesistenti":
proprietà OCD assenti dallo schema (`esplorazione/01_schema/`) e da tutte le query gold.

L'errore più insidioso è rispondere a una domanda vicina, già vista. A *"chi eletto lega non più nel gruppo"* (T27,
4 deputati) il modello risponde con la query di T26, "quali deputati hanno cambiato gruppo": 121 righe,
di tutti i gruppi, senza guardare la lista di elezione. La query gira e il risultato sembra plausibile: chi
non conosce i dati non se ne accorge.

T29, il decimo tipo di solo test, non è in tabella: alla copia locale mancano i dati per verificarlo.

## Gli errori sui tipi noti

<!-- tabella:sbagliate_note -->
| tipo | domanda | cosa è andato storto |
| --- | --- | --- |
| T22 | Chi è il promotore del provvedimento segretario? | nessun risultato |
| T23 | chi dibattito decreto-legge votazione quante volte | nessun risultato |
| T23 | Chi ha preso la parola in Aula sul decreto-legge votazione? | nessun risultato |
| T42 | Sai dove è arrivato il testo affinatori? | nessun risultato |
| T58 | ci sono deputati russo e chi sono | risultato diverso |
| T68 | A quali dibattiti ha partecipato Vinicio Giuseppe Guido Peluffo? | nessun risultato |
| T02 | risoluzioni votazioni 2022 quante | risultato diverso |
| T25 | Qual è la percentuale di votazioni a cui ha partecipato l'onorevole Giuseppe Luciano Calogero Provenzano nella legislatura attuale? | query non eseguibile |
| T42 | che fine ha fatto appartenuti | nessun risultato |
<!-- fine -->

## Come si conta

Una risposta è giusta se la query generata dà **le stesse righe** della query gold, eseguita sugli stessi
dati (D18). Nelle tabelle sopra ci sono solo le domande in cui questo confronto vuol dire qualcosa:

1. **la gold è verificata**: sulla copia locale dà lo stesso risultato che aveva dato l'endpoint della Camera
   (`data/dataset/gold_endpoint.jsonl`). Fa eccezione T75, dove a sbagliare è l'endpoint (D35);
2. **la gold non è vuota**: ha almeno una riga, e non di soli zeri. Se la risposta giusta è "niente", anche una
   query senza senso che non trova niente risulta esatta.

Il secondo punto cambia la classifica. Contando tutto, sui tipi mai visti il modello senza fine-tuning
sembrerebbe migliore del LoRA, solo perché le sue query restituiscono più spesso zero righe:

<!-- tabella:conteggi -->
| test | tutte: LoRA | tutte: baseline | gold vuota: LoRA | gold vuota: baseline | gold non verificata |
| --- | --- | --- | --- | --- | --- |
| `test_template` | 8,8% (33/374) | 17,6% (66/374) | 24,3% (17/70) | 70,0% (49/70) | 25 |
| `test_valori` | 98,2% (334/340) | 17,6% (60/340) | 100,0% (62/62) | 61,3% (38/62) | 44 |
| `test_formulazione` | 99,1% (325/328) | 10,4% (34/328) | 100,0% (33/33) | 72,7% (24/33) | 18 |
<!-- fine -->

## Scelta del checkpoint

![Accuratezza sulla validazione](grafici/curva_apprendimento.png)

Il checkpoint finale (passo 3.250) è stato scelto sulla validazione, mai sul test. La validazione però contiene
solo tipi di domanda visti in training: il suo 99% non dice niente sulla generalizzazione. La loss è in
[`grafici/loss.png`](grafici/loss.png), i dettagli del training in D33.

## Limiti

- Le domande di test nascono dagli stessi template e dagli stessi insegnanti del training: 97–99% misura
  domande sintetiche, non quelle di utenti veri. Il test con domande scritte da persone (D7) non è ancora stato fatto.
- Il modello non sa dire che una domanda non ha risposta (D9): su 7 domande impossibili, come "Quanto guadagna un
  deputato?", ha sempre scritto una query.
- Le 279 domande sui tipi mai visti vengono da 9 tipi soltanto: il 3,9% dice "quasi zero", non è una stima precisa.
- Il confronto è con 3 esempi fissi nel prompt. Un modello senza fine-tuning che riceve gli esempi più simili
  alla domanda (D34) potrebbe andare molto meglio, ed è il prossimo confronto da fare.
- I risultati della validazione vengono dall'endpoint, quelli dei test dalla copia locale.
