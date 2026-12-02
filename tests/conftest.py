"""Shared pytest fixtures. GitHub is faked, so the tests need no network.

Reference: https://flask.palletsprojects.com/en/stable/testing/
"""

from collections.abc import Callable
from http import HTTPStatus
from typing import Any
from unittest.mock import MagicMock

import pytest
import requests
from flask.testing import FlaskClient

from gist_api.app import create_app


@pytest.fixture
def config() -> dict[str, Any]:
    """Return fixed test settings, independent of environment variables."""
    return {
        "github_api_url": "https://api.github.test",
        "github_token": "",
        "request_timeout": 1.0,
        "max_retries": 3,
        "retry_delay": 0,
        "per_page": 100,
    }


@pytest.fixture
def client(config: dict[str, Any]) -> FlaskClient:
    """Return a test client that calls the API without starting a server."""
    return create_app(config).test_client()


@pytest.fixture
def octocat_gist() -> dict[str, Any]:
    """Return one sample gist in GitHub's format, with a field the API drops."""
    return {
        "id": "abc123",
        "description": "Hello world",
        "html_url": "https://gist.github.com/octocat/abc123",
        "public": True,
        "created_at": "2020-01-01T00:00:00Z",
        "updated_at": "2020-01-02T00:00:00Z",
        "comments": 2,
        "files": {"hello.rb": {}, "about.md": {}},
        "node_id": "not-exposed",
    }


@pytest.fixture
def make_response() -> Callable[..., requests.Response]:
    """Return a function that builds a GitHub reply with a status, headers and JSON body."""

    def build(
        status: int = 200, payload: Any = None, headers: dict[str, str] | None = None
    ) -> requests.Response:
        response = requests.Response()
        response.status_code = status
        response.reason = HTTPStatus(status).phrase  # The reason text GitHub sends.
        response.headers.update(headers or {})
        response.json = MagicMock(return_value=payload or [])
        return response

    return build


@pytest.fixture
def fake_github(
    monkeypatch: pytest.MonkeyPatch, make_response: Callable[..., requests.Response]
) -> Callable[..., MagicMock]:
    """Return a function that sets GitHub's reply and records the request made."""

    def set_reply(
        status: int = 200, payload: Any = None, headers: dict[str, str] | None = None
    ) -> MagicMock:
        fake_get = MagicMock(return_value=make_response(status, payload, headers))
        monkeypatch.setattr("gist_api.github.requests.get", fake_get)
        return fake_get

    return set_reply
