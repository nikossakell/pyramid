"""Ψεύτικος retriever για τα tests του Βοηθού (χωρίς e5 και ChromaDB)."""
from ai_pipeline.rag.chunking import Chunk
from ai_pipeline.rag.index import Hit

IRON = ("Iron requirements increase during adolescence because of growth. In girls they increase further after "
        "menarche. Haem iron from meat is absorbed better than iron from plant foods such as legumes.")
CALCIUM = "Milk, yoghurt and cheese are major sources of calcium, which is needed for bone growth in adolescence."


def chunk(cid: str, text: str, title: str = "Scientific Opinion on Dietary Reference Values for iron") -> Chunk:
    return Chunk(chunk_id=cid, source_id=cid.split(":")[0], title=title, organization="EFSA NDA Panel",
                 version="EFSA Journal 2015", language="en", section="Adolescents", page_start=12, page_end=12,
                 text=text, text_sha256="x", approved=False)


class FakeRetriever:
    def __init__(self, chunks=None, similarity: float = 0.82, similarity_by_query: dict | None = None):
        self.chunks = chunks if chunks is not None else [chunk("efsa_iron_2015:1", IRON),
                                                        chunk("efsa_calcium_2015:3", CALCIUM, "Calcium")]
        self.similarity = similarity
        self.similarity_by_query = similarity_by_query or {}     # ομοιότητα ανά ερώτηση (π.χ. αρχική vs διατύπωση)
        self.questions: list[str] = []

    def search_with_similarity(self, question, k=4, mode="hybrid"):
        self.questions.append(question)
        return [Hit(c, 0.03, 1, 1) for c in self.chunks[:k]], self.similarity_by_query.get(question, self.similarity)
