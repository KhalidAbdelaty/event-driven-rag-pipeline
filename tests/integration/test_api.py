"""
Integration tests for FastAPI application
"""

import pytest
from fastapi.testclient import TestClient
from pathlib import Path
import sys

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from api.main import app


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


class TestHealthEndpoints:
    """Tests for health check endpoints."""

    def test_root_endpoint(self, client):
        """Test root endpoint returns API info."""
        response = client.get("/")
        assert response.status_code == 200

        data = response.json()
        assert "message" in data
        assert "version" in data
        assert data["version"] == "1.0.0"

    def test_health_check(self, client):
        """Test health check endpoint."""
        response = client.get("/health")
        assert response.status_code == 200

        data = response.json()
        assert "status" in data
        assert "database_connected" in data
        assert "llm_configured" in data
        assert "cache_enabled" in data


class TestQueryEndpoint:
    """Tests for query endpoint."""

    def test_query_validation_short(self, client):
        """Test query validation rejects short queries."""
        response = client.post("/query", json={
            "question": "ab",  # Too short
            "k": 5
        })
        assert response.status_code == 422  # Validation error

    def test_query_validation_long(self, client):
        """Test query validation rejects long queries."""
        response = client.post("/query", json={
            "question": "a" * 1001,  # Too long
            "k": 5
        })
        assert response.status_code == 422

    def test_query_validation_k_range(self, client):
        """Test k parameter validation."""
        # k too small
        response = client.post("/query", json={
            "question": "What is the revenue?",
            "k": 0
        })
        assert response.status_code == 422

        # k too large
        response = client.post("/query", json={
            "question": "What is the revenue?",
            "k": 21
        })
        assert response.status_code == 422

    def test_query_valid_request_format(self, client):
        """Test valid query request format."""
        response = client.post("/query", json={
            "question": "What is the revenue?",
            "k": 5,
            "detailed": False
        })

        # Should either return 404 (no docs) or 503 (db not available) or 200 (success)
        assert response.status_code in [200, 404, 503]


class TestDocumentEndpoints:
    """Tests for document management endpoints."""

    def test_list_documents(self, client):
        """Test listing documents."""
        response = client.get("/documents")

        # Should either return 200 or 503 (if db not available)
        assert response.status_code in [200, 503]

        if response.status_code == 200:
            data = response.json()
            assert "documents" in data
            assert "total_documents" in data
            assert "total_chunks" in data
            assert isinstance(data["documents"], list)

    def test_delete_document_validation(self, client):
        """Test document deletion validation."""
        # Invalid filename (not PDF)
        response = client.delete("/documents/test.txt")
        assert response.status_code in [400, 503]

        # Path traversal attempt
        response = client.delete("/documents/../../../etc/passwd.pdf")
        assert response.status_code in [400, 503]

    def test_upload_validation_non_pdf(self, client):
        """Test upload rejects non-PDF files."""
        files = {
            'file': ('test.txt', b'test content', 'text/plain')
        }
        response = client.post("/documents/upload", files=files)
        assert response.status_code == 400

        data = response.json()
        assert "PDF" in data["detail"]


class TestCacheEndpoints:
    """Tests for cache management endpoints."""

    def test_cache_stats(self, client):
        """Test cache statistics endpoint."""
        response = client.get("/cache/stats")
        assert response.status_code == 200

        data = response.json()
        assert "enabled" in data

    def test_clear_cache(self, client):
        """Test cache clearing."""
        response = client.delete("/cache")
        assert response.status_code in [200, 500]  # Might fail if Redis not available

        if response.status_code == 200:
            data = response.json()
            assert data["status"] == "success"


class TestAPIDocumentation:
    """Tests for API documentation."""

    def test_openapi_schema(self, client):
        """Test OpenAPI schema is available."""
        response = client.get("/openapi.json")
        assert response.status_code == 200

        schema = response.json()
        assert "openapi" in schema
        assert "info" in schema
        assert "paths" in schema

    def test_swagger_ui(self, client):
        """Test Swagger UI is accessible."""
        response = client.get("/docs")
        assert response.status_code == 200

    def test_redoc_ui(self, client):
        """Test ReDoc UI is accessible."""
        response = client.get("/redoc")
        assert response.status_code == 200


class TestErrorHandling:
    """Tests for error handling."""

    def test_404_for_invalid_endpoint(self, client):
        """Test 404 for non-existent endpoints."""
        response = client.get("/nonexistent")
        assert response.status_code == 404

    def test_method_not_allowed(self, client):
        """Test 405 for wrong HTTP method."""
        response = client.post("/health")  # Health is GET only
        assert response.status_code == 405
