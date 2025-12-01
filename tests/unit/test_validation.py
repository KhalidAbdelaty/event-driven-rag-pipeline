"""
Unit tests for input validation
"""

import pytest
from streamlit_app.validation import InputValidator


class TestQuerySanitization:
    """Tests for query sanitization."""

    def test_valid_query(self):
        """Valid query should be sanitized successfully."""
        query = "What was the revenue in 2024?"
        result = InputValidator.sanitize_query(query)
        assert result == query

    def test_query_whitespace_stripping(self):
        """Leading/trailing whitespace should be stripped."""
        query = "  What was the revenue?  "
        result = InputValidator.sanitize_query(query)
        assert result == "What was the revenue?"

    def test_query_too_short(self):
        """Query shorter than minimum length should raise error."""
        with pytest.raises(ValueError, match="at least"):
            InputValidator.sanitize_query("ab")

    def test_query_too_long(self):
        """Query longer than maximum length should raise error."""
        long_query = "a" * 1001
        with pytest.raises(ValueError, match="at most"):
            InputValidator.sanitize_query(long_query)

    def test_empty_query(self):
        """Empty query should raise error."""
        with pytest.raises(ValueError):
            InputValidator.sanitize_query("")

    def test_non_string_query(self):
        """Non-string query should raise error."""
        with pytest.raises(ValueError):
            InputValidator.sanitize_query(123)

    def test_dangerous_script_tag(self):
        """Query with <script> tag should raise error."""
        with pytest.raises(ValueError, match="dangerous"):
            InputValidator.sanitize_query("<script>alert('xss')</script>")

    def test_dangerous_javascript(self):
        """Query with javascript: should raise error."""
        with pytest.raises(ValueError, match="dangerous"):
            InputValidator.sanitize_query("javascript:alert('xss')")

    def test_dangerous_onerror(self):
        """Query with onerror= should raise error."""
        with pytest.raises(ValueError, match="dangerous"):
            InputValidator.sanitize_query("img src=x onerror=alert('xss')")

    def test_dangerous_iframe(self):
        """Query with <iframe> should raise error."""
        with pytest.raises(ValueError, match="dangerous"):
            InputValidator.sanitize_query("<iframe src='evil.com'></iframe>")

    def test_html_escape(self):
        """HTML special characters should be escaped."""
        query = "What is 2 < 3 and 5 > 4?"
        result = InputValidator.sanitize_query(query)
        assert "&lt;" in result
        assert "&gt;" in result


class TestKValidation:
    """Tests for k parameter validation."""

    def test_valid_k(self):
        """Valid k should pass validation."""
        assert InputValidator.validate_k(5) == 5
        assert InputValidator.validate_k(1) == 1
        assert InputValidator.validate_k(20) == 20

    def test_k_too_small(self):
        """k less than 1 should raise error."""
        with pytest.raises(ValueError, match="at least 1"):
            InputValidator.validate_k(0)

    def test_k_too_large(self):
        """k greater than 20 should raise error."""
        with pytest.raises(ValueError, match="at most 20"):
            InputValidator.validate_k(21)

    def test_k_non_integer(self):
        """Non-integer k should raise error."""
        with pytest.raises(ValueError, match="must be an integer"):
            InputValidator.validate_k(5.5)

        with pytest.raises(ValueError, match="must be an integer"):
            InputValidator.validate_k("5")


class TestFilenameValidation:
    """Tests for filename validation."""

    def test_valid_filename(self):
        """Valid PDF filename should pass."""
        filename = "document.pdf"
        result = InputValidator.validate_filename(filename)
        assert result == filename

    def test_filename_with_spaces(self):
        """Filename with spaces should be valid."""
        filename = "my document.pdf"
        result = InputValidator.validate_filename(filename)
        assert result == filename

    def test_filename_with_underscores(self):
        """Filename with underscores should be valid."""
        filename = "my_document.pdf"
        result = InputValidator.validate_filename(filename)
        assert result == filename

    def test_filename_with_dashes(self):
        """Filename with dashes should be valid."""
        filename = "my-document.pdf"
        result = InputValidator.validate_filename(filename)
        assert result == filename

    def test_filename_path_traversal(self):
        """Path traversal attempts should be removed."""
        filename = "../../../etc/passwd.pdf"
        result = InputValidator.validate_filename(filename)
        assert ".." not in result
        assert "/" not in result

    def test_filename_without_pdf_extension(self):
        """Filename without .pdf extension should raise error."""
        with pytest.raises(ValueError, match="Only PDF files"):
            InputValidator.validate_filename("document.txt")

    def test_filename_with_invalid_characters(self):
        """Filename with invalid characters should raise error."""
        with pytest.raises(ValueError, match="invalid characters"):
            InputValidator.validate_filename("document<>.pdf")

    def test_empty_filename(self):
        """Empty filename should raise error."""
        with pytest.raises(ValueError):
            InputValidator.validate_filename("")


class TestHTMLSanitization:
    """Tests for HTML sanitization."""

    def test_sanitize_ampersand(self):
        """Ampersand should be escaped."""
        result = InputValidator.sanitize_html("Tom & Jerry")
        assert result == "Tom &amp; Jerry"

    def test_sanitize_less_than(self):
        """Less than should be escaped."""
        result = InputValidator.sanitize_html("2 < 3")
        assert result == "2 &lt; 3"

    def test_sanitize_greater_than(self):
        """Greater than should be escaped."""
        result = InputValidator.sanitize_html("5 > 4")
        assert result == "5 &gt; 4"

    def test_sanitize_quotes(self):
        """Quotes should be escaped."""
        result = InputValidator.sanitize_html('Say "hello"')
        assert "&quot;" in result

    def test_sanitize_single_quote(self):
        """Single quotes should be escaped."""
        result = InputValidator.sanitize_html("It's working")
        assert "&#x27;" in result

    def test_sanitize_slash(self):
        """Forward slash should be escaped."""
        result = InputValidator.sanitize_html("path/to/file")
        assert "&#x2F;" in result

    def test_sanitize_empty_string(self):
        """Empty string should return empty string."""
        result = InputValidator.sanitize_html("")
        assert result == ""

    def test_sanitize_none(self):
        """None should return empty string."""
        result = InputValidator.sanitize_html(None)
        assert result == ""
