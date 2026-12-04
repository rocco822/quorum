# Tipi di domanda — bozza da rivedere

Ogni tipo diventerà un **template**: una query gold scritta a mano con dei segnaposto
`{così}`, riempiti con valori veri presi dal database, e domande riformulate
dall'insegnante (D6). Ambito: Camera, XIX legislatura (D11).

Legenda colonne
- **Dati**: ✅ percorso nei dati già verificato · 🔍 da verificare prima di scrivere la gold
- **Rif.**: difficoltà (`F`/`P`/`T` in DIFFICOLTA.md) e decisioni (`D` in DECISIONI.md) coinvolte
- **⏱**: ammette varianti relative al tempo ("quest'anno", "il mese scorso", D8)
- **🧪**: template di **solo test** (livello 3 di D7: mai visto in training, composto da pezzi visti)

Avanzamento template (`templates/`): **livello 1 completo (20/20)**, **livello 2 completo (22/22)**, **livello 3 completo (19/19)**, **livello 4 completo (12/12)**, **livello 5 completo (1/1)**. T76 spostato tra le estensioni future (richiede il voto prevalente del gruppo su ogni votazione: troppo pesante per l'endpoint); aggiunto T82 al livello 1 (21).

Totale: **75 tipi attivi** + 6 in "Estensioni future" + **10 casi NON_RISPONDIBILE**. Template di solo test: 11.

---

## Livello 1 — un'entità, un filtro

| ID | Schema della domanda | Esempio | Interpretazione / dati | Dati | Rif. | ⏱ | 🧪 |
|---|---|---|---|---|---|---|---|
| T01 | Quante votazioni ci sono state {periodo}? | "Quante votazioni a marzo 2025?" | `ocd:votazione` + `dc:date` | ✅ | F1 F2 | ⏱ | |
| T02 | Quanti/e {tipo di votazione} sono stati votati {periodo}? | "Quanti emendamenti nel 2024?" | `dc:type` (Emendamento, Ordine del Giorno, Mozione, Finale atto Camera...) | ✅ | F2 | ⏱ | |
| T03 | Quante votazioni {segrete \| di fiducia \| respinte} {periodo}? | "Quante fiducie ha chiesto il governo?" | `ocd:votazioneSegreta`, `ocd:richiestaFiducia`, `ocd:approvato 0` | ✅ | F2 | ⏱ | |
| T04 | Quali sono i gruppi parlamentari? | | sigla + nome, `dcterms:alternative` | ✅ | F1 | | |
| T05 | Quanti deputati ha il gruppo {gruppo}? | "Quanti deputati ha la Lega?" | composizione **attuale**: adesione e mandato senza data di fine | ✅ | F7 F8 F9 | | |
| T06 | Che lavoro fa / che studi ha fatto {deputato}? | "Che lavoro fa Schlein?" | `dc:description` (testo libero) | ✅ | F4 F5 F11 | | |
| T07 | In quali legislature è stato deputato {deputato}? | "Casini da quando è alla Camera?" | stesso ID persona in più URI | ✅ | F5 F6 | | |
| T08 | Quante deputate donne / uomini ci sono? | | `foaf:gender` | ✅ | | | |
| T09 | In che collegio è stato eletto {deputato}? | | mandato → elezione → `dcterms:spatial`; uninominale o plurinominale | ✅ | F16 | | |
| T34 | Quante sedute ci sono state {periodo}? | "Quante sedute a gennaio?" | `ocd:seduta`; solo Aula con `ocd:rif_assemblea` (le sedute di commissione sono mescolate) | ✅ | F2 | ⏱ | |
| T35 | Quante votazioni ci sono state nella seduta del {giorno}? | | `dc:date` = giorno (uguaglianza: veloce, D21) | ✅ | F2 | ⏱ | |
| T36 | Quanti deputati ci sono stati in tutto nella legislatura? | "Perché i deputati sono più di 400?" | 417 mandati: subentri inclusi | ✅ | F1 | | |
| T37 | Quando è entrato alla Camera {deputato}? | | `ocd:startDate` del mandato, `ocd:convalida` | ✅ | F2 | | |
| T38 | Quali deputati hanno lasciato la Camera e perché? | | mandato con `ocd:endDate` + `ocd:motivoTermine` | ✅ | | | |
| T39 | Quali deputati sono stati eletti nel collegio / nella circoscrizione {luogo}? | "Chi è stato eletto in Liguria?" | `dcterms:spatial` (collegio), `dc:coverage` (circoscrizione) | ✅ | F16 | | |
| T40 | Quando è nato il gruppo {gruppo}? / Quali gruppi sono nati durante la legislatura? | "Quando è nata Italia Viva-Casa Riformista?" | `ocd:startDate` del gruppo (IV-CR: 20/11/2023) | ✅ | F2 | | |
| T41 | Chi è il presidente / il tesoriere del gruppo {gruppo}? | "Chi guida i deputati del PD?" | `ocd:incarico` con `ocd:ruolo`, incarico in corso | ✅ | F7 | | |
| T42 | Qual è lo stato dell'iter di {provvedimento}? | "A che punto è la legge sul fine vita?" | `ocd:rif_statoIter`: è uno **storico** di stati, quello attuale è il più recente | ✅ | T1 F10 | | |
| T43 | Chi è il relatore di {provvedimento}? | | `ocd:rif_relatore` → `ocd:rif_deputato`; `dc:type` maggioranza/minoranza | ✅ | T1 | | |
| T82 | Quali deputati sono subentrati durante la legislatura? | | mandato iniziato dopo il 13/10/2022 (complementare a T38) | ✅ | F2 | | |
| T44 | A quale commissione è stato assegnato {provvedimento}? | | `ocd:rif_assegnazione` → `ocd:rif_organo`, `ocd:dataAssegnazione` | ✅ | T1 | | |

## Livello 2 — aggregazioni, classifiche, testo

| ID | Schema della domanda | Esempio | Interpretazione / dati | Dati | Rif. | ⏱ | 🧪 |
|---|---|---|---|---|---|---|---|
| T10 | Quanti deputati sono presenti mediamente alle votazioni {periodo}? | | media di `ocd:presenti` (totali della votazione, D21) | ✅ | F3 | ⏱ | |
| T11 | Quali sono le {N} votazioni con più contrari / col margine più stretto {periodo}? | | `xsd:integer()`, sottoquery + ORDER BY | ✅ | F1 F3 | ⏱ | |
| T12 | Quali deputati sono laureati in {materia} / sono {professione}? | "Quali deputati sono ingegneri?" | REGEX sulla descrizione; "ingegnere" = laurea in ingegneria (D13) | ✅ | F11 | | |
| T13 | Quanti deputati non sono laureati, rispetto al totale? | | tre categorie: laureato / non laureato / non determinabile (D13) | ✅ | F11 | | 🧪 |
| T14 | Che incarichi ha {deputato}? | "Che incarico ha Foti?" | gruppo + organi/commissioni + governo (D16) | ✅ | F18 | | |
| T15 | Quanti deputati sono stati eletti col {maggioritario \| proporzionale}, e con quale lista? | | `ocd:tipoElezione`, `ocd:lista` | ✅ | F16 | | |
| T16 | Chi ricopre {carica} nella commissione {organo}? | "Chi presiede la commissione Bilancio?" | `ocd:ufficioParlamentare` + `ocd:rif_organo` | ✅ | | | |
| T45 | Quante votazioni sono state approvate all'unanimità {periodo}? | | contrari = 0 e astenuti = 0 | ✅ | F3 | ⏱ | |
| T46 | Qual è stata la votazione con più / meno presenti {periodo}? | | `ocd:presenti`, ORDER BY | ✅ | F1 F3 | ⏱ | |
| T47 | In quale giorno ci sono state più votazioni {periodo}? | | GROUP BY `dc:date` | ✅ | F2 | ⏱ | |
| T48 | Quante donne ci sono nel gruppo {gruppo}, in percentuale? | | composizione attuale (T05) × genere (T08) | ✅ | F9 | | 🧪 |
| T49 | Quante proposte di legge ha presentato {deputato} come primo firmatario? | | `ocd:primo_firmatario` → deputato (per gli atti del governo non è un deputato) | ✅ | F6 | | |
| T50 | Quanti atti ha firmato {deputato} come cofirmatario? | | `ocd:altro_firmatario` → deputato | ✅ | F6 | | |
| T51 | Quante proposte di legge costituzionale sono state presentate {periodo}? | | `ocd:rif_natura` (4 nature nella XIX) | ✅ | F2 | ⏱ | |
| T52 | Quanti disegni di legge ha presentato il governo {periodo}? | | `ocd:iniziativa` = "Governo" (367 atti; anche Parlamentare, Regioni, CNEL, Popolare) | ✅ | F2 | ⏱ | |
| T53 | Quanti decreti-legge sono stati convertiti {periodo}? | | titolo "Conversione in legge del decreto-legge..." | ✅ | F10 F14 | ⏱ | |
| T54 | Quali provvedimenti sono diventati legge {periodo}? | | `ocd:legge`: data, G.U., link Normattiva; collegata agli atti via `ocd:lavoriPreparatori` | ✅ | F2 | ⏱ | |
| T55 | Quali deputati fanno parte del governo? | "Quali ministri sono anche deputati?" | `ocd:membroGoverno` → `ocd:rif_persona` (p300639 ↔ deputato d300639_19) | ✅ | F6 | | |
| T56 | Chi è il ministro / sottosegretario di {ministero}? | | `ocd:membroGoverno`: carica e date nell'etichetta ("Ministra del Turismo (23.10.2022-...)") | ✅ | | | |
| T57 | Quante interrogazioni ha presentato {deputato} {periodo}? | | `ocd:aic` → `ocd:rif_firmaAIC`; `ocd:ramo` = Camera | ✅ | F2 | ⏱ | |
| T58 | Quanti deputati si chiamano {cognome}? | "Quanti Rossi ci sono alla Camera?" | omonimi: utile per la disambiguazione | ✅ | F4 | | |
| T59 | Quanti deputati hanno una laurea in {materia} per gruppo? | | T12 × gruppo attuale | ✅ | F11 F9 | | |

## Livello 3 — voti individuali e collegamenti tra entità

| ID | Schema della domanda | Esempio | Interpretazione / dati | Dati | Rif. | ⏱ | 🧪 |
|---|---|---|---|---|---|---|---|
| T17 | Come hanno votato i gruppi sul voto finale di {provvedimento}? | "Quali gruppi si sono schierati contro il decreto flussi?" | ricerca per parole chiave (D12, D20) → votazione finale → voti per `siglaGruppo` | ✅ | T1 F10 F13 F14 | | |
| T18 | Quali deputati hanno votato {favorevole \| contrario} su {provvedimento}? | | come T17, elenco nomi | ✅ | T1 F1 F4 | | |
| T19 | Come ha votato {deputato} su {provvedimento}? | | composizione di T18 e T21 | ✅ | T1 | | 🧪 |
| T20 | Quanti deputati erano in missione / assenti nella votazione su {provvedimento}? | | "Non ha votato" + `dc:description` | ✅ | F15 | | |
| T21 | Come ha votato {deputato} {periodo}? | "Quante volte Schlein ha votato contro nel 2025?" | si parte dal deputato (D21) | ✅ | F2 F12 | ⏱ | |
| T22 | Chi ha presentato {provvedimento \| emendamento}? | "Chi ha promosso la legge X?" | `primo_firmatario`, `altro_firmatario` (D14) | ✅ | T1 | | |
| T23 | Chi è intervenuto in Aula su {provvedimento}? | | atto → dibattito → discussione → intervento → deputato | ✅ | P4 T1 | | |
| T24 | Com'è andata l'ultima votazione finale? | | ORDER BY DESC(data) LIMIT 1, esito e voti per gruppo | ✅ | | | |
| T60 | Qual è stato l'esito del voto finale su {provvedimento}? | "La legge sull'autonomia è passata?" | `ocd:approvato`, favorevoli/contrari | ✅ | T1 F13 | | |
| T61 | Quante volte è stata posta la fiducia su {provvedimento}? | | `ocd:richiestaFiducia` + `ocd:rif_attoCamera` | ✅ | T1 | | |
| T62 | Quanti emendamenti sono stati votati su {provvedimento}? | | `dc:type` Emendamento + `ocd:rif_attoCamera` | ✅ | T1 F13 | | |
| T81 | Quante votazioni ci sono state in tutto su {provvedimento}? | "Quante volte si è votato sulla manovra?" | votazioni con `ocd:rif_attoCamera` = atto, per tipo | ✅ | T1 F13 | | |
| T63 | Chi presiedeva la seduta / la votazione su {provvedimento}? | | `ocd:presiedutaDa` | ✅ | T1 | | |
| T64 | Come ha votato il gruppo {gruppo} {periodo}? | "Come ha votato FDI a marzo?" | si parte dal gruppo; periodi brevi (D21, D22) | ✅ | P5 | ⏱ | |
| T65 | Quante votazioni ha saltato {deputato} perché in missione {periodo}? | | voti del deputato con `dc:description` "In missione" | ✅ | F15 | ⏱ | |
| T66 | Su quali provvedimenti ha presentato emendamenti {deputato}? | | firmatario in testo libero nella descrizione: "Emendamento 1.16 GIANASSI FEDERICO (PD)" | ✅ | T1 | | 🧪 |
| T67 | Quante volte è intervenuto in Aula {deputato} {periodo}? | | `ocd:intervento` → `ocd:rif_deputato`; data dalla discussione | ✅ | P4 | ⏱ | |
| T68 | Su quali provvedimenti è intervenuto {deputato}? | | catena inversa di T23 | ✅ | P4 | | |
| T69 | Quali provvedimenti di iniziativa del governo sono stati approvati {periodo}? | | voto finale approvato + `ocd:iniziativa` | ✅ | T1 F13 | ⏱ | |

## Livello 4 — rapporti, cambi, più legislature

| ID | Schema della domanda | Esempio | Interpretazione / dati | Dati | Rif. | ⏱ | 🧪 |
|---|---|---|---|---|---|---|---|
| T25 | Quanto è presente {deputato} alle votazioni {periodo}? | "Che percentuale di votazioni ha fatto Meloni?" | voti espressi / votazioni del periodo | ✅ | F12 F15 | ⏱ | |
| T26 | Quali deputati hanno cambiato gruppo? / Da che gruppo viene {deputato}? | | più adesioni (`ocd:aderisce`) con date | ✅ | F9 | | |
| T27 | Quali deputati eletti con {lista} sono ora in un altro gruppo? | | lista di elezione ≠ gruppo attuale | ✅ | F17 F9 | | 🧪 |
| T28 | Com'è composto il gruppo Misto? | | MISTO + componenti `M-...` | ✅ | F8 | | |
| T29 | Quali deputati della XIX erano già deputati nella legislatura precedente? | | stesso ID persona, legislatura 18 e 19 | ✅ | F6 | | 🧪 |
| T70 | Quanti deputati sono alla prima legislatura? | | nessun URI con lo stesso ID in legislature precedenti | ✅ | F6 | | |
| T71 | Quanti deputati sono entrati / usciti dal gruppo {gruppo}? | | adesioni al gruppo con date di inizio/fine | ✅ | F9 | | |
| T72 | In quale gruppo era {deputato} alla data {giorno}? | "In che gruppo era Calenda a gennaio 2023?" | adesione con inizio ≤ data ≤ fine | ✅ | F2 F9 | ⏱ | 🧪 |
| T73 | Quale deputato ha presentato più interrogazioni {periodo}? | | conteggio `ocd:aic` per firmatario | ✅ | F2 | ⏱ | 🧪 |
| T74 | Quali deputati hanno presentato più proposte di legge? | | conteggio `ocd:primo_firmatario` (Brambilla 54, Comaroli 44...) | ✅ | | | |
| T75 | Quanti deputati-ministri hanno partecipato alle votazioni {periodo}? | | T55 × voti (T21) | ✅ | F6 P5 | ⏱ | 🧪 |
| T77 | Quante donne c'erano alla Camera nella legislatura {N} rispetto a oggi? | | genere × più legislature | ✅ | F6 | | |

## Livello 5 — domande composte

| ID | Schema della domanda | Esempio | Interpretazione / dati | Dati | Rif. | ⏱ | 🧪 |
|---|---|---|---|---|---|---|---|
| T32 | Quali deputati hanno votato diversamente dal proprio gruppo su {provvedimento}? | "Chi nel PD ha votato contro il decreto X?" | voto del deputato ≠ voto prevalente del gruppo nella stessa votazione | ✅ | T1 | | 🧪 |

## Estensioni future — tipi pesanti (D26)

Tolti dal dataset per ora: richiedono di scorrere i voti di tutti i deputati o di
tutti i gruppi su periodi lunghi, e sull'endpoint pubblico vanno in timeout o vengono
bloccati dal firewall. Si riprendono quando avremo un accesso più stabile ai dati
(es. una copia propria del database).

| ID | Schema della domanda | Esempio | Interpretazione / dati | Dati | Rif. | ⏱ | 🧪 |
|---|---|---|---|---|---|---|---|
| T30 | Quali sono i {N} deputati più assenti {periodo}? | | tutti i deputati × periodo: **pesante**, solo periodi brevi | ✅ | P5 P6 | ⏱ | |
| T31 | Quale gruppo vota più spesso contro {periodo}? | | numero **e** percentuale, ordine per percentuale (D15); pesante | ✅ | T3 P5 | ⏱ | |
| T33 | Quanto è compatto il gruppo {gruppo} nei voti finali {periodo}? | | % di voti uguali alla maggioranza del gruppo; pesante | ✅ | P5 | ⏱ | |
| T78 | Su quante votazioni {gruppo A} e {gruppo B} hanno votato allo stesso modo {periodo}? | "Quanto spesso PD e M5S votano insieme?" | posizione prevalente di ciascun gruppo per votazione; pesante (è un arco del tuo grafo Gephi) | ✅ | P5 | ⏱ | |
| T79 | Quale deputato vota più spesso come {deputato}? | | somiglianza tra deputati; si parte dal deputato; pesante | ✅ | P5 | ⏱ | 🧪 |
| T80 | Quali deputati non hanno mai votato contro il proprio gruppo {periodo}? | | tutti i deputati × dissenso; molto pesante, periodi brevi | ✅ | P5 P6 | ⏱ | |
| T76 | Quanti voti in dissenso dal proprio gruppo ha espresso {deputato} {periodo}? | | voto del deputato ≠ voto prevalente del gruppo, si parte dal deputato | ✅ | P5 | ⏱ | |

## Domande a cui rispondere `NON_RISPONDIBILE` (D9)

| ID | Caso | Esempio | Motivo da dare |
|---|---|---|---|
| N1 | Senato | "Come ha votato il Senato sul decreto X?" | i dati del Senato non sono in questo database |
| N2 | Voto individuale su votazione segreta | "Come ha votato X sulla votazione segreta Y?" | il voto è segreto: si sa solo che ha votato |
| N3 | Informazioni che non esistono nei dati | stipendi, patrimonio, età, sondaggi | non presenti negli open data della Camera |
| N4 | Futuro e previsioni | "Come voterà la Lega sul decreto X?" | i dati riguardano solo votazioni avvenute |
| N5 | Periodo troppo ampio per una query pesante | "Il gruppo più contrario dal 2022 a oggi" | suggerire di restringere il periodo (D22) |
| N6 | Opinioni e giudizi | "Qual è il deputato migliore?" | i dati non esprimono giudizi |
| N7 | Altri enti | consigli regionali, sindaci, Parlamento europeo | fuori dalla Camera dei deputati |
| N8 | Contenuto dei discorsi | "Cosa ha detto Conte sul decreto X?" | ci sono gli interventi, non i testi |
| N9 | Dati personali non pubblici | indirizzo, telefono, famiglia | non presenti e non pertinenti |
| N10 | Votazioni di legislature passate | "Come ha votato il PD nel 2019?" | per ora quorum copre le votazioni della XIX (D23) |

---

## Decisioni della revisione (4 dicembre)

1. **Legislature passate**: fuori ambito, salvo domande facili sull'anagrafica
   (T07, T29, T70, T77). Le votazioni di altre legislature → `NON_RISPONDIBILE` (N10). → D23
2. **Template di solo test**: gli 11 marcati 🧪. → D24
3. **"La votazione su X"** = voto finale dell'atto X, salvo che la domanda dica altro. → D25
4. **Tipi pesanti**: spostati in "Estensioni future". → D26
5. **Dati 🔍**: tutti e 18 verificati (`esplorazione/06_verifiche_tipi/risultati/`). Nessun tipo da togliere.
