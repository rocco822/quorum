# Difficoltà note

Le cose difficili che abbiamo scoperto nei dati e nel compito. Ognuna è una
**ipotesi da verificare dopo il training**: il modello ci cade o no?
Per ciascuna, nel test ci devono essere domande che la mettono alla prova
(colonna "come la testiamo"), così nell'analisi degli errori possiamo dire
*quali* difficoltà il fine-tuning ha risolto e quali no.

Stato: ⏳ da verificare · ✅ risolta · ❌ ancora un problema

## Dati

| # | Difficoltà | Esempio | Come la testiamo | Stato |
|---|---|---|---|---|
| F1 | Triple duplicate: senza DISTINCT/STR() i risultati raddoppiano | gruppi XIX: 20 righe invece di 10; votazioni XIX: 42.028 contate senza DISTINCT, 21.002 vere | domande che restituiscono elenchi di nomi | ⏳ |
| F2 | Date come stringhe "AAAAMMGG" | "nel 2025" → `STRSTARTS(STR(?d), "2025")` | anni, mesi, giorni, intervalli | ⏳ |
| F3 | Numeri come stringhe | ordinare per contrari richiede `xsd:integer()` | classifiche ("le 5 votazioni con più...") | ⏳ |
| F4 | Nomi in MAIUSCOLO | "Schlein" vs `SCHLEIN` | nomi scritti in modi diversi | ⏳ |
| F5 | Nomi composti | "Pier Ferdinando Casini": nome = 2 parole | nomi e cognomi composti | ⏳ (fallita nella prova LoRA) |
| F6 | URI del deputato diverso per legislatura | `d302103_18` vs `d302103_19` | domande su più legislature | ⏳ |
| F7 | Sigle dei gruppi ≠ nomi d'uso | "PD" → `PD-IDP` | gruppi chiamati in modi diversi | ⏳ (fallita nella prova LoRA) |
| F8 | Componenti del Misto con sigle `M-...` | "il gruppo Misto" = MISTO + M-* | domande sul gruppo Misto | ⏳ |
| F9 | Appartenenza ai gruppi tramite nodi anonimi (`ocd:aderisce`) | 57 deputati hanno cambiato gruppo | "chi ha cambiato gruppo", composizione attuale | ⏳ |
| F10 | Titoli con codici HTML: 82% degli atti, 31% con accenti codificati | `sanit&agrave;`, `l&rsquo;autonomia` | ricerche per parola chiave con accenti/apostrofi | ⏳ |
| F11 | Titolo di studio e professione in testo libero, misti | "Laurea in ingegneria; Dirigente..." | domande su laureati/professioni (regola D13) | ⏳ |
| F12 | Votazioni segrete: 52 nella XIX; il voto individuale esiste ma vale solo **"Ha votato"**, senza direzione | "come ha votato X sul voto segreto Y" | deve rispondere NON_RISPONDIBILE (sa *che* ha votato, non *come*) | ⏳ |
| F13 | Non tutte le votazioni finali sono collegate all'atto: 328 su 418 | voto finale senza `rif_attoCamera` | domande sul voto finale di un atto preciso | ⏳ |
| F14 | I decreti-legge non hanno una "natura" propria | sono `disegno_legge_ordinario` con titolo "Conversione in legge del decreto-legge..." | domande su "decreti" | ⏳ |
| F15 | "Non ha votato" mescola tre casi | non ha partecipato / in missione / presidente di turno (in `dc:description`) | assenti vs in missione | ⏳ |
| F16 | Il collegio dipende dal sistema elettorale | 148 uninominale, 265 proporzionale, 4 suppletive | collegio di eletti col proporzionale | ⏳ |
| F17 | Lista di elezione ≠ gruppo attuale | eletto con una lista, ora in un altro gruppo | "eletti con X ora in Y" | ⏳ |
| F18 | Errori nei dati | carica con inizio 10/06/2025 e fine 24/09/2024 | — (da segnalare nel README) | — |
| F19 | I membri del governo puntano a una `persona`, non a un deputato | `p300639` ↔ `d300639_19`: si collegano solo tramite il numero | ministri che sono deputati | ⏳ |
| F20 | `ocd:seduta` mescola Aula e commissioni (2.307 "sedute" nel 2025) | Aula = `ocd:rif_assemblea` | "quante sedute" | ⏳ |
| F21 | Lo stato dell'iter è uno storico, non un valore unico | ogni atto ha "Da assegnare", poi "Assegnato"... | "a che punto è la legge X" | ⏳ |
| F22 | Doppia codifica HTML nelle descrizioni | `D&amp;#39;ORSO` = D'ORSO | firmatari con apostrofo | ⏳ |
| F23 | Firmatari di emendamenti e interrogazioni in testo libero | "GIANASSI FEDERICO (PD)", "BARZOTTI VALENTINA (MOVIMENTO 5 STELLE)" | "chi ha presentato l'emendamento" | ⏳ |
| F24 | Gli atti del governo non hanno un deputato come primo firmatario | 367 atti | "chi ha presentato il decreto X" | ⏳ |
| F25 | Due tipi di record per la stessa cosa con proprietà diverse | assegnazioni: `dc:date` (collegate agli atti) vs `ocd:dataAssegnazione` (altre) | "a quale commissione è assegnato X" | ⏳ |
| F26 | Proprietà presenti in una sola delle due copie dei dati | `dc:type` del relatore: DISTINCT dà una riga piena e una vuota | relatori, serve GROUP BY + MAX | ⏳ |
| F27 | Gli eletti nei collegi uninominali non hanno la lista (`ocd:lista` solo nel proporzionale) | 148 eletti senza lista | "con quale lista è stato eletto X" | ⏳ |
| F28 | Errori silenziosi di Virtuoso: una query non valida può restituire 0 righe invece di un errore | `(STR(?lista) AS ?lista)` | il controllo "risultato vuoto" del test li trova | — |
| F29 | Errori silenziosi di Virtuoso con `FILTER NOT EXISTS` / `UNION` che usano variabili legate fuori: il risultato è sbagliato senza errori | T70 contava 400 deputati "alla prima legislatura" su 400 | test con numeri di controllo (vedi T29: 164 già nella XVIII) | — |

## Prestazioni (query che vanno in timeout)

| # | Difficoltà | Esempio | Stato |
|---|---|---|---|
| P1 | Le query globali (tutte le classi, tutte le legislature) vanno in timeout | conteggio di tutte le classi: HTTP 504 | ⏳ |
| P2 | Sui voti individuali (60 M) una query **senza un'entità selettiva** (tutti i deputati, tutti i gruppi) va in timeout anche su un giorno | `esplorazione/04_verifiche_domande/9_*.rq` | ✅ capita: vedi D21 |
| P3 | Il confronto tra date funziona solo con `STR()`: `STR(?d) >= "20250301"` ✅, `?d >= "20250301"` restituisce 0 righe (senza errori!) | `esplorazione/05_date_veloci/1a_*.rq` | ✅ capita |
| P4 | Catene lunghe (atto → dibattito → discussione → intervento → deputato): veloci se si parte dall'elemento più selettivo | interventi sulla legge di bilancio | ⏳ |
| P5 | Un gruppo su un mese risponde in 7 s; un gruppo su un **anno** viene **bloccato dal firewall** del sito ("Request Rejected") | `esplorazione/05_date_veloci/5_*.rq` | ❗ aperta: limite pratico |
| P6 | Il firewall può bloccare anche per troppe richieste ravvicinate: la generazione del dataset deve andare piano e con cache | — | ⏳ |

## Compito

| # | Difficoltà | Come la testiamo | Stato |
|---|---|---|---|
| T1 | Identificare il provvedimento dalla descrizione dell'utente ("il decreto flussi"). Con la ricerca "ingenua" il generatore sceglie parole **uniche** nel titolo, che spesso sono poco naturali («heimlich», «ospitano», «filobus»): una persona userebbe le parole del tema, che però compaiono in molti titoli | parole chiave vs RAG (D12) | ⏳ |
| T2 | Domande relative al tempo ("quest'anno", "il mese scorso") | date di riferimento diverse nel prompt (D8) | ⏳ |
| T3 | Domande ambigue con interpretazione di default ("il gruppo più contrario") | D15: numero + percentuale | ⏳ |
| T4 | Riconoscere le domande a cui non si può rispondere (Senato, voti segreti, dati assenti) | D9 | ⏳ |
| T5 | Il modello impara la forma ma non i contenuti (visto nella prova LoRA con 16 esempi) | livelli di test 1–3 (D7) | ⏳ |
