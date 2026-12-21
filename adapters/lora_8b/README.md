---
license: apache-2.0
language: it
base_model: mlx-community/Ministral-3-8B-Instruct-2512-bf16
library_name: mlx
pipeline_tag: text-generation
tags: [lora, mlx, sparql, text-to-sparql, italian]
---

# quorum: Ministral 3 8B LoRA, Italian questions → SPARQL

LoRA adapter that turns questions in Italian into SPARQL queries over the open data of the Italian Chamber of Deputies
([dati.camera.it](https://dati.camera.it/sparql), OCD ontology, 19th legislature). It is a proof of concept: code, dataset
and full results are in the [quorum repo](https://github.com/rocco822/quorum).

## Results

Execution accuracy: the generated query must return the same results as the gold query.

| what differs from training | with this adapter | base model, 3-shot |
|---|---|---|
| unseen question types | 3.9% (11/279) | 0.0% (0/279) |
| unseen deputies and bills | 97.4% (228/234) | 1.3% (3/234) |
| new questions of known types | 98.9% (274/277) | 1.4% (4/277) |

**It only works on the 65 question types it was trained on.** On other types almost every
query is wrong, and most of them still run without errors, so nothing warns you. It was not
trained to refuse either: asked 7 questions that the data cannot answer, it wrote a query every time.

## Use

It needs MLX, so a Mac with Apple Silicon, and the prompt used in training, which includes today's date.
From the root of the quorum repo, download the weights:

```
hf download roccopan/quorum-ministral-3-8b-lora adapters.safetensors --local-dir adapters/lora_8b
```

Then `python scripts/chiedi.py "Quanti deputati ha Fratelli d'Italia?"` writes the query and runs it. From Python:

```python
from mlx_lm import generate, load
from quorum.prompt import messaggi

model, tok = load("mlx-community/Ministral-3-8B-Instruct-2512-bf16", adapter_path="adapters/lora_8b",
                  tokenizer_config={"fix_mistral_regex": True})
prompt = tok.apply_chat_template(messaggi("Quanti deputati ha Fratelli d'Italia?", "2026-12-21"),
                                 add_generation_prompt=True)
print(generate(model, tok, prompt=prompt, max_tokens=800))
```

The query leaves out the prefixes `ocd`, `dc`, `foaf`, `rdf`, `rdfs` and `xsd`; `quorum/sparql.py` declares them.

## Training

12,281 synthetic examples: gold queries from fixed templates, all run on the public endpoint, with questions
rephrased by GLM 5.3 and Mistral Large 4. Rank 16 on all 34 layers, scale 2.0, Adam with learning rate 1e-4 and
cosine decay, batch size 4, 3,250 steps (about one epoch, about 10 hours on a Mac with 48 GB). Loss on the query only.

## Licence

Adapter: Apache 2.0, like the base model. The training data comes from dati.camera.it, CC BY-SA 4.0.
