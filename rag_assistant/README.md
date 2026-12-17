# ShikshaSetu Agentic AI RAG Assistant

> **Project:** ShikshaSetu Rural Student Support System (Gramin Shiksha Vikas Foundation)  
> **Team:** Team-gamma · **Role:** Agentic AI Developer · **Part:** Agentic AI RAG Assistant

## Implemented Tickets
- **AAI-0002-W4-01:** Loads rural education curriculum guidelines, splits them into overlapping word-boundary-aware chunks, generates deterministic offline mock embeddings, and writes `data/curriculum_chunks.json`.
- **AAI-0002-W4-02:** Vector similarity retriever (`rag_assistant/retriever.py`) supporting cosine similarity and Euclidean distance metrics, top-`k` ranking with citation metadata, and edge-case handling.

## How to Run

### 1. Generate Curriculum Chunks & Vector Store
```bash
python rag_assistant/main.py
```

### 2. Run Vector Similarity Retrieval
```bash
python rag_assistant/retriever.py
```

### 3. Run Unit Tests
```bash
pytest rag_assistant/tests -v
```
Or with `unittest`:
```bash
python -m unittest discover -s rag_assistant/tests -v
```
