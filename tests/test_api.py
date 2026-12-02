"""Mock tests for the API routes."""

import copy
from unittest.mock import MagicMock, patch

import pytest
import requests
from flask.testing import FlaskClient

from gist_api.app import create_app
from tests.mock_data import (
    EXPECTED_GIST,
    MOCK_CONFIG,
    MOCK_GIST,
    MOCK_UNKNOWN_USER,
    MOCK_USER,
    RATE_LIMIT_HEADERS,
)


class TestGistsApi:
    """Mock tests for GET /<user> and GET /health."""

    @pytest.fixture
    def client(self) -> FlaskClient:
        """Mock client: calls the API without starting a server."""
        return create_app(copy.deepcopy(MOCK_CONFIG)).test_client()

    @patch("gist_api.github.requests.get")
    def test_valid_user_without_gists(self, mock_get: MagicMock, client: FlaskClient) -> None:
        """Mock a valid user who has no gists."""
        # Expected values
        expected_status = 200
        expected_body = []

        # Mock
        mock_get.return_value = MagicMock(status_code=expected_status, json=lambda: [])

        # Call the API
        response = client.get(f"/{MOCK_USER}")

        # Validation
        assert response.status_code == expected_status
        assert response.get_json() == expected_body
        mock_get.assert_called_once()

    @patch("gist_api.github.requests.get")
    def test_valid_user_with_gists(self, mock_get: MagicMock, client: FlaskClient) -> None:
        """Mock a valid user who has gists."""
        # Expected values
        expected_status = 200
        expected_body = [EXPECTED_GIST]

        # Mock
        mock_get.return_value = MagicMock(status_code=expected_status, json=lambda: [MOCK_GIST])

        # Call the API
        response = client.get(f"/{MOCK_USER}")

        # Validation
        assert response.status_code == expected_status
        assert response.get_json() == expected_body
        mock_get.assert_called_once()

    @patch("gist_api.github.requests.get")
    def test_user_not_found(self, mock_get: MagicMock, client: FlaskClient) -> None:
        """Mock a user who does not exist."""
        # Expected values
        expected_status = 404
        expected_reason = "Not Found"
        expected_error = (
            f"GitHub returned {expected_status} {expected_reason} for user '{MOCK_UNKNOWN_USER}'"
        )

        # Mock
        mock_get.return_value = MagicMock(
            status_code=expected_status, reason=expected_reason, headers={}
        )

        # Call the API
        response = client.get(f"/{MOCK_UNKNOWN_USER}")

        # Validation
        assert response.status_code == expected_status
        assert response.get_json() == {"error": expected_error}
        mock_get.assert_called_once()  # Not retried.

    @patch("gist_api.github.requests.get")
    def test_retry_success(self, mock_get: MagicMock, client: FlaskClient) -> None:
        """Mock two failures, then success."""
        # Expected values
        expected_status = 200
        expected_calls = 3

        # Mock
        mock_get.side_effect = [
            requests.ConnectionError(),
            MagicMock(status_code=500),
            MagicMock(status_code=expected_status, json=lambda: []),
        ]

        # Call the API
        response = client.get(f"/{MOCK_USER}")

        # Validation
        assert response.status_code == expected_status
        assert mock_get.call_count == expected_calls

    @patch("gist_api.github.requests.get")
    def test_timeout_error(self, mock_get: MagicMock, client: FlaskClient) -> None:
        """Mock a timeout on every attempt."""
        # Expected values
        expected_status = 504
        expected_error = "GitHub did not respond in time, try again later"
        expected_calls = MOCK_CONFIG["max_retries"] + 1  # First call plus the retries.

        # Mock
        mock_get.side_effect = requests.Timeout()

        # Call the API
        response = client.get(f"/{MOCK_USER}")

        # Validation
        assert response.status_code == expected_status
        assert response.get_json() == {"error": expected_error}
        assert mock_get.call_count == expected_calls

    @patch("gist_api.github.requests.get")
    def test_connection_error(self, mock_get: MagicMock, client: FlaskClient) -> None:
        """Mock a connection error on every attempt."""
        # Expected values
        expected_status = 502
        expected_error = "GitHub could not be reached, try again later"
        expected_calls = MOCK_CONFIG["max_retries"] + 1

        # Mock
        mock_get.side_effect = requests.ConnectionError()

        # Call the API
        response = client.get(f"/{MOCK_USER}")

        # Validation
        assert response.status_code == expected_status
        assert response.get_json() == {"error": expected_error}
        assert mock_get.call_count == expected_calls

    @pytest.mark.parametrize(
        "expected_status, expected_reason",
        [
            (500, "Internal Server Error"),
            (502, "Bad Gateway"),
            (503, "Service Unavailable"),
            (504, "Gateway Timeout"),
        ],
    )
    @patch("gist_api.github.requests.get")
    def test_5xx_server_errors(
        self,
        mock_get: MagicMock,
        client: FlaskClient,
        expected_status: int,
        expected_reason: str,
    ) -> None:
        """Mock a GitHub 5xx reply on every attempt."""
        # Expected values
        expected_error = (
            f"GitHub returned {expected_status} {expected_reason} "
            f"for user '{MOCK_USER}', try again later"
        )
        expected_calls = MOCK_CONFIG["max_retries"] + 1

        # Mock
        mock_get.return_value = MagicMock(
            status_code=expected_status, reason=expected_reason, headers={}
        )

        # Call the API
        response = client.get(f"/{MOCK_USER}")

        # Validation
        assert response.status_code == expected_status
        assert response.get_json() == {"error": expected_error}
        assert mock_get.call_count == expected_calls

    @patch("gist_api.github.requests.get")
    def test_unexpected_exception(self, mock_get: MagicMock, client: FlaskClient) -> None:
        """Mock an exception the code does not handle: the API still replies with JSON."""
        # Expected values
        expected_status = 500

        # Mock
        mock_get.side_effect = requests.TooManyRedirects()

        # Call the API
        response = client.get(f"/{MOCK_USER}")

        # Validation
        assert response.status_code == expected_status
        assert "error" in response.get_json()
        mock_get.assert_called_once()

    @pytest.mark.parametrize("github_status, headers", [(429, {}), (403, RATE_LIMIT_HEADERS)])
    @patch("gist_api.github.requests.get")
    def test_rate_limit_is_not_retried(
        self, mock_get: MagicMock, client: FlaskClient, github_status: int, headers: dict
    ) -> None:
        """Mock both ways GitHub reports a rate limit."""
        # Expected values
        expected_status = 429
        expected_error = "GitHub rate limit reached, try again later"

        # Mock
        mock_get.return_value = MagicMock(status_code=github_status, headers=headers)

        # Call the API
        response = client.get(f"/{MOCK_USER}")

        # Validation
        assert response.status_code == expected_status
        assert response.get_json() == {"error": expected_error}
        mock_get.assert_called_once()

    @patch("gist_api.github.requests.get")
    def test_unsafe_username(self, mock_get: MagicMock, client: FlaskClient) -> None:
        """Mock an unsafe username: GitHub must not be called."""
        # Expected values
        expected_status = 400
        expected_error = "Invalid GitHub username"

        # Call the API
        response = client.get("/%2E%2E")

        # Validation
        assert response.status_code == expected_status
        assert response.get_json() == {"error": expected_error}
        mock_get.assert_not_called()

    def test_unknown_path(self, client: FlaskClient) -> None:
        """Mock an unknown path."""
        # Expected values
        expected_status = 404

        # Call the API
        response = client.get(f"/{MOCK_USER}/extra")

        # Validation
        assert response.status_code == expected_status
        assert "error" in response.get_json()

    def test_wrong_method(self, client: FlaskClient) -> None:
        """Mock a method the API does not allow."""
        # Expected values
        expected_status = 405

        # Call the API
        response = client.post(f"/{MOCK_USER}")

        # Validation
        assert response.status_code == expected_status
        assert "error" in response.get_json()

    def test_health(self, client: FlaskClient) -> None:
        """Mock the health check."""
        # Expected values
        expected_status = 200
        expected_body = {"status": "ok"}

        # Call the API
        response = client.get("/health")

        # Validation
        assert response.status_code == expected_status
        assert response.get_json() == expected_body
