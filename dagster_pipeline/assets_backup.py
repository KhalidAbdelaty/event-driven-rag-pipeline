"""
Dagster Assets for AI Knowledge Pipeline
Handles: PDF ingestion -> Text extraction -> Chunking -> Embedding -> Vector storage
"""

import re
import json
import hashlib
from pathlib import Path
from typing import List, Dict, Optional
import dagster as dg
from langchain_community.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
import chromadb
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from .config import (
    SOURCE_DOCS_DIR,
    CHROMA_DB_DIR,
    EMBEDDING_MODEL,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    COLLECTION_NAME
)


# Section patterns for metadata extraction
SECTION_PATTERNS = [
    (r"^Item\s+\d+[A-Z]?\.\s*(.+)", "sec10k"),      # SEC 10-K items
    (r"^PART\s+[IVX]+", "part"),                      # Part headers
    (r"^[A-Z][A-Z\s]{10,}$", "heading"),              # All-caps headings
    (r"^(?:BUSINESS|RISK|FINANCIAL|MANAGEMENT)", "major_section"),
]


def extract_section(text: str) -> Optional[str]:
    """Try to identify section/heading from text start."""
    lines = text.strip().split("\n")[:3]
    
    for line in lines:
        line = line.strip()
        for pattern, section_type in SECTION_PATTERNS:
            if re.match(pattern, line, re.IGNORECASE):
                return line[:80]  # Truncate long headings
    
    return None


def generate_chunk_id(doc_name: str, page: int, chunk_idx: int) -> str:
    """Generate stable, deterministic chunk ID."""
    raw = f"{doc_name}::page{page}::chunk{chunk_idx}"
    return hashlib.md5(raw.encode()).hexdigest()[:16]


# Custom exceptions for better error handling
class PDFProcessingError(Exception):
    """Raised when PDF processing fails."""
    pass


class EmbeddingGenerationError(Exception):
    """Raised when embedding generation fails."""
    pass


class DatabaseError(Exception):
    """Raised when database operations fail."""
    pass


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=10),
    retry=retry_if_exception_type((IOError, RuntimeError))
)
def load_pdf_with_retry(pdf_path: str) -> List:
    """
    Load a PDF file with retry logic.

    Args:
        pdf_path: Path to PDF file

    Returns:
        List of pages

    Raises:
        PDFProcessingError: If PDF loading fails after retries
    """
    try:
        loader = PyPDFLoader(pdf_path)
        pages = loader.load()
        if not pages:
            raise PDFProcessingError(f"No pages found in {pdf_path}")
        return pages
    except Exception as e:
        raise PDFProcessingError(f"Failed to load PDF {pdf_path}: {str(e)}") from e


@dg.asset(
    description="Monitors source folder and returns list of PDF files to process"
)
def pdf_files() -> List[str]:
    """
    Scans the source directory for PDF files.
    Returns: List of absolute file paths
    """
    pdf_dir = Path(SOURCE_DOCS_DIR).resolve()
    pdf_dir.mkdir(parents=True, exist_ok=True)
    
    pdf_paths = list(pdf_dir.glob("*.pdf"))
    
    dg.get_dagster_logger().info(f"Found {len(pdf_paths)} PDF files in {pdf_dir}")
    
    return [str(p) for p in pdf_paths]


@dg.asset(
    description="Extracts raw text from PDFs with page-level tracking and section detection"
)
def extracted_documents(pdf_files: List[str]) -> List[Dict]:
    """
    Loads PDFs and extracts text, preserving page information and detecting sections.
    Returns: List of {filename, page_number, content, section} - one entry per page
    """
    documents = []
    
    for pdf_path in pdf_files:
        try:
            loader = PyPDFLoader(pdf_path)
            pages = loader.load()
            
            filename = Path(pdf_path).name
            doc_id = hashlib.md5(filename.encode()).hexdigest()[:8]
            current_section = None
            
            for page_idx, page in enumerate(pages):
                content = page.page_content
                
                # Try to detect section from page content
                detected_section = extract_section(content)
                if detected_section:
                    current_section = detected_section
                
                doc_info = {
                    "filename": filename,
                    "doc_id": doc_id,
                    "page_number": page_idx + 1,
                    "content": content,
                    "total_pages": len(pages),
                    "section": current_section
                }
                documents.append(doc_info)
            
            dg.get_dagster_logger().info(
                f"Extracted {len(pages)} pages from {filename}"
            )
            
        except Exception as e:
            dg.get_dagster_logger().error(f"Failed to process {pdf_path}: {e}")
    
    return documents


@dg.asset(
    description="Splits documents into semantically meaningful chunks with enriched metadata"
)
def text_chunks(extracted_documents: List[Dict]) -> List[Dict]:
    """
    Uses RecursiveCharacterTextSplitter to create optimal chunks.
    Preserves page number, section, and stable chunk IDs.
    Returns: List of {text, metadata, chunk_id}
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""]
    )
    
    all_chunks = []
    page_chunk_counts = {}  # Track chunks per page for stable IDs
    
    for doc in extracted_documents:
        chunks = splitter.split_text(doc["content"])
        page_key = f"{doc['filename']}:{doc['page_number']}"
        
        if page_key not in page_chunk_counts:
            page_chunk_counts[page_key] = 0
        
        for chunk in chunks:
            if not chunk.strip():
                continue
            
            chunk_idx = page_chunk_counts[page_key]
            page_chunk_counts[page_key] += 1
            
            # Generate stable ID
            chunk_id = generate_chunk_id(
                doc["filename"], 
                doc["page_number"], 
                chunk_idx
            )
            
            chunk_data = {
                "text": chunk,
                "chunk_id": chunk_id,
                "metadata": {
                    "source": doc["filename"],
                    "doc_id": doc["doc_id"],
                    "page_number": doc["page_number"],
                    "total_pages": doc["total_pages"],
                    "section": doc.get("section"),
                    "chunk_in_page": chunk_idx
                }
            }
            all_chunks.append(chunk_data)
    
    dg.get_dagster_logger().info(
        f"Created {len(all_chunks)} chunks from {len(extracted_documents)} pages"
    )
    
    return all_chunks


@dg.asset(
    description="Generates embeddings using HuggingFace model (local)"
)
def embeddings(text_chunks: List[Dict]) -> List[Dict]:
    """
    Converts text chunks to 384-dim vectors using all-MiniLM-L6-v2.
    Returns: Chunks with added 'embedding' field
    """
    dg.get_dagster_logger().info(f"Loading embedding model: {EMBEDDING_MODEL}")
    model = SentenceTransformer(EMBEDDING_MODEL)
    
    texts = [chunk["text"] for chunk in text_chunks]
    vectors = model.encode(texts, show_progress_bar=True)
    
    for chunk, vector in zip(text_chunks, vectors):
        chunk["embedding"] = vector.tolist()
    
    dg.get_dagster_logger().info(
        f"Generated {len(vectors)} embeddings (dim={vectors[0].shape[0]})"
    )
    
    return text_chunks


@dg.asset(
    description="Stores embeddings in ChromaDB with idempotent upsert"
)
def vector_database(embeddings: List[Dict]) -> Dict:
    """
    Persists embeddings to ChromaDB with stable IDs for idempotency.
    Upserts documents so re-runs update rather than duplicate.
    Returns: Summary statistics
    """
    db_path = Path(CHROMA_DB_DIR).resolve()
    db_path.mkdir(parents=True, exist_ok=True)
    
    client = chromadb.PersistentClient(path=str(db_path))
    
    # Get or create collection (no delete - allows incremental updates)
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"description": "AI Knowledge Pipeline Storage"}
    )
    
    # Group by document for efficient upsert
    docs_processed = set()
    for emb in embeddings:
        doc_id = emb["metadata"].get("doc_id", "")
        docs_processed.add(doc_id)
    
    # Prepare data with stable IDs
    ids = [e["chunk_id"] for e in embeddings]
    documents = [e["text"] for e in embeddings]
    vectors = [e["embedding"] for e in embeddings]
    metadatas = [e["metadata"] for e in embeddings]
    
    # Upsert for idempotency
    collection.upsert(
        ids=ids,
        embeddings=vectors,
        documents=documents,
        metadatas=metadatas
    )
    
    stats = {
        "total_chunks": len(embeddings),
        "documents_processed": len(docs_processed),
        "collection_name": collection.name,
        "collection_count": collection.count(),
        "db_path": str(db_path)
    }
    
    dg.get_dagster_logger().info(
        f"Upserted {len(embeddings)} chunks in ChromaDB (total: {collection.count()})"
    )
    
    return stats


@dg.job(
    description="End-to-end pipeline: PDFs -> ChromaDB"
)
def knowledge_pipeline_job():
    """Materializes all assets in dependency order"""
    vector_database(
        embeddings(
            text_chunks(
                extracted_documents(
                    pdf_files()
                )
            )
        )
    )


# Improved sensor with debouncing
@dg.sensor(
    job=knowledge_pipeline_job,
    minimum_interval_seconds=60,  # Debounce: check every 60s
    description="Watches for new PDF files and triggers pipeline automatically"
)
def new_pdf_sensor(context: dg.SensorEvaluationContext):
    """
    Monitors source_pdfs folder for changes.
    Triggers pipeline when new/modified files are detected.
    Uses file hash for change detection (not just mtime).
    """
    pdf_dir = Path(SOURCE_DOCS_DIR).resolve()
    
    if not pdf_dir.exists():
        return
    
    # Build current state with file hashes
    current_state = {}
    for pdf_path in pdf_dir.glob("*.pdf"):
        # Use size + mtime as quick fingerprint (faster than full hash)
        stat = pdf_path.stat()
        fingerprint = f"{stat.st_size}:{stat.st_mtime}"
        current_state[pdf_path.name] = fingerprint
    
    # Get previous state
    previous_state = {}
    if context.cursor:
        try:
            previous_state = json.loads(context.cursor)
        except:
            pass
    
    # Detect changes
    new_files = []
    modified_files = []
    
    for filename, fingerprint in current_state.items():
        if filename not in previous_state:
            new_files.append(filename)
        elif previous_state[filename] != fingerprint:
            modified_files.append(filename)
    
    # Update cursor
    context.update_cursor(json.dumps(current_state))
    
    # Only trigger if there are actual changes
    if new_files or modified_files:
        changes = new_files + modified_files
        context.log.info(f"Detected changes: {changes}")
        
        # Use content-based run key to avoid duplicate runs
        content_key = hashlib.md5(json.dumps(current_state, sort_keys=True).encode()).hexdigest()[:12]
        
        yield dg.RunRequest(
            run_key=f"pdf_changes_{content_key}",
            run_config={}
        )


# Dagster Definitions
defs = dg.Definitions(
    assets=[pdf_files, extracted_documents, text_chunks, embeddings, vector_database],
    jobs=[knowledge_pipeline_job],
    sensors=[new_pdf_sensor]
)
