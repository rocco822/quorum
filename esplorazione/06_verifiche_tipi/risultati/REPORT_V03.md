# Verifica dei percorsi per i tipi 🔍
Eseguita il 2026-12-04 19:35. Legislatura XIX.

## V03 — Relatori degli atti (i relatori non hanno rif_leg: si parte dall'atto)
Tipi: T43
```sparql
SELECT ?p (COUNT(DISTINCT ?r) AS ?n) (SAMPLE(?o) AS ?esempio) WHERE { { SELECT DISTINCT ?r WHERE { ?a a ocd:atto ; ocd:rif_leg <http://dati.camera.it/ocd/legislatura.rdf/repubblica_19> ; ocd:rif_relatore ?r } LIMIT 30 } ?r ?p ?o } GROUP BY ?p
```

| p | n | esempio |
|---|---|---|
| http://lod.xdams.org/ontologies/ods/modified | 30 | 2026-11-11 14:02:36 |
| http://www.w3.org/1999/02/22-rdf-syntax-ns#type | 30 | http://dati.camera.it/ocd/relatore |
| http://www.w3.org/2000/01/rdf-schema#label | 30 | SCHIFONE Marta |
| http://purl.org/dc/elements/1.1/title | 30 | SCHIFONE Marta |
| http://purl.org/dc/elements/1.1/type | 5 | maggioranza |
| http://dati.camera.it/ocd/rif_deputato | 30 | http://dati.camera.it/ocd/deputato.rdf/d308851_19 |
