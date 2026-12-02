"""API tests covering each route and error response."""

import logging
from collections.abc import Callable
from typing import Any
from unittest.mock import MagicMock

import pytest
import requests
from flask.testing import FlaskClient

FakeGitHub = Callable[..., MagicMock]


def test_returns_octocat_gists(
    client: FlaskClient, fake_github: FakeGitHub, octocat_gist: dict[str, Any]
) -> None:
    fake_github(200, [octocat_gist])

    response = client.get("/octocat")

    expected = {**octocat_gist, "files": ["about.md", "hello.rb"]}
    del expected["node_id"]
    assert response.status_code == 200
    assert response.get_json() == [expected]


def test_returns_empty_list_for_user_without_gists(
    client: FlaskClient, fake_github: FakeGitHub, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    fake_github(200, [])

    response = client.get("/octocat")

    assert response.status_code == 200
    assert response.get_json() == []
    assert "no public gists" in caplog.text


def test_unknown_user_returns_404(client: FlaskClient, fake_github: FakeGitHub) -> None:
    fake_github(404)

    response = client.get("/no-such-user")

    assert response.status_code == 404
    assert response.get_json() == {"error": "GitHub returned 404 Not Found for user 'no-such-user'"}


@pytest.mark.parametrize(
    "github_status, headers", [(429, {}), (403, {"X-RateLimit-Remaining": "0"})]
)
def test_rate_limit_returns_429(
    client: FlaskClient,
    fake_github: FakeGitHub,
    github_status: int,
    headers: dict[str, str],
) -> None:
    fake_github(github_status, headers=headers)

    response = client.get("/octocat")

    assert response.status_code == 429
    assert response.get_json() == {"error": "GitHub rate limit reached, try again later"}


@pytest.mark.parametrize("github_status", [401, 403, 422])
def test_other_client_errors_keep_github_status(
    client: FlaskClient, fake_github: FakeGitHub, github_status: int
) -> None:
    fake_github(github_status)

    response = client.get("/octocat")

    assert response.status_code == github_status


@pytest.mark.parametrize("github_status", [500, 503])
def test_github_server_error_keeps_github_status(
    client: FlaskClient, fake_github: FakeGitHub, github_status: int
) -> None:
    fake_github(github_status)

    response = client.get("/octocat")

    assert response.status_code == github_status
    assert response.get_json()["error"].endswith("try again later")


@pytest.mark.parametrize(
    "failure, api_status", [(requests.ConnectionError, 502), (requests.Timeout, 504)]
)
def test_github_unreachable_returns_error(
    client: FlaskClient, fake_github: FakeGitHub, failure: type[Exception], api_status: int
) -> None:
    fake_github().side_effect = failure

    response = client.get("/octocat")

    assert response.status_code == api_status


@pytest.mark.parametrize("path", ["/bad_name", "/..", "/%2E%2E", "/user%3Fpage=2"])
def test_invalid_username_returns_400_without_calling_github(
    client: FlaskClient, fake_github: FakeGitHub, path: str
) -> None:
    github = fake_github()

    response = client.get(path)

    assert response.status_code == 400
    github.assert_not_called()


@pytest.mark.parametrize("path", ["/", "/octocat/", "/octocat/extra"])
def test_unknown_path_returns_404(client: FlaskClient, path: str) -> None:
    response = client.get(path)

    assert response.status_code == 404
    assert "error" in response.get_json()


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE"])
def test_wrong_method_returns_405(client: FlaskClient, method: str) -> None:
    response = client.open("/octocat", method=method)

    assert response.status_code == 405
    assert "error" in response.get_json()


def test_health_returns_ok_without_calling_github(
    client: FlaskClient, fake_github: FakeGitHub
) -> None:
    github = fake_github()

    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}
    github.assert_not_called()
