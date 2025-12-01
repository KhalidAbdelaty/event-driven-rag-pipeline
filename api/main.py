"""
FastAPI Application for Knowledge Pipeline
Provides RESTful API for document management and querying
"""

from fastapi import FastAPI, HTTPException, UploadFile, File, Depends, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, validator
from typing import List, Optional
from pathlib import Path
import chromadb
from groq import Groq
import os
import time
from dotenv import load_dotenv

# Import from project modules
import sys
sys.path.append(str(Path(__file__).parent.parent))

from dagster_pipeline.config import CHROMA_DB_DIR, COLLECTION_NAME, SOURCE_DOCS_DIR
from streamlit_app.cache import get_cache
from streamlit_app.validation import InputValidator

load_dotenv()

# App configuration
app = FastAPI(
    title="Knowledge Pipeline API",
    description="RESTful API for document management and intelligent Q&A",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
MAX_TOKENS = int(os.getenv("MAX_TOKENS", 512))
TEMPERATURE = float(os.getenv("TEMPERATURE", 0.2))


# Pydantic Models
class QueryRequest(BaseModel):
    """Request model for queries."""
    question: str = Field(..., min_length=3, max_length=1000, description="User question")
    k: int = Field(5, ge=1, le=20, description="Number of results to retrieve")
    detailed: bool = Field(False, description="Return detailed answer")

    @validator('question')
    def validate_question(cls, v):
        """Validate and sanitize question."""
        return InputValidator.sanitize_query(v)


class QueryResponse(BaseModel):
    """Response model for queries."""
    answer: str
    sources: List[dict]
    latency: float
    cached: bool = False


class DocumentInfo(BaseModel):
    """Document information model."""
    filename: str
    chunks: int
    pages: Optional[int] = None


class DocumentListResponse(BaseModel):
    """Response model for document list."""
    documents: List[DocumentInfo]
    total_documents: int
    total_chunks: int


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    database_connected: bool
    llm_configured: bool
    cache_enabled: bool
    total_chunks: int


# Dependencies
def get_db_collection():
    """Get ChromaDB collection."""
    try:
        client = chromadb.PersistentClient(path=str(CHROMA_DB_DIR))
        collection = client.get_collection(name=COLLECTION_NAME)
        return collection
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database not available: {str(e)}"
        )


def get_llm():
    """Get Groq LLM client."""
    if not GROQ_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LLM not configured (missing GROQ_API_KEY)"
        )
    return Groq(api_key=GROQ_API_KEY)


# Endpoints

@app.get("/", tags=["root"])
async def root():
    """Root endpoint."""
    return {
        "message": "Knowledge Pipeline API",
        "version": "1.0.0",
        "docs": "/docs"
    }


@app.get("/health", response_model=HealthResponse, tags=["health"])
async def health_check():
    """
    Health check endpoint.
    Returns status of all system components.
    """
    # Check database
    db_connected = False
    total_chunks = 0
    try:
        collection = get_db_collection()
        db_connected = True
        total_chunks = collection.count()
    except:
        pass

    # Check LLM
    llm_configured = bool(GROQ_API_KEY)

    # Check cache
    cache = get_cache()
    cache_enabled = cache.enabled

    return HealthResponse(
        status="healthy" if db_connected and llm_configured else "degraded",
        database_connected=db_connected,
        llm_configured=llm_configured,
        cache_enabled=cache_enabled,
        total_chunks=total_chunks
    )


@app.post("/query", response_model=QueryResponse, tags=["query"])
async def query(
    request: QueryRequest,
    collection=Depends(get_db_collection),
    llm=Depends(get_llm)
):
    """
    Query the knowledge base.

    Args:
        request: Query request with question and parameters

    Returns:
        Answer with sources and metadata
    """
    # Check cache
    cache = get_cache()
    cached_result = cache.get(request.question, request.k)

    if cached_result:
        return QueryResponse(
            answer=cached_result.get("answer", ""),
            sources=cached_result.get("sources", []),
            latency=cached_result.get("latency", 0),
            cached=True
        )

    # Perform search
    try:
        start_time = time.time()

        # Vector search
        results = collection.query(
            query_texts=[request.question],
            n_results=request.k
        )

        docs = results["documents"][0]
        metas = results["metadatas"][0]

        if not docs:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No relevant documents found"
            )

        # Build sources
        sources = []
        seen_pages = set()
        for meta in metas:
            page = meta.get("page_number", "?")
            if page not in seen_pages:
                sources.append({
                    "page": page,
                    "file": meta.get("source", ""),
                    "section": meta.get("section")
                })
                seen_pages.add(page)

        # Build context
        context = "\n\n".join(docs)

        # Generate answer
        page_list = ", ".join([f"Page {s['page']}" for s in sources[:5]])
        style = "Provide a detailed answer with specific facts and figures." if request.detailed else "Be concise. Use bullet points for lists."

        prompt = f"""You are a precise assistant. Answer using ONLY the context below.

CONTEXT (from {page_list}):
{context}

QUESTION: {request.question}

INSTRUCTIONS:
- {style}
- DO NOT mention page numbers - sources are shown separately
- Use exact figures from the context
- If not found, say "This information is not in the provided documents"
"""

        response = llm.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=MAX_TOKENS if not request.detailed else 768,
            temperature=TEMPERATURE
        )

        answer = response.choices[0].message.content
        latency = time.time() - start_time

        result = {
            "answer": answer,
            "sources": sources,
            "latency": latency
        }

        # Cache the result
        cache.set(request.question, request.k, result, ttl=3600)

        return QueryResponse(**result, cached=False)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Query failed: {str(e)}"
        )


@app.get("/documents", response_model=DocumentListResponse, tags=["documents"])
async def list_documents(collection=Depends(get_db_collection)):
    """
    List all indexed documents.

    Returns:
        List of documents with metadata
    """
    try:
        # Get all document metadata
        results = collection.get(include=["metadatas"])
        metadatas = results["metadatas"]

        # Group by document
        doc_stats = {}
        for meta in metadatas:
            source = meta.get("source", "unknown")
            if source not in doc_stats:
                doc_stats[source] = {
                    "chunks": 0,
                    "pages": set()
                }

            doc_stats[source]["chunks"] += 1
            page = meta.get("page_number")
            if page:
                doc_stats[source]["pages"].add(page)

        # Build response
        documents = []
        for filename, stats in doc_stats.items():
            documents.append(DocumentInfo(
                filename=filename,
                chunks=stats["chunks"],
                pages=len(stats["pages"]) if stats["pages"] else None
            ))

        return DocumentListResponse(
            documents=documents,
            total_documents=len(documents),
            total_chunks=collection.count()
        )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list documents: {str(e)}"
        )


@app.delete("/documents/{filename}", tags=["documents"])
async def delete_document(filename: str, collection=Depends(get_db_collection)):
    """
    Delete a document and its vectors from the database.

    Args:
        filename: Name of the document to delete

    Returns:
        Deletion status
    """
    try:
        # Validate filename
        filename = InputValidator.validate_filename(filename)

        # Delete from ChromaDB
        collection.delete(where={"source": filename})

        # Delete PDF file if exists
        pdf_path = Path(SOURCE_DOCS_DIR) / filename
        if pdf_path.exists():
            pdf_path.unlink()

        return {
            "status": "success",
            "message": f"Deleted {filename}",
            "filename": filename
        }

    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete document: {str(e)}"
        )


@app.post("/documents/upload", tags=["documents"])
async def upload_document(file: UploadFile = File(...)):
    """
    Upload a PDF document for indexing.

    Args:
        file: PDF file to upload

    Returns:
        Upload status
    """
    try:
        # Validate file type
        if not file.filename.endswith('.pdf'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only PDF files are allowed"
            )

        # Validate filename
        filename = InputValidator.validate_filename(file.filename)

        # Save file
        file_path = Path(SOURCE_DOCS_DIR) / filename

        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)

        return {
            "status": "success",
            "message": f"Uploaded {filename}. Pipeline will process it within 60 seconds.",
            "filename": filename,
            "size": len(content)
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Upload failed: {str(e)}"
        )


@app.delete("/cache", tags=["cache"])
async def clear_cache():
    """Clear all cached queries."""
    try:
        cache = get_cache()
        cache.invalidate_all()

        return {
            "status": "success",
            "message": "Cache cleared"
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to clear cache: {str(e)}"
        )


@app.get("/cache/stats", tags=["cache"])
async def cache_stats():
    """Get cache statistics."""
    cache = get_cache()
    return cache.get_stats()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
