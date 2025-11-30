"""Configuration for the AI Knowledge Pipeline."""
import os
from pathlib import Path

# Project root directory
PROJECT_ROOT = Path(__file__).parent.parent.absolute()

# Directories
SOURCE_DOCS_DIR = PROJECT_ROOT / "data" / "source_pdfs"
CHROMA_DB_DIR = PROJECT_ROOT / "data" / "chroma_db"
LOG_DIR = PROJECT_ROOT / "data" / "logs"

# Ensure directories exist
SOURCE_DOCS_DIR.mkdir(parents=True, exist_ok=True)
CHROMA_DB_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

# Text splitting parameters
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200

# Embedding model
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

# ChromaDB collection name
COLLECTION_NAME = "knowledge_base"

# Supported file extensions
SUPPORTED_EXTENSIONS = {".pdf"}
