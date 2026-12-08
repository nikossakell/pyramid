"""
ai_pipeline/rag/retriever.py — ανάκτηση κομματιών για μια ερώτηση (το μέρος του 5.2 που δεν θέλει LLM).

Χρησιμοποιείται από το scripts/eval_retrieval.py τώρα και από το rag_qa.py (Krikri) αργότερα.
Το ίδιο embedder αντικείμενο κάνει και τα passages και την ερώτηση· το ChromaIndex.load ελέγχει ότι το
μοντέλο της ερώτησης είναι αυτό με το οποίο χτίστηκε η βάση.
"""
from pathlib import Path

from .embedder import Embedder
from .index import ChromaIndex, Hit, _default_client

DEFAULT_K = 5   # όπως το final_plan (top 5)


class Retriever:
    def __init__(self, index: ChromaIndex, embedder: Embedder):
        if index.manifest["embedding_model"] != embedder.model_id:
            raise ValueError(f"index model {index.manifest['embedding_model']} != {embedder.model_id}")
        self.index, self.embedder = index, embedder

    @classmethod
    def from_dir(cls, rag_db: Path, embedder: Embedder, allow_draft: bool = False,
                 client_factory=_default_client) -> "Retriever":
        return cls(ChromaIndex.load(rag_db, expected_model=embedder.model_id, allow_draft=allow_draft,
                                    client_factory=client_factory), embedder)

    def search(self, question: str, k: int = DEFAULT_K, mode: str = "hybrid",
               exclude: frozenset[str] = frozenset()) -> list[Hit]:
        if not question.strip():
            return []
        return self.index.search(self.embedder.embed_query(question), question, k=k, mode=mode, exclude=exclude)

    def search_with_similarity(self, question: str, k: int = DEFAULT_K,
                               mode: str = "hybrid") -> tuple[list[Hit], float]:
        """(αποσπάσματα, καλύτερη dense ομοιότητα συνημιτόνου). Το RRF σκορ του hybrid δεν είναι ομοιότητα, άρα το
        κατώφλι «δεν ξέρω» (rag_qa) κοιτά την ομοιότητα του καλύτερου dense αποτελέσματος. Ένα embedding της ερώτησης."""
        if not question.strip():
            return [], 0.0
        vec = self.embedder.embed_query(question)
        top = self.index.search(vec, question, k=1, mode="dense")
        return self.index.search(vec, question, k=k, mode=mode), (top[0].score if top else 0.0)
