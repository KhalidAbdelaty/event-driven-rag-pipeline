# AI Knowledge Pipeline

> **Enterprise-grade RAG system for financial document analysis with sub-second latency.**

![App Interface](diagrams/ui_screenshot.png)

*(Real-time Q&A on NVIDIA's 2025 Annual Report showing 0.96s latency and exact page citations)*

---

A production-ready RAG (Retrieval-Augmented Generation) system that transforms PDF documents into an intelligent, searchable knowledge base with real-time Q&A.

**Author:** Khalid Abdelaty  
**LinkedIn:** [linkedin.com/in/khalidabdelaty](https://www.linkedin.com/in/khalidabdelaty/)

---

## Tech Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| Orchestration | Dagster | Asset-based pipeline management, sensors, observability |
| Document Processing | LangChain + PyPDF | PDF extraction with page-level tracking |
| Embeddings | HuggingFace (all-MiniLM-L6-v2) | Local 384-dim vectors, zero API cost |
| Vector DB | ChromaDB | Persistent similarity search with metadata filtering |
| LLM | Groq API (Llama 3.3) | Ultra-fast inference (<1s typical) |
| UI | Streamlit | Modern dark-themed chat interface |

---

## Quick Start

### Option 1: Local Development

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure
echo "GROQ_API_KEY=your_key" > .env

# 3. Add documents
cp /path/to/*.pdf data/source_pdfs/

# 4. Start Dagster (Terminal 1)
dagster dev

# 5. Start Streamlit (Terminal 2)
streamlit run streamlit_app/app.py
```

### Option 2: Docker

```bash
# Build and run
docker-compose up -d

# View logs
docker-compose logs -f
```

**Endpoints:**
- Dagster UI: http://localhost:3000
- Chat UI: http://localhost:8501

---

## Project Structure

```
ai-knowledge-pipeline/
├── dagster_pipeline/
│   ├── __init__.py        # Package init
│   ├── assets.py          # 5-stage pipeline + sensor
│   └── config.py          # Centralized settings
├── streamlit_app/
│   └── app.py             # RAG chat interface
├── scripts/
│   ├── evaluate.py        # RAG accuracy testing
│   ├── generate_sample_pdfs.py
│   ├── inspect_db.py      # Database inspector
│   ├── query_logger.py    # Query logging utility
│   └── test_components.py # Component tests
├── data/
│   ├── source_pdfs/       # Input documents
│   ├── chroma_db/         # Vector storage (persistent)
│   └── logs/              # Query logs (JSONL)
├── diagrams/
│   ├── ai_knowledge_pipeline.png
│   └── ui_screenshot.png
├── .gitignore
├── .dockerignore
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── workspace.yaml         # Dagster workspace config
```

---

## Pipeline Architecture

![AI Knowledge Pipeline](diagrams/ai_knowledge_pipeline.png)

### Data Flow

```
PDF Files
    │
    ▼
[pdf_files] ─────────────────────────────────────────────────── Scan directory
    │
    ▼
[extracted_documents] ───────────────────────────────────────── PyPDF extraction
    │                                                           (page-level, sections)
    ▼
[text_chunks] ───────────────────────────────────────────────── RecursiveCharacterTextSplitter
    │                                                           (1000 chars, 200 overlap)
    ▼
[embeddings] ────────────────────────────────────────────────── HuggingFace encode
    │                                                           (384-dim vectors)
    ▼
[vector_database] ───────────────────────────────────────────── ChromaDB upsert
                                                                (stable IDs, idempotent)
```

### Query Flow

```
User Question
    │
    ▼
Vector Search (ChromaDB) ──────────────────────────────────── Similarity search, k=5
    │
    ▼
Context Assembly ──────────────────────────────────────────── Page metadata preserved
    │
    ▼
LLM Generation (Groq) ─────────────────────────────────────── Grounded response
    │
    ▼
Answer + Sources ──────────────────────────────────────────── Page-level citations
```

---

## Key Features

### Correctness Guarantees

- **Page-level source citations**: Every answer shows exact page numbers from the source document
- **Verification mode**: Toggle to display supporting text snippets for manual verification
- **Zero hallucination design**: Prompts constrain responses to context only; model never invents page numbers
- **Evaluation harness**: `scripts/evaluate.py` runs automated accuracy tests against expected values

### Pipeline Robustness

- **Stable chunk IDs**: Hash-based IDs (doc + page + index) enable idempotent upserts
- **Section detection**: Extracts headings like "Item 1A. Risk Factors" for richer metadata
- **Debounced sensor**: 60s interval prevents duplicate runs from rapid file changes
- **Per-document updates**: Upsert logic allows incremental re-indexing without full collection wipe

### Performance

- **Sub-2s latency**: Groq's LPU architecture delivers ~1s typical response times
- **Local embeddings**: No API calls for vector generation (HuggingFace runs locally)
- **Cached resources**: ChromaDB connection and Groq client cached across requests

---

## Observed Metrics

Based on testing with NVIDIA's 181-page 2025 Annual Report:

| Metric | Value |
|--------|-------|
| Documents processed | 1 PDF (181 pages) |
| Total chunks | 883 |
| Embedding dimensions | 384 |
| Avg query latency | 0.8 - 1.5s |
| Retrieval accuracy | ~70% page overlap with expected |
| Queries under 2s | 95%+ |

---

## Engineering Design Notes

### Why Dagster over Airflow?

Dagster's asset-based paradigm is a better fit for data pipelines:
- Assets represent data artifacts, not tasks
- Built-in lineage and observability
- Sensors enable event-driven execution
- Modern Python-first API

### Why ChromaDB over Pinecone/Weaviate?

Local-first development with zero configuration:
- Persistent storage without external services
- No API keys or cloud dependencies
- Metadata filtering for targeted retrieval
- Easy to swap for managed solution in production

### Why Groq over OpenAI?

Speed and cost efficiency:
- 10x faster inference via LPU architecture
- Generous free tier for development
- Open-source models (Llama 3.3)
- Simple API compatibility

### Why Local Embeddings?

Privacy and cost control:
- No data leaves your infrastructure
- Zero recurring API costs
- Fast enough for real-time (22MB model)
- Easy to upgrade to larger models if needed

---

## Configuration

### Environment Variables (.env)

```bash
GROQ_API_KEY=your_key           # Required
GROQ_MODEL=llama-3.3-70b-versatile
MAX_TOKENS=512
TEMPERATURE=0.2
```

### Pipeline Settings (config.py)

```python
CHUNK_SIZE = 1000      # Characters per chunk
CHUNK_OVERLAP = 200    # Overlap for context continuity
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
```

---

## Commands

```bash
# Run evaluation suite
python scripts/evaluate.py

# Inspect database contents
python scripts/inspect_db.py

# Test all components
python scripts/test_components.py

# View query logs
cat data/logs/queries.jsonl | jq
```

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| GROQ_API_KEY not set | Add key to `.env` file |
| Collection not found | Run Dagster pipeline first |
| No PDFs found | Add PDFs to `data/source_pdfs/` |
| Model deprecated | Update GROQ_MODEL in `.env` |
| Slow embedding | Normal on first run (downloads 22MB model) |

---

## License

MIT License - Free for personal and commercial use.
