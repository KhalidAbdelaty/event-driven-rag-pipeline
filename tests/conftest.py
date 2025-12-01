"""
Pytest configuration and fixtures
"""

import pytest
from pathlib import Path
import tempfile
import shutil


@pytest.fixture
def temp_dir():
    """Create a temporary directory for tests."""
    temp_path = Path(tempfile.mkdtemp())
    yield temp_path
    shutil.rmtree(temp_path, ignore_errors=True)


@pytest.fixture
def sample_pdf_path(temp_dir):
    """Provide path to a sample PDF (doesn't actually create it)."""
    return temp_dir / "sample.pdf"


@pytest.fixture
def sample_text():
    """Provide sample text for testing."""
    return """
    Item 1A. Risk Factors

    The company faces various risks including market volatility,
    competition, and regulatory changes.

    PART I

    Financial Information

    The total revenue for 2024 was $100 million.
    """


@pytest.fixture
def sample_documents():
    """Provide sample documents for testing."""
    return [
        {
            "filename": "test.pdf",
            "doc_id": "abc123",
            "page_number": 1,
            "content": "This is page 1 content.",
            "total_pages": 3,
            "section": "Introduction"
        },
        {
            "filename": "test.pdf",
            "doc_id": "abc123",
            "page_number": 2,
            "content": "This is page 2 content with more details.",
            "total_pages": 3,
            "section": "Details"
        }
    ]


@pytest.fixture
def sample_chunks():
    """Provide sample text chunks for testing."""
    return [
        {
            "text": "This is chunk 1",
            "chunk_id": "chunk_id_1",
            "metadata": {
                "source": "test.pdf",
                "doc_id": "abc123",
                "page_number": 1,
                "total_pages": 3,
                "section": "Introduction",
                "chunk_in_page": 0
            }
        },
        {
            "text": "This is chunk 2",
            "chunk_id": "chunk_id_2",
            "metadata": {
                "source": "test.pdf",
                "doc_id": "abc123",
                "page_number": 1,
                "total_pages": 3,
                "section": "Introduction",
                "chunk_in_page": 1
            }
        }
    ]


@pytest.fixture(autouse=True)
def reset_environment(monkeypatch):
    """Reset environment variables for each test."""
    # Set test environment variables
    monkeypatch.setenv("GROQ_API_KEY", "test_key")
    monkeypatch.setenv("GROQ_MODEL", "test-model")
