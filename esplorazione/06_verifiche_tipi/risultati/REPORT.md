# Verifica dei percorsi per i tipi 🔍
Eseguita il 2026-12-04 19:34. Legislatura XIX.

## V01 — Sedute: esistono per la XIX e hanno una data?
Tipi: T34
Campione: 40 istanze.
```sparql
(proprietà di un campione delle istanze precedenti)
```

| p | n | esempio |
|---|---|---|
| http://lod.xdams.org/ontologies/ods/modified | 20 | 2022-11-12 12:27:16 |
| http://www.w3.org/1999/02/22-rdf-syntax-ns#type | 20 | http://dati.camera.it/ocd/seduta |
| http://dati.camera.it/ocd/rif_leg | 20 | http://dati.camera.it/ocd/legislatura.rdf/repubblica_19 |
| http://www.w3.org/2000/01/rdf-schema#label | 20 | Seduta di lunedì 24 ottobre 2022 |
| http://purl.org/dc/elements/1.1/relation | 20 | http://documenti.camera.it/apps/commonServices/getDocumento.ashx?idLegislatura=1 |
| http://purl.org/dc/elements/1.1/date | 20 | 20221024 |
| http://purl.org/dc/elements/1.1/title | 20 | Seduta di lunedì 24 ottobre 2022 |
| http://dati.camera.it/ocd/rif_bollettino | 16 | http://dati.camera.it/ocd/bollettino.rdf/B_19_20221123 |
| http://dati.camera.it/ocd/rif_organo | 16 | http://dati.camera.it/ocd/organo.rdf/o19_3504 |
| http://purl.org/dc/elements/1.1/identifier | 4 | 3 |
| http://dati.camera.it/ocd/rif_assemblea | 4 | http://dati.camera.it/ocd/assemblea.rdf/a19 |
```sparql
SELECT (COUNT(DISTINCT ?s) AS ?sedute_2025) WHERE { ?s a ocd:seduta ; ocd:rif_leg <http://dati.camera.it/ocd/legislatura.rdf/repubblica_19> ; dc:date ?d . FILTER(STRSTARTS(STR(?d), "2025")) }
```

| sedute_2025 |
|---|
| 2307 |

## V02 — Stato dell'iter degli atti
Tipi: T42
Campione: 0 istanze.
**Nessuna istanza nella XIX.**
```sparql
SELECT (STR(?stato) AS ?stato) (COUNT(DISTINCT ?a) AS ?atti) WHERE { ?a a ocd:atto ; ocd:rif_leg <http://dati.camera.it/ocd/legislatura.rdf/repubblica_19> ; ocd:rif_statoIter ?si . ?si dc:title ?stato } GROUP BY ?stato ORDER BY DESC(?atti) LIMIT 15
```

| stato | atti |
|---|---|
| Da assegnare | 3240 |
| Assegnato | 2964 |
| In corso di esame in Commissione | 1087 |
| Concluso l'esame da parte della Commissione. In stato di relazione | 745 |
| In discussione | 710 |
| Approvato definitivamente dal Senato, non ancora pubblicato | 236 |
| Approvato definitivamente dal Senato. Legge | 233 |
| Approvato. Trasmesso al Senato | 215 |
| Approvato definitivamente, non ancora pubblicato | 184 |
| Approvato definitivamente. Legge | 184 |
| Assorbito dall'approvazione di pdl abbinato | 173 |
| Ritirato | 68 |
| Approvato in testo unificato. Trasmesso al Senato | 58 |
| Rinviato dall'Assemblea in Commissione | 32 |
| Approvato con modificazioni. Trasmesso al Senato | 29 |

## V03 — Relatori degli atti
Tipi: T43
Campione: 0 istanze.
**Nessuna istanza nella XIX.**

## V04 — Assegnazione degli atti alle commissioni
Tipi: T44
Campione: 40 istanze.
```sparql
(proprietà di un campione delle istanze precedenti)
```

| p | n | esempio |
|---|---|---|
| http://lod.xdams.org/ontologies/ods/modified | 20 | 2026-05-07 13:21:36 |
| http://dati.camera.it/ocd/dataAssegnazione | 20 | 20221207 |
| http://www.w3.org/1999/02/22-rdf-syntax-ns#type | 20 | http://dati.camera.it/ocd/assegnazione |
| http://purl.org/dc/elements/1.1/identifier | 20 | 26199 |
| http://dati.camera.it/ocd/rif_leg | 20 | http://dati.camera.it/ocd/legislatura.rdf/repubblica_19 |
| http://www.w3.org/2000/01/rdf-schema#label | 20 | Assegnato all'organo  AFFARI SOCIALI |
| http://purl.org/dc/elements/1.1/title | 20 | Assegnato all'organo  AFFARI SOCIALI |
| http://dati.camera.it/ocd/rif_organo | 20 | http://dati.camera.it/ocd/organo.rdf/o19_3512 |

## V05 — Firmatari: a cosa puntano primo_firmatario e altro_firmatario nella XIX?
Tipi: T22 T49 T50 T74
```sparql
SELECT (STRBEFORE(STRAFTER(STR(?f), "ocd/"), ".rdf") AS ?punta_a) (COUNT(DISTINCT ?a) AS ?atti) WHERE { ?a a ocd:atto ; ocd:rif_leg <http://dati.camera.it/ocd/legislatura.rdf/repubblica_19> ; ocd:primo_firmatario ?f } GROUP BY ?punta_a
```
**Errore:** `HTTP 400: Virtuoso 37000 Error SP031: SPARQL compiler: Variable ?f is used in the result set outside aggregate and not mentioned in GROUP BY clause

SPARQL query:

#output-format:text/csv
PREFIX ocd: `
```sparql
SELECT (STRBEFORE(STRAFTER(STR(?f), "ocd/"), ".rdf") AS ?punta_a) (COUNT(DISTINCT ?a) AS ?atti) WHERE { ?a a ocd:atto ; ocd:rif_leg <http://dati.camera.it/ocd/legislatura.rdf/repubblica_19> ; ocd:altro_firmatario ?f } GROUP BY ?punta_a
```
**Errore:** `HTTP 400: Virtuoso 37000 Error SP031: SPARQL compiler: Variable ?f is used in the result set outside aggregate and not mentioned in GROUP BY clause

SPARQL query:

#output-format:text/csv
PREFIX ocd: `
```sparql
SELECT (STR(?c) AS ?cognome) (COUNT(DISTINCT ?a) AS ?proposte) WHERE { ?a a ocd:atto ; ocd:rif_leg <http://dati.camera.it/ocd/legislatura.rdf/repubblica_19> ; ocd:primo_firmatario ?d . ?d foaf:surname ?c } GROUP BY ?c ORDER BY DESC(?proposte) LIMIT 5
```

| cognome | proposte |
|---|---|
| BRAMBILLA | 54 |
| COMAROLI | 44 |
| L'ABBATE | 42 |
| PITTALIS | 42 |
| COSTA | 38 |

## V06 — Iniziativa degli atti (governo / parlamentare)
Tipi: T52 T69
```sparql
SELECT (STR(?i) AS ?iniziativa) (COUNT(DISTINCT ?a) AS ?atti) WHERE { ?a a ocd:atto ; ocd:rif_leg <http://dati.camera.it/ocd/legislatura.rdf/repubblica_19> ; ocd:iniziativa ?i } GROUP BY ?i
```

| iniziativa | atti |
|---|---|
| Parlamentare | 2711 |
| Popolare | 18 |
| Mista (Governo, Parlamentare) | 1 |
| CNEL | 61 |
| Regioni | 79 |
| Mista (Governo, Parlamentare, Regioni) | 2 |
| Governo | 367 |

## V07 — Leggi (ocd:legge) collegate alla XIX
Tipi: T54
Campione: 40 istanze.
```sparql
(proprietà di un campione delle istanze precedenti)
```

| p | n | esempio |
|---|---|---|
| http://lod.xdams.org/ontologies/ods/modified | 20 | 2023-08-22 12:33:57 |
| http://purl.org/dc/elements/1.1/publisher | 20 | G.U. n.85 del 11 aprile 2023 |
| http://dati.camera.it/ocd/lex | 20 | http://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:legge:2023;38 |
| http://www.w3.org/1999/02/22-rdf-syntax-ns#type | 20 | http://dati.camera.it/ocd/legge |
| http://purl.org/dc/elements/1.1/identifier | 20 | 38 |
| http://dati.camera.it/ocd/rif_leg | 20 | http://dati.camera.it/ocd/legislatura.rdf/repubblica_19 |
| http://www.w3.org/2000/01/rdf-schema#label | 20 | Conversione in legge, con modificazioni, del decreto-legge 16 febbraio 2023, n.  |
| http://dati.camera.it/ocd/lavoriPreparatori | 20 | nodeID://b46404841692105277 |
| http://purl.org/dc/elements/1.1/date | 20 | 20230411 |
| http://purl.org/dc/elements/1.1/title | 20 | Conversione in legge, con modificazioni, del decreto-legge 16 febbraio 2023, n.  |
| http://purl.org/dc/elements/1.1/type | 20 | Ordinaria |

## V08 — Membri del governo: collegati ai deputati?
Tipi: T55 T56 T75
Campione: 40 istanze.
```sparql
(proprietà di un campione delle istanze precedenti)
```

| p | n | esempio |
|---|---|---|
| http://dati.camera.it/ocd/rif_organoGoverno | 20 | http://dati.camera.it/ocd/organoGoverno.rdf/og202_665 |
| http://lod.xdams.org/ontologies/ods/modified | 20 | 2026-03-28 13:20:42 |
| http://dati.camera.it/ocd/rif_governo | 20 | http://dati.camera.it/ocd/governo.rdf/g202 |
| http://dati.camera.it/ocd/interim | 20 | 0 |
| http://dati.camera.it/ocd/rif_persona | 20 | http://dati.camera.it/ocd/persona.rdf/p300639 |
| http://xmlns.com/foaf/0.1/firstName | 20 | DANIELA |
| http://www.w3.org/1999/02/22-rdf-syntax-ns#type | 20 | http://dati.camera.it/ocd/membroGoverno |
| http://dati.camera.it/ocd/startDate | 20 | 20221023 |
| http://dati.camera.it/ocd/rif_leg | 20 | http://dati.camera.it/ocd/legislatura.rdf/repubblica_19 |
| http://www.w3.org/2000/01/rdf-schema#label | 20 | Ministra del Turismo (23.10.2022-26.03.2026) |
| http://xmlns.com/foaf/0.1/surname | 20 | GARNERO SANTANCHE' |
| http://purl.org/dc/elements/1.1/date | 20 | 20221023-20260326 |
| http://purl.org/dc/elements/1.1/title | 20 | Ministra del Turismo (23.10.2022-26.03.2026) |
| http://dati.camera.it/ocd/membroGoverno | 20 | MINISTRO |
| http://dati.camera.it/ocd/endDate | 7 | 20260326 |

## V09 — Interrogazioni (ocd:aic): chi le presenta?
Tipi: T57 T73
Campione: 40 istanze.
```sparql
(proprietà di un campione delle istanze precedenti)
```

| p | n | esempio |
|---|---|---|
| http://lod.xdams.org/ontologies/ods/modified | 20 | 2026-11-13 13:30:09 |
| http://dati.camera.it/ocd/ramo | 20 | Camera dei Deputati |
| http://dati.camera.it/ocd/concluso | 20 | 0 |
| http://purl.org/dc/terms/isReferencedBy | 20 | http://documenti.camera.it/apps/commonServices/getDocumento.ashx?sezione=lavori& |
| http://www.w3.org/1999/02/22-rdf-syntax-ns#type | 20 | http://dati.camera.it/ocd/aic |
| http://dati.camera.it/ocd/startDate | 20 | 20221019 |
| http://purl.org/dc/elements/1.1/identifier | 20 | 3/00002 |
| http://dati.camera.it/ocd/rif_leg | 20 | http://dati.camera.it/ocd/legislatura.rdf/repubblica_19 |
| http://dati.camera.it/ocd/rif_firmaAIC | 20 | http://dati.camera.it/ocd/aic.rdf/aic3_00002_19_firma_308001_20221019 |
| http://www.w3.org/2000/01/rdf-schema#label | 20 | INTERROGAZIONE A RISPOSTA ORALE 3/00002 presentata da BARZOTTI VALENTINA (MOVIME |
| http://purl.org/dc/elements/1.1/creator | 20 | BARZOTTI VALENTINA (MOVIMENTO 5 STELLE) |
| http://purl.org/dc/elements/1.1/relation | 20 | http://documenti.camera.it/apps/commonServices/getDocumento.ashx?sezione=lavori& |
| http://purl.org/dc/elements/1.1/date | 20 | 20221019 |
| http://purl.org/dc/elements/1.1/title | 20 | INTERROGAZIONE A RISPOSTA ORALE 3/00002 presentata da BARZOTTI VALENTINA (MOVIME |
| http://purl.org/dc/elements/1.1/type | 20 | INTERROGAZIONE A RISPOSTA ORALE |

## V10 — Emendamenti: il firmatario è nella descrizione?
Tipi: T66
```sparql
SELECT DISTINCT (STR(?desc) AS ?descrizione) WHERE { ?v a ocd:votazione ; dc:date "20250312" ; dc:type "Emendamento" ; dc:description ?desc } LIMIT 10
```

| descrizione |
|---|
| Identici emendamenti 1.17 GIANASSI FEDERICO (PD-IDP) e 1.18 DORI DEVIS (AVS) |
| Emendamento 1.1009 ASCARI STEFANIA (M5S) |
| Emendamento 1.16 GIANASSI FEDERICO (PD-IDP) |
| Emendamento 1.1010 D&amp;#39;ORSO VALENTINA (M5S) |
| Identici emendamenti 1.1 D&amp;#39;ORSO VALENTINA (M5S) e 1.2 GIANASSI FEDERICO  |

## V11 — Interventi di un deputato nella XIX, con la data
Tipi: T67
```sparql
SELECT (STR(?data) AS ?data) (STR(?t) AS ?discussione) WHERE { ?dep a ocd:deputato ; ocd:rif_leg <http://dati.camera.it/ocd/legislatura.rdf/repubblica_19> ; foaf:surname ?c . FILTER(LCASE(STR(?c)) = "schlein") ?in ocd:rif_deputato ?dep . ?dis ocd:rif_intervento ?in ; dc:date ?data ; dc:title ?t } ORDER BY DESC(?data) LIMIT 5
```

| data | discussione |
|---|---|
| 20260611 | Comunicazioni del Presidente del Consiglio dei ministri in vista della riunione  |
| 20260611 | Comunicazioni del Presidente del Consiglio dei ministri in vista della riunione  |
| 20260422 | Per la disciplina della discussione e l'uso di un linguaggio rispettoso, nell'am |
| 20260422 | Per la disciplina della discussione e l'uso di un linguaggio rispettoso, nell'am |
| 20260422 | Per la disciplina della discussione e l'uso di un linguaggio rispettoso, nell'am |
