"""Mock tests for the GitHub client."""

import copy
import logging
from unittest.mock import MagicMock, patch

import pytest
import requests

from gist_api.github import fetch_gists
from tests.mock_data import (
    EXPECTED_GIST,
    MOCK_CONFIG,
    MOCK_GIST,
    MOCK_TOKEN,
    MOCK_UNKNOWN_USER,
    MOCK_USER,
    RATE_LIMIT_HEADERS,
)


class TestFetchGists:
    """Mock tests for fetch_gists."""

    @pytest.fixture
    def mock_config(self) -> dict:
        """Mock config: a fresh copy for each test."""
        return copy.deepcopy(MOCK_CONFIG)

    @patch("gist_api.github.requests.get")
    def test_valid_user_without_gists(self, mock_get: MagicMock, mock_config: dict) -> None:
        """Mock a valid user who has no gists."""
        # Expected values
        expected_status = 200
        expected_gists = []

        # Mock
        mock_get.return_value = MagicMock(status_code=expected_status, json=lambda: [])

        # Call the method
        gists, status = fetch_gists(mock_config, MOCK_USER)

        # Validation
        assert status == expected_status
        assert gists == expected_gists
        mock_get.assert_called_once()

    @patch("gist_api.github.requests.get")
    def test_valid_user_with_gists(self, mock_get: MagicMock, mock_config: dict) -> None:
        """Mock a valid user who has gists."""
        # Expected values
        expected_status = 200
        expected_gists = [EXPECTED_GIST]

        # Mock
        mock_get.return_value = MagicMock(status_code=expected_status, json=lambda: [MOCK_GIST])

        # Call the method
        gists, status = fetch_gists(mock_config, MOCK_USER)

        # Validation
        assert status == expected_status
        assert gists == expected_gists
        mock_get.assert_called_once()

    @patch("gist_api.github.requests.get")
    def test_user_not_found(self, mock_get: MagicMock, mock_config: dict) -> None:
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

        # Call the method
        body, status = fetch_gists(mock_config, MOCK_UNKNOWN_USER)

        # Validation
        assert status == expected_status
        assert body == {"error": expected_error}
        mock_get.assert_called_once() 

    @patch("gist_api.github.requests.get")
    def test_retry_success(self, mock_get: MagicMock, mock_config: dict) -> None:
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

        # Call the method
        _, status = fetch_gists(mock_config, MOCK_USER)

        # Validation
        assert status == expected_status
        assert mock_get.call_count == expected_calls

    @patch("gist_api.github.requests.get")
    def test_timeout_error(self, mock_get: MagicMock, mock_config: dict) -> None:
        """Mock a timeout on every attempt."""
        # Expected values
        expected_status = 504
        expected_error = "GitHub did not respond in time, try again later"
        expected_calls = mock_config["max_retries"] + 1  # First call plus the retries.

        # Mock
        mock_get.side_effect = requests.Timeout()

        # Call the method
        body, status = fetch_gists(mock_config, MOCK_USER)

        # Validation
        assert status == expected_status
        assert body == {"error": expected_error}
        assert mock_get.call_count == expected_calls

    @patch("gist_api.github.requests.get")
    def test_connection_error(self, mock_get: MagicMock, mock_config: dict) -> None:
        """Mock a connection error on every attempt."""
        # Expected values
        expected_status = 502
        expected_error = "GitHub could not be reached, try again later"
        expected_calls = mock_config["max_retries"] + 1

        # Mock
        mock_get.side_effect = requests.ConnectionError()

        # Call the method
        body, status = fetch_gists(mock_config, MOCK_USER)

        # Validation
        assert status == expected_status
        assert body == {"error": expected_error}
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
        mock_config: dict,
        expected_status: int,
        expected_reason: str,
    ) -> None:
        """Mock a GitHub 5xx reply on every attempt."""
        # Expected values
        expected_error = (
            f"GitHub returned {expected_status} {expected_reason} "
            f"for user '{MOCK_USER}', try again later"
        )
        expected_calls = mock_config["max_retries"] + 1

        # Mock
        mock_get.return_value = MagicMock(
            status_code=expected_status, reason=expected_reason, headers={}
        )

        # Call the method
        body, status = fetch_gists(mock_config, MOCK_USER)

        # Validation
        assert status == expected_status
        assert body == {"error": expected_error}
        assert mock_get.call_count == expected_calls

    @patch("gist_api.github.requests.get")
    def test_unexpected_exception(self, mock_get: MagicMock, mock_config: dict) -> None:
        """Mock an exception the code does not handle."""
        # Expected values
        expected_exception = requests.TooManyRedirects
        expected_message = "Exceeded 30 redirects"

        # Mock
        mock_get.side_effect = expected_exception(expected_message)

        # Call the method
        with pytest.raises(expected_exception) as error:
            fetch_gists(mock_config, MOCK_USER)

        # Validation
        assert str(error.value) == expected_message
        mock_get.assert_called_once()


    @patch("gist_api.github.requests.get")
    def test_token_is_sent_but_not_logged(
        self, mock_get: MagicMock, mock_config: dict, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Mock a rejected token."""
        # Expected values
        expected_header = f"Bearer {MOCK_TOKEN}"

        # Mock
        caplog.set_level(logging.ERROR)
        mock_config["github_token"] = MOCK_TOKEN
        mock_get.return_value = MagicMock(status_code=401)

        # Call the method
        fetch_gists(mock_config, MOCK_USER)

        # Validation
        assert mock_get.call_args.kwargs["headers"]["Authorization"] == expected_header
        assert MOCK_TOKEN not in caplog.text

    @pytest.mark.parametrize("github_status, headers", [(429, {}), (403, RATE_LIMIT_HEADERS)])
    @patch("gist_api.github.requests.get")
    def test_rate_limit_is_not_retried(
        self, mock_get: MagicMock, mock_config: dict, github_status: int, headers: dict
    ) -> None:
        """Mock both ways GitHub reports a rate limit."""
        # Expected values
        expected_status = 429
        expected_error = "GitHub rate limit reached, try again later"

        # Mock
        mock_get.return_value = MagicMock(status_code=github_status, headers=headers)

        # Call the method
        body, status = fetch_gists(mock_config, MOCK_USER)

        # Validation
        assert status == expected_status
        assert body == {"error": expected_error}
        mock_get.assert_called_once()
