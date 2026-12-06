# RAG vector store

Gitignored. ChromaDB persistence directory, built from the PDFs in `data/efsa_pdfs/` that are listed (and approved)
in `data/rag_sources.csv`:

```bash
make rag                            # -> scripts/ingest_rag_sources.py --build (approved sources only)
make rag RAG_FLAGS=--allow-draft    # development: draft sources too
```
