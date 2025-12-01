"""
Unit tests for Dagster assets
"""

import pytest
from pathlib import Path
from dagster_pipeline.assets import (
    generate_chunk_id,
    extract_section,
    PDFProcessingError,
    EmbeddingGenerationError,
    DatabaseError
)


class TestChunkIDGeneration:
    """Tests for chunk ID generation."""

    def test_chunk_id_stability(self):
        """Chunk IDs should be deterministic."""
        id1 = generate_chunk_id("doc.pdf", 1, 0)
        id2 = generate_chunk_id("doc.pdf", 1, 0)
        assert id1 == id2

    def test_chunk_id_uniqueness_by_page(self):
        """Different pages should have different IDs."""
        id1 = generate_chunk_id("doc.pdf", 1, 0)
        id2 = generate_chunk_id("doc.pdf", 2, 0)
        assert id1 != id2

    def test_chunk_id_uniqueness_by_chunk_index(self):
        """Different chunks on same page should have different IDs."""
        id1 = generate_chunk_id("doc.pdf", 1, 0)
        id2 = generate_chunk_id("doc.pdf", 1, 1)
        assert id1 != id2

    def test_chunk_id_uniqueness_by_document(self):
        """Different documents should have different IDs."""
        id1 = generate_chunk_id("doc1.pdf", 1, 0)
        id2 = generate_chunk_id("doc2.pdf", 1, 0)
        assert id1 != id2

    def test_chunk_id_length(self):
        """Chunk IDs should be 16 characters (MD5 truncated)."""
        chunk_id = generate_chunk_id("doc.pdf", 1, 0)
        assert len(chunk_id) == 16

    def test_chunk_id_format(self):
        """Chunk IDs should be hexadecimal."""
        chunk_id = generate_chunk_id("doc.pdf", 1, 0)
        assert all(c in '0123456789abcdef' for c in chunk_id)


class TestSectionExtraction:
    """Tests for section heading extraction."""

    def test_sec10k_item_extraction(self):
        """Should extract SEC 10-K item headings."""
        text = "Item 1A. Risk Factors\n\nSome content about risks..."
        section = extract_section(text)
        assert section is not None
        assert "Risk Factors" in section

    def test_part_header_extraction(self):
        """Should extract PART headers."""
        text = "PART I\n\nFinancial Information"
        section = extract_section(text)
        assert section is not None
        assert "PART" in section

    def test_all_caps_heading_extraction(self):
        """Should extract all-caps headings."""
        text = "EXECUTIVE SUMMARY\n\nThis is the summary..."
        section = extract_section(text)
        assert section is not None
        assert "EXECUTIVE" in section

    def test_major_section_extraction(self):
        """Should extract major sections like BUSINESS, RISK, etc."""
        text = "BUSINESS OVERVIEW\n\nDescription of the business..."
        section = extract_section(text)
        assert section is not None

    def test_no_section_found(self):
        """Should return None if no section found."""
        text = "This is just regular paragraph text without any headings."
        section = extract_section(text)
        assert section is None

    def test_section_truncation(self):
        """Should truncate long headings to 80 characters."""
        long_heading = "A" * 100
        text = f"{long_heading}\n\nSome content..."
        section = extract_section(text)
        if section:
            assert len(section) <= 80

    def test_empty_text(self):
        """Should handle empty text."""
        section = extract_section("")
        assert section is None


class TestCustomExceptions:
    """Tests for custom exception classes."""

    def test_pdf_processing_error(self):
        """PDFProcessingError should be raisable."""
        with pytest.raises(PDFProcessingError):
            raise PDFProcessingError("Test error")

    def test_embedding_generation_error(self):
        """EmbeddingGenerationError should be raisable."""
        with pytest.raises(EmbeddingGenerationError):
            raise EmbeddingGenerationError("Test error")

    def test_database_error(self):
        """DatabaseError should be raisable."""
        with pytest.raises(DatabaseError):
            raise DatabaseError("Test error")

    def test_exception_inheritance(self):
        """Custom exceptions should inherit from Exception."""
        assert issubclass(PDFProcessingError, Exception)
        assert issubclass(EmbeddingGenerationError, Exception)
        assert issubclass(DatabaseError, Exception)
