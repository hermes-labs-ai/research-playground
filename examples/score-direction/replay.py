"""Compare the scores LlamaIndex returns from several vector stores. Run: python3 replay.py

Install requirements.txt first. Five fixed vectors stand in for documents, and
each is named after its cosine similarity to the query, so "0.98" is the nearest.
No model is called, no API key is read and nothing here needs the network.
"""

import math
import sys
import warnings
from importlib.metadata import version

NAMES = ("0.98", "0.80", "0.60", "0.30", "0.10")
CUTOFFS = (0.5, 0.7)
MODES = ("simple", "reciprocal_rerank", "relative_score", "dist_based_score")
PACKAGES = ("llama-index-core", "llama-index-vector-stores-faiss", "faiss-cpu",
            "llama-index-vector-stores-qdrant", "qdrant-client")

COSINES = [0.98, 0.8, 0.6, 0.3, 0.1]
SQUARED_L2 = [0.04, 0.4, 0.8, 1.4, 1.8]
NEAREST = ["0.98", "0.80"]
FARTHEST = ["0.10", "0.30"]

# store: [scores in returned order, kept at 0.5, kept at 0.7]. Every store returns the nearest first.
STORES = {
    "LlamaIndex default": [COSINES, ["0.98", "0.80", "0.60"], NEAREST],
    "Faiss IndexFlatIP": [COSINES, ["0.98", "0.80", "0.60"], NEAREST],
    "Faiss IndexFlatL2": [SQUARED_L2, ["0.60", "0.30", "0.10"], ["0.60", "0.30", "0.10"]],
    "Faiss IndexHNSWFlat": [SQUARED_L2, ["0.60", "0.30", "0.10"], ["0.60", "0.30", "0.10"]],
    "Qdrant local COSINE": [COSINES, ["0.98", "0.80", "0.60"], NEAREST],
    "Qdrant local DOT": [COSINES, ["0.98", "0.80", "0.60"], NEAREST],
    "Qdrant local EUCLID": [[0.2, 0.632, 0.894, 1.183, 1.342], ["0.80", "0.60", "0.30", "0.10"],
                            ["0.60", "0.30", "0.10"]],
    "Qdrant local MANHATTAN": [[0.219, 0.8, 1.2, 1.654, 1.895], ["0.80", "0.60", "0.30", "0.10"],
                               ["0.80", "0.60", "0.30", "0.10"]],
}
# (index, retrievers, results fetched from each): the two results kept by each fusion mode, in MODES order
FUSION = {
    ("IndexFlatL2", 1, 5): [FARTHEST] * 4,
    ("IndexFlatL2", 1, 2): [["0.80", "0.98"]] * 4,
    ("IndexFlatL2", 2, 5): [["0.98", "0.80"], ["0.10", "0.98"], ["0.30", "0.98"], ["0.98", "0.30"]],
    ("IndexFlatIP", 1, 5): [NEAREST] * 4,
    ("IndexFlatIP", 1, 2): [NEAREST] * 4,
    ("IndexFlatIP", 2, 5): [NEAREST] * 4,
}


def observe():
    """Build every store and return the measured (STORES, FUSION)."""
    import faiss
    from llama_index.core import StorageContext, VectorStoreIndex
    from llama_index.core.embeddings import BaseEmbedding
    from llama_index.core.llms import MockLLM
    from llama_index.core.postprocessor import SimilarityPostprocessor
    from llama_index.core.retrievers import BaseRetriever, QueryFusionRetriever
    from llama_index.core.schema import NodeWithScore, TextNode
    from llama_index.vector_stores.faiss import FaissVectorStore
    from llama_index.vector_stores.qdrant import QdrantVectorStore
    from qdrant_client import QdrantClient, models

    vectors = {name: [float(name), math.sqrt(1 - float(name) ** 2)] for name in NAMES}
    vectors["query"] = [1.0, 0.0]
    # Qdrant accepts only UUIDs or whole numbers as IDs.
    nodes = [TextNode(text=name, id_=f"00000000-0000-0000-0000-{i:012}", embedding=vectors[name])
             for i, name in enumerate(NAMES)]

    class FixedVectors(BaseEmbedding):
        def _get_query_embedding(self, query):
            return vectors[query]

        async def _aget_query_embedding(self, query):
            return vectors[query]

        def _get_text_embedding(self, text):
            return vectors[text]

    class Keyword(BaseRetriever):
        """A second retriever that agrees with the cosines and scores higher as better."""

        def _retrieve(self, query):
            return [NodeWithScore(node=node, score=5.0 - i) for i, node in enumerate(nodes)]

    def index(store=None):
        context = StorageContext.from_defaults(vector_store=store) if store else None
        return VectorStoreIndex(nodes, storage_context=context, embed_model=FixedVectors())

    def qdrant(distance):
        client = QdrantClient(":memory:")
        client.create_collection("replay", vectors_config=models.VectorParams(size=2, distance=distance))
        return index(QdrantVectorStore(client=client, collection_name="replay"))

    def names(results):
        return [result.node.text for result in results]

    indexes = {
        "LlamaIndex default": index(),
        "Faiss IndexFlatIP": index(FaissVectorStore(faiss_index=faiss.IndexFlatIP(2))),
        "Faiss IndexFlatL2": index(FaissVectorStore(faiss_index=faiss.IndexFlatL2(2))),
        "Faiss IndexHNSWFlat": index(FaissVectorStore(faiss_index=faiss.IndexHNSWFlat(2, 8))),
        **{f"Qdrant local {d.name}": qdrant(d) for d in (
            models.Distance.COSINE, models.Distance.DOT, models.Distance.EUCLID, models.Distance.MANHATTAN)},
    }
    stores = {}
    for name, built in indexes.items():
        results = built.as_retriever(similarity_top_k=5).retrieve("query")
        kept = [names(SimilarityPostprocessor(similarity_cutoff=c).postprocess_nodes(results)) for c in CUTOFFS]
        scores = [round(float(result.score), 3) for result in results]
        # If the nearest document is not first, show the order instead. It cannot match the table.
        stores[name] = [scores if names(results) == list(NAMES) else names(results), *kept]

    fusion = {}
    for kind, retrievers, fetch in FUSION:
        fusion[kind, retrievers, fetch] = [names(QueryFusionRetriever(
            [indexes[f"Faiss {kind}"].as_retriever(similarity_top_k=fetch), Keyword()][:retrievers],
            llm=MockLLM(), num_queries=1, mode=mode, similarity_top_k=2, use_async=False,
        ).retrieve("query")) for mode in MODES]
    return stores, fusion


def versions():
    return "\n".join(f"{name} {version(name)}" for name in PACKAGES)


def show(stores, fusion):
    print(f"\n{'store':<23} {'scores, nearest document first':<32} {'kept at 0.5':<20} kept at 0.7")
    for name, (scores, *kept) in stores.items():
        print(f"{name:<23} {' '.join(map(str, scores)):<32} {' '.join(kept[0]):<20} {' '.join(kept[1])}")
    print("\nFusion, keeping 2 results")
    for row in [("Faiss index", "retrievers", "fetched", *MODES),
                *((*setup, *map(" ".join, kept)) for setup, kept in fusion.items())]:
        print("{:<12} {:<11} {:<8} {:<11} {:<18} {:<15} {}".format(*row))


def main():
    warnings.filterwarnings("ignore")
    try:
        print(versions())
        stores, fusion = observe()
    except Exception as error:  # a missing package or a changed interface leaves nothing to judge
        print(f"Could not run the replay. {type(error).__name__}: {error}\n"
              "Install requirements.txt in a new environment and use its Python.", file=sys.stderr)
        return 2
    show(stores, fusion)
    reproduced = stores == STORES and fusion == FUSION
    print("\nREPRODUCED: both tables match the README." if reproduced else
          "\nNOT REPRODUCED: at least one row differs from the README.")
    return 0 if reproduced else 1


if __name__ == "__main__":
    sys.exit(main())
