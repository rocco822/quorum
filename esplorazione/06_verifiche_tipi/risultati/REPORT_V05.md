# Verifica dei percorsi per i tipi 🔍
Eseguita il 2026-12-04 19:36. Legislatura XIX.

## V05 — Firmatari: a cosa puntano primo_firmatario e altro_firmatario nella XIX?
Tipi: T22 T49 T50 T74
```sparql
SELECT ?punta_a (COUNT(DISTINCT ?a) AS ?atti) WHERE { ?a a ocd:atto ; ocd:rif_leg <http://dati.camera.it/ocd/legislatura.rdf/repubblica_19> ; ocd:primo_firmatario ?f . BIND(STRBEFORE(STRAFTER(STR(?f), "ocd/"), ".rdf") AS ?punta_a) } GROUP BY ?punta_a
```

| punta_a | atti |
|---|---|
| deputato | 2648 |
|  | 367 |
```sparql
SELECT ?punta_a (COUNT(DISTINCT ?a) AS ?atti) WHERE { ?a a ocd:atto ; ocd:rif_leg <http://dati.camera.it/ocd/legislatura.rdf/repubblica_19> ; ocd:altro_firmatario ?f . BIND(STRBEFORE(STRAFTER(STR(?f), "ocd/"), ".rdf") AS ?punta_a) } GROUP BY ?punta_a
```

| punta_a | atti |
|---|---|
| deputato | 1819 |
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
