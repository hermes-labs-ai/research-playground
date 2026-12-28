# Does your similarity cutoff keep the nearest documents or the farthest?

Some search libraries give the best match the highest score. Others return a distance, so the best match gets the lowest. A cutoff such as "keep scores at or above 0.7" works for the first kind. For the second it can drop the best documents and keep the worst, without an error.

**Plain top-k retrieval is unaffected.** If you use the results in the order they come back, with no cutoff, fusion or reordering by score, you get the nearest documents either way.

## Check your own search

`check.py` reads scores you saved from any search library. It needs Python 3.10 or later and nothing else.

```sh
git clone https://github.com/hermes-labs-ai/research-playground
cd research-playground/examples/score-direction
python3 check.py samples/faiss-l2.json --cutoff 0.7
```

The sample holds five results that LlamaIndex returned from a Faiss `IndexFlatL2` index, nearest first. Each ID is the document's cosine similarity to the query.

```text
Rule: keep scores at or above 0.7
Query 1 "query": scores rise with rank
    keeps 3 of 5: #3 "cosine 0.60" 0.800000011920929, #4 "cosine 0.30" 1.399999976158142, #5 "cosine 0.10" 1.7999999523162842
    drops 2 of 5: #1 "cosine 0.98" 0.03999999910593033, #2 "cosine 0.80" 0.40000003576278687

Queries: 1
scores fall with rank: 0
scores rise with rank: 1
mixed: 0
not decidable: 0

No query names an exact match, so only the order of the scores was checked.

Where scores rise, a later step that treats higher as better would reverse this order.
Some libraries return distances on purpose, so rising scores are not a bug by themselves.
```

### Save your scores

The file is a list of queries. Keep the results in the order your search returned them:

```json
[
  {
    "query": "refund a cancelled order",
    "exact_match": "doc-1",
    "results": [{"id": "doc-1", "score": 0.0}, {"id": "doc-7", "score": 0.41}]
  }
]
```

`query` and `exact_match` are optional. To use `exact_match`, search for a text that is already stored and give its ID. A list of scores cannot show what the numbers mean, but the exact match should be the closest result there is. If it holds the lowest score, lower means closer.

**From LlamaIndex**, with your `index` and a few of its `nodes`:

```python
import json

retriever = index.as_retriever(similarity_top_k=5)
saved = []
for node in nodes[:20]:
    text = node.get_content(metadata_mode="embed")  # the text that was embedded
    saved.append({"query": text, "exact_match": node.node_id, "results": [
        {"id": r.node.node_id, "score": None if r.score is None else float(r.score)}
        for r in retriever.retrieve(text)]})
with open("scores.json", "w", encoding="utf-8") as f:
    json.dump(saved, f)
```

**From another library**, copy [`sqlite_example.py`](sqlite_example.py). It uses the full-text search built into SQLite, which has no vectors but also gives better matches lower scores. [`samples/sqlite-fts5.json`](samples/sqlite-fts5.json) is its output. All three queries rise, and the exact match holds the lowest score in 3 of 3.

### Read the answer

| Answer | Meaning |
| --- | --- |
| scores fall with rank | No score is higher than the one before it, and the last is lower than the first. |
| scores rise with rank | The reverse. |
| mixed | Scores go both up and down. A reranked list, or one chosen for variety (MMR), often looks like this. |
| not decidable | There are fewer than two results, all scores are equal, or a score is missing, text, NaN or infinite. |

| Exit code | Meaning |
| --- | --- |
| 0 | Scores fall in every query, and every exact match you named holds the single highest score. |
| 1 | Scores rise in at least one query. |
| 2 | No query rises, but at least one is mixed or not decidable, an exact match does not hold the single highest score, or the file cannot be read. |

- **Exit code 0 is not a verdict on your search.** It describes only these numbers. If your code sorted distances from high to low, the scores fall too, and only an exact match shows it.
- **An exact match can fail to be decided.** That happens when it is not among the results, appears twice or shares its score with another result, for example a stored duplicate.
- **An exact match that is neither highest nor lowest is possible.** With an inner product and vectors of different lengths, a longer vector can score higher. Some embedding models also treat queries and documents differently.
- **The cutoff does not change the exit code.** Look at what it keeps and drops. Scores are compared exactly as saved, so a library that rounds may treat a score right at the cutoff differently.

## What we measured in LlamaIndex

LlamaIndex's [Faiss store](https://github.com/run-llama/llama_index/blob/84453fa82764fb8053e4ab9e32d68be486f1230d/llama-index-integrations/vector_stores/llama-index-vector-stores-faiss/llama_index/vector_stores/faiss/base.py) passes on the numbers from Faiss as similarity scores. `IndexFlatL2`, the index in that file's own example, returns squared distances. The [Qdrant store](https://github.com/run-llama/llama_index/blob/84453fa82764fb8053e4ab9e32d68be486f1230d/llama-index-integrations/vector_stores/llama-index-vector-stores-qdrant/llama_index/vector_stores/qdrant/base.py) passes on Qdrant's scores in the same way.

We stored five fixed vectors, named after their cosine similarity to the query. Every store returned the nearest first.

| Store | Scores, nearest first | A 0.5 cutoff keeps | A 0.7 cutoff keeps |
| --- | --- | --- | --- |
| LlamaIndex default | 0.98, 0.8, 0.6, 0.3, 0.1 | 0.98, 0.80, 0.60 | 0.98, 0.80 |
| Faiss `IndexFlatIP` | 0.98, 0.8, 0.6, 0.3, 0.1 | 0.98, 0.80, 0.60 | 0.98, 0.80 |
| **Faiss `IndexFlatL2`** | 0.04, 0.4, 0.8, 1.4, 1.8 | 0.60, 0.30, 0.10 | 0.60, 0.30, 0.10 |
| **Faiss `IndexHNSWFlat`** | 0.04, 0.4, 0.8, 1.4, 1.8 | 0.60, 0.30, 0.10 | 0.60, 0.30, 0.10 |
| Qdrant `COSINE` (the default) | 0.98, 0.8, 0.6, 0.3, 0.1 | 0.98, 0.80, 0.60 | 0.98, 0.80 |
| Qdrant `DOT` | 0.98, 0.8, 0.6, 0.3, 0.1 | 0.98, 0.80, 0.60 | 0.98, 0.80 |
| **Qdrant `EUCLID`** | 0.2, 0.632, 0.894, 1.183, 1.342 | 0.80, 0.60, 0.30, 0.10 | 0.60, 0.30, 0.10 |
| **Qdrant `MANHATTAN`** | 0.219, 0.8, 1.2, 1.654, 1.895 | 0.80, 0.60, 0.30, 0.10 | 0.80, 0.60, 0.30, 0.10 |

The four stores in bold drop the nearest document at both cutoffs. Qdrant was tested only in its local, in-memory mode, not against a server. `EUCLID` and `MANHATTAN` are choices you make when you create the collection.

### Fusion

`QueryFusionRetriever` also treats higher as better. We asked it to keep two results. The right two are 0.98 and 0.80. With `IndexFlatL2`:

| Setup | `simple` | `reciprocal_rerank` | `relative_score` | `dist_based_score` |
| --- | --- | --- | --- | --- |
| One retriever, fetches 5 | 0.10, 0.30 | 0.10, 0.30 | 0.10, 0.30 | 0.10, 0.30 |
| Control: one retriever, fetches 2 | 0.80, 0.98 | 0.80, 0.98 | 0.80, 0.98 | 0.80, 0.98 |
| Two retrievers, each fetches 5 | 0.98, 0.80 | 0.10, 0.98 | 0.30, 0.98 | 0.98, 0.30 |

- **Fetch 5, keep 2.** All four modes return the two farthest documents.
- **Fetch 2, keep 2.** The right two come back in reversed order. The wrong documents need a fetch limit larger than the keep limit.
- **Two retrievers.** The second is a stand-in for keyword search that scores higher as better and agrees with the vectors. `reciprocal_rerank` puts the farthest document first, `relative_score` puts 0.30 first and `dist_based_score` puts it second. `simple` returns the right two, so not every hybrid search fails the same way.

With `IndexFlatIP`, all twelve combinations return 0.98 and 0.80 in that order.

## What to do

- **With Faiss, use `IndexFlatIP` with normalized vectors.** Both the stored vectors and the query must have length 1. The inner product is then the cosine similarity. You have to build the index again.
- **Or convert the distance before any cutoff or fusion.** For normalized vectors, the cosine similarity is `1 - score / 2` for `IndexFlatL2`, and `1 - score ** 2 / 2` for Qdrant `EUCLID`.
- **Tune the cutoff again.** Either change puts the scores on a new scale, so an old cutoff no longer means the same thing.
- **With Qdrant, `COSINE` is the default** and gives higher scores to closer documents.

If a cutoff already works with your distances because you wrote "keep scores at or below X", leave it alone.

## Run the replay

It needs Python 3.12 to 3.14 and about 190 MB for the [pinned packages](requirements.txt). No model, account or API key is used, and nothing after the installation needs the network. We ran it with Python 3.12.13, 3.13.15 and 3.14.7 on macOS (arm64).

```sh
python3 -m venv env
env/bin/python -m pip install -r requirements.txt
env/bin/python replay.py
```

It rebuilds both tables with llama-index-core 0.14.26, llama-index-vector-stores-faiss 0.8.0, faiss-cpu 1.16.1, llama-index-vector-stores-qdrant 0.11.0 and qdrant-client 1.21.0, the current releases on December 28, 2026. The last line is:

```text
REPRODUCED: both tables match the README.
```

The exit code is 0 if both tables match, 1 if any row differs and 2 if the replay could not run. `python3 -m unittest` tests `check.py` and the verdict without those packages.

## Already reported

This is a known class of problem in LlamaIndex's vector stores. We add a replay for two more stores and a check that works outside LlamaIndex. The status below is from December 28, 2026.

- [ninglinLiu](https://github.com/ninglinLiu) reported it for Baidu VectorDB in [issue 23736](https://github.com/run-llama/llama_index/issues/23736), which describes the effect on cutoffs and fusion.
- [superdiaodiao](https://github.com/superdiaodiao) reported it for Supabase in [issue 23724](https://github.com/run-llama/llama_index/issues/23724) and for OracleDB, DB2 and Bagel in [issue 23731](https://github.com/run-llama/llama_index/issues/23731).
- [asadmulani5](https://github.com/asadmulani5) reported it for Nile in [issue 24906](https://github.com/run-llama/llama_index/issues/24906).

All four issues are open. So are these proposed fixes: [23729](https://github.com/run-llama/llama_index/pull/23729) (Supabase), [23732](https://github.com/run-llama/llama_index/pull/23732) (OracleDB, DB2 and Bagel), [23737](https://github.com/run-llama/llama_index/pull/23737) (Baidu), [24405](https://github.com/run-llama/llama_index/pull/24405) (Typesense), [24406](https://github.com/run-llama/llama_index/pull/24406) (Timescale) and [24912](https://github.com/run-llama/llama_index/pull/24912) (Nile).

We searched LlamaIndex's issues and pull requests, open and closed, and found no report for the Faiss or Qdrant stores. We may have missed one.

## What this does not show

Five two-dimensional vectors show which way the scores run. They do not show how often a real cutoff drops a good document, or whether an answer gets worse. We did not test a Qdrant server or every Faiss index type.
