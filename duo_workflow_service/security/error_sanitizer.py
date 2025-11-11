"""Utility functions for sanitizing error messages before logging."""

import re


def sanitize_error_message(error_message: str, max_length: int = 200) -> str:
    """Sanitize error messages by removing sensitive information.

    This function removes potentially sensitive patterns from error messages
    before they are logged to internal events. It helps prevent PII, API keys,
    file paths, and other sensitive data from being exposed in logs.

    Args:
        error_message: The error message to sanitize
        max_length: Maximum length of the sanitized message (default: 200)

    Returns:
        A sanitized error message with sensitive patterns redacted and truncated
    """
    if not error_message:
        return error_message

    sanitized = error_message

    # Remove API keys and tokens
    # GitLab personal access tokens (glpat-)
    sanitized = re.sub(r'glpat-[a-zA-Z0-9_-]+', '[REDACTED_TOKEN]', sanitized)
    # OpenAI-style API keys (sk-)
    sanitized = re.sub(r'sk-[a-zA-Z0-9]+', '[REDACTED_API_KEY]', sanitized)
    # Bearer tokens
    sanitized = re.sub(r'Bearer\s+[a-zA-Z0-9_\-\.]+', 'Bearer [REDACTED_TOKEN]', sanitized)

    # Remove file paths
    # Unix-style paths (/home/, /Users/)
    sanitized = re.sub(r'/home/[^\s]+', '[REDACTED_PATH]', sanitized)
    sanitized = re.sub(r'/Users/[^\s]+', '[REDACTED_PATH]', sanitized)

    # Remove connection strings with passwords
    # Pattern: password=something or password:something
    sanitized = re.sub(
        r'password[=:][^\s;,&]+',
        'password=[REDACTED]',
        sanitized,
        flags=re.IGNORECASE
    )

    # Remove email addresses
    sanitized = re.sub(
        r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
        '[REDACTED_EMAIL]',
        sanitized
    )

    # Remove IP addresses
    sanitized = re.sub(
        r'\b(?:\d{1,3}\.){3}\d{1,3}\b',
        '[REDACTED_IP]',
        sanitized
    )

    # Remove UUIDs
    sanitized = re.sub(
        r'\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b',
        '[REDACTED_UUID]',
        sanitized
    )

    # Truncate to max_length
    if len(sanitized) > max_length:
        sanitized = sanitized[:max_length] + '...'

    return sanitized
