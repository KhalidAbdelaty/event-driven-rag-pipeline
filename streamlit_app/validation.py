"""
Input validation and sanitization utilities
Prevents injection attacks and validates user input
"""

import re
from typing import Optional


class InputValidator:
    """Validates and sanitizes user inputs."""

    # Maximum query length to prevent abuse
    MAX_QUERY_LENGTH = 1000

    # Minimum query length
    MIN_QUERY_LENGTH = 3

    # Allowed characters pattern (alphanumeric + common punctuation)
    ALLOWED_PATTERN = re.compile(r'^[\w\s\.,!?\-\'\"@#$%&()\[\]:;]+$', re.UNICODE)

    # Dangerous patterns that could indicate injection attempts
    DANGEROUS_PATTERNS = [
        r'<script',
        r'javascript:',
        r'onerror=',
        r'onclick=',
        r'<iframe',
        r'eval\(',
        r'exec\(',
    ]

    @classmethod
    def sanitize_query(cls, query: str) -> Optional[str]:
        """
        Sanitize and validate a user query.

        Args:
            query: User input query string

        Returns:
            Sanitized query string or None if invalid

        Raises:
            ValueError: If query is invalid
        """
        if not query or not isinstance(query, str):
            raise ValueError("Query must be a non-empty string")

        # Strip whitespace
        query = query.strip()

        # Check length
        if len(query) < cls.MIN_QUERY_LENGTH:
            raise ValueError(f"Query must be at least {cls.MIN_QUERY_LENGTH} characters long")

        if len(query) > cls.MAX_QUERY_LENGTH:
            raise ValueError(f"Query must be at most {cls.MAX_QUERY_LENGTH} characters long")

        # Check for dangerous patterns
        query_lower = query.lower()
        for pattern in cls.DANGEROUS_PATTERNS:
            if re.search(pattern, query_lower, re.IGNORECASE):
                raise ValueError("Query contains potentially dangerous content")

        # Basic HTML escaping (convert < > to &lt; &gt;)
        query = query.replace('<', '&lt;').replace('>', '&gt;')

        return query

    @classmethod
    def validate_k(cls, k: int) -> int:
        """
        Validate the number of results to retrieve.

        Args:
            k: Number of results

        Returns:
            Validated k value

        Raises:
            ValueError: If k is invalid
        """
        if not isinstance(k, int):
            raise ValueError("k must be an integer")

        if k < 1:
            raise ValueError("k must be at least 1")

        if k > 20:
            raise ValueError("k must be at most 20")

        return k

    @classmethod
    def validate_filename(cls, filename: str) -> str:
        """
        Validate and sanitize a filename.

        Args:
            filename: Filename to validate

        Returns:
            Sanitized filename

        Raises:
            ValueError: If filename is invalid
        """
        if not filename or not isinstance(filename, str):
            raise ValueError("Filename must be a non-empty string")

        # Remove any path traversal attempts
        filename = filename.replace('..', '').replace('/', '').replace('\\', '')

        # Only allow alphanumeric, dots, dashes, underscores
        if not re.match(r'^[\w\-. ]+$', filename):
            raise ValueError("Filename contains invalid characters")

        # Must end with .pdf
        if not filename.lower().endswith('.pdf'):
            raise ValueError("Only PDF files are allowed")

        return filename

    @classmethod
    def sanitize_html(cls, text: str) -> str:
        """
        Escape HTML special characters.

        Args:
            text: Text to sanitize

        Returns:
            HTML-escaped text
        """
        if not text:
            return ""

        replacements = {
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#x27;',
            '/': '&#x2F;',
        }

        for char, escaped in replacements.items():
            text = text.replace(char, escaped)

        return text
