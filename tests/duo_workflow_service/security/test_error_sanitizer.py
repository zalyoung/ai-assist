"""Tests for error sanitizer functions."""

import pytest

from duo_workflow_service.security.error_sanitizer import sanitize_error_message


class TestErrorSanitizer:
    """Test suite for error message sanitization functionality."""

    def test_api_key_glpat_redaction(self):
        """Test GitLab personal access token (glpat-) redaction."""
        error_msg = "Authentication failed with token glpat-abc123xyz456"
        result = sanitize_error_message(error_msg)
        assert "glpat-abc123xyz456" not in result
        assert "[REDACTED_TOKEN]" in result
        assert "Authentication failed with token" in result

    def test_api_key_sk_redaction(self):
        """Test OpenAI-style API key (sk-) redaction."""
        error_msg = "API call failed: Invalid key sk-proj1234567890abcdef"
        result = sanitize_error_message(error_msg)
        assert "sk-proj1234567890abcdef" not in result
        assert "[REDACTED_API_KEY]" in result
        assert "API call failed: Invalid key" in result

    def test_bearer_token_redaction(self):
        """Test Bearer token redaction."""
        error_msg = "Authorization failed: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"
        result = sanitize_error_message(error_msg)
        assert "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9" not in result
        assert "Bearer [REDACTED_TOKEN]" in result
        assert "Authorization failed:" in result

    def test_file_path_home_redaction(self):
        """Test /home/ file path redaction."""
        error_msg = "File not found: /home/user/documents/secret.txt"
        result = sanitize_error_message(error_msg)
        assert "/home/user/documents/secret.txt" not in result
        assert "[REDACTED_PATH]" in result
        assert "File not found:" in result

    def test_file_path_users_redaction(self):
        """Test /Users/ file path redaction."""
        error_msg = "Cannot access /Users/john/Desktop/config.yaml"
        result = sanitize_error_message(error_msg)
        assert "/Users/john/Desktop/config.yaml" not in result
        assert "[REDACTED_PATH]" in result
        assert "Cannot access" in result

    def test_connection_string_password_redaction(self):
        """Test connection string password redaction."""
        test_cases = [
            "Database error: postgresql://user:secret123@localhost/db",
            "Connection failed with password=mySecretPass123",
            "Auth error: password:admin123",
        ]
        for error_msg in test_cases:
            result = sanitize_error_message(error_msg)
            assert "secret123" not in result
            assert "mySecretPass123" not in result
            assert "admin123" not in result
            assert "password=[REDACTED]" in result or "password:[REDACTED]" in result

    def test_email_address_redaction(self):
        """Test email address redaction."""
        error_msg = "User not found: john.doe@example.com"
        result = sanitize_error_message(error_msg)
        assert "john.doe@example.com" not in result
        assert "[REDACTED_EMAIL]" in result
        assert "User not found:" in result

    def test_ip_address_redaction(self):
        """Test IP address redaction."""
        error_msg = "Connection timeout to 192.168.1.100:8080"
        result = sanitize_error_message(error_msg)
        assert "192.168.1.100" not in result
        assert "[REDACTED_IP]" in result
        assert "Connection timeout to" in result

    def test_uuid_redaction(self):
        """Test UUID redaction."""
        error_msg = "Resource not found: 550e8400-e29b-41d4-a716-446655440000"
        result = sanitize_error_message(error_msg)
        assert "550e8400-e29b-41d4-a716-446655440000" not in result
        assert "[REDACTED_UUID]" in result
        assert "Resource not found:" in result

    def test_truncation_default_length(self):
        """Test message truncation to default 200 characters."""
        long_error = "Error: " + "x" * 300
        result = sanitize_error_message(long_error)
        assert len(result) <= 203  # 200 + "..."
        assert result.endswith("...")

    def test_truncation_custom_length(self):
        """Test message truncation to custom length."""
        long_error = "Error: " + "x" * 200
        result = sanitize_error_message(long_error, max_length=50)
        assert len(result) <= 53  # 50 + "..."
        assert result.endswith("...")

    def test_no_truncation_for_short_messages(self):
        """Test that short messages are not truncated."""
        short_error = "Simple error message"
        result = sanitize_error_message(short_error)
        assert result == short_error
        assert not result.endswith("...")

    def test_empty_string(self):
        """Test handling of empty string."""
        result = sanitize_error_message("")
        assert result == ""

    def test_none_input(self):
        """Test handling of None input."""
        result = sanitize_error_message(None)
        assert result is None

    def test_multiple_sensitive_patterns(self):
        """Test redaction of multiple sensitive patterns in one message."""
        error_msg = (
            "Failed to connect to 10.0.0.1 using glpat-xyz123 "
            "for user admin@company.com at /home/admin/config"
        )
        result = sanitize_error_message(error_msg)
        assert "10.0.0.1" not in result
        assert "glpat-xyz123" not in result
        assert "admin@company.com" not in result
        assert "/home/admin/config" not in result
        assert "[REDACTED_IP]" in result
        assert "[REDACTED_TOKEN]" in result
        assert "[REDACTED_EMAIL]" in result
        assert "[REDACTED_PATH]" in result

    def test_case_insensitive_password_redaction(self):
        """Test case-insensitive password redaction."""
        test_cases = [
            "Error: PASSWORD=secret123",
            "Error: Password=secret456",
            "Error: password=secret789",
        ]
        for error_msg in test_cases:
            result = sanitize_error_message(error_msg)
            assert "secret" not in result
            assert "password=[REDACTED]" in result.lower()

    def test_preserves_error_structure(self):
        """Test that sanitization preserves overall error structure."""
        error_msg = "ValidationError: Field 'email' failed validation for user@test.com"
        result = sanitize_error_message(error_msg)
        assert "ValidationError:" in result
        assert "Field 'email' failed validation" in result
        assert "user@test.com" not in result
        assert "[REDACTED_EMAIL]" in result

    def test_multiple_tokens_same_type(self):
        """Test redaction of multiple tokens of the same type."""
        error_msg = "Tokens glpat-abc123 and glpat-xyz789 are invalid"
        result = sanitize_error_message(error_msg)
        assert "glpat-abc123" not in result
        assert "glpat-xyz789" not in result
        assert result.count("[REDACTED_TOKEN]") == 2

    def test_real_world_type_error(self):
        """Test with realistic TypeError message."""
        error_msg = (
            "TypeError: __init__() got an unexpected keyword argument 'api_key' "
            "with value 'sk-1234567890abcdef'"
        )
        result = sanitize_error_message(error_msg)
        assert "sk-1234567890abcdef" not in result
        assert "[REDACTED_API_KEY]" in result
        assert "TypeError:" in result
        assert "unexpected keyword argument" in result

    def test_real_world_validation_error(self):
        """Test with realistic ValidationError message."""
        error_msg = (
            "ValidationError: 1 validation error for Tool\n"
            "config -> database_url\n"
            "  Invalid URL: postgresql://user:pass123@db.example.com:5432/mydb"
        )
        result = sanitize_error_message(error_msg)
        assert "pass123" not in result
        assert "password=[REDACTED]" in result.lower()
        assert "ValidationError:" in result

    def test_real_world_execution_error(self):
        """Test with realistic execution error message."""
        error_msg = (
            "ConnectionError: Failed to connect to API at 203.0.113.42. "
            "Check credentials for admin@example.org"
        )
        result = sanitize_error_message(error_msg)
        assert "203.0.113.42" not in result
        assert "admin@example.org" not in result
        assert "[REDACTED_IP]" in result
        assert "[REDACTED_EMAIL]" in result
        assert "ConnectionError:" in result

    def test_mixed_paths_and_tokens(self):
        """Test with mixed file paths and tokens."""
        error_msg = (
            "Failed to load config from /Users/dev/app/secrets.yml "
            "using token glpat-secrettoken123"
        )
        result = sanitize_error_message(error_msg)
        assert "/Users/dev/app/secrets.yml" not in result
        assert "glpat-secrettoken123" not in result
        assert "[REDACTED_PATH]" in result
        assert "[REDACTED_TOKEN]" in result

    def test_truncation_after_sanitization(self):
        """Test that truncation happens after sanitization."""
        # Create a message that becomes shorter after sanitization
        long_path = "/home/user/" + "x" * 100 + "/file.txt"
        error_msg = f"Error accessing {long_path}"
        result = sanitize_error_message(error_msg, max_length=50)
        assert long_path not in result
        assert "[REDACTED_PATH]" in result
        assert len(result) <= 53  # 50 + "..."

    def test_whitespace_preservation(self):
        """Test that whitespace is generally preserved."""
        error_msg = "Error:\n  Line 1\n  Line 2 with email@test.com"
        result = sanitize_error_message(error_msg)
        assert "Error:\n  Line 1\n  Line 2 with" in result
        assert "email@test.com" not in result

    def test_special_characters_preserved(self):
        """Test that special characters are preserved."""
        error_msg = "Error: Invalid input! @#$%^&*() - check user@test.com"
        result = sanitize_error_message(error_msg)
        assert "@#$%^&*()" in result
        assert "user@test.com" not in result
        assert "[REDACTED_EMAIL]" in result

    def test_no_false_positives(self):
        """Test that normal text is not incorrectly redacted."""
        error_msg = "Error: The user skipped the validation step"
        result = sanitize_error_message(error_msg)
        # "sk" in "skipped" should not trigger sk- API key redaction
        assert result == error_msg

    def test_edge_case_very_long_token(self):
        """Test handling of very long tokens."""
        long_token = "glpat-" + "a" * 500
        error_msg = f"Token {long_token} is invalid"
        result = sanitize_error_message(error_msg, max_length=100)
        assert long_token not in result
        assert "[REDACTED_TOKEN]" in result
        assert len(result) <= 103  # 100 + "..."

    def test_consecutive_sensitive_data(self):
        """Test handling of consecutive sensitive data."""
        error_msg = "user@test.com192.168.1.1glpat-abc123"
        result = sanitize_error_message(error_msg)
        assert "user@test.com" not in result
        assert "192.168.1.1" not in result
        assert "glpat-abc123" not in result
        assert "[REDACTED_EMAIL]" in result
        assert "[REDACTED_IP]" in result
        assert "[REDACTED_TOKEN]" in result
