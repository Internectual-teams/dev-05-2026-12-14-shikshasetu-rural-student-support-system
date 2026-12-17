# AAI-0002-W4-01 - Implement Document Chunking and Embedding Generator

> **Project:** ShikshaSetu Rural Student Support System (Gramin Shiksha Vikas Foundation)  
> **Team:** Team-gamma · **Role:** Agentic AI Developer · **Part:** Agentic AI RAG Assistant

Processes rural education curriculum and field coordinator guidelines into clean overlapping text chunks and deterministic offline mock embeddings stored in `data/curriculum_chunks.json`.

## Acceptance Criteria
- [x] Documents are split into clean overlapping text chunks.
- [x] Embeddings are generated and formatted into a JSON vector database file (`data/curriculum_chunks.json` with `chunk_id`, `content`, `embedding`).
- [x] Includes unit tests for chunking logic and edge cases.
- [x] Code is structured cleanly with type hints and error handling.

## How to Run

### Generate Curriculum Chunks & Vector Store
```bash
python rag_assistant/main.py
```
Optional flags:
```bash
python rag_assistant/main.py --chunk-size 350 --chunk-overlap 60 --embedding-dim 64
```

### Run Unit Tests
```bash
pytest rag_assistant/tests -v
```
Or with `unittest`:
```bash
python -m unittest discover -s rag_assistant/tests -v
```
