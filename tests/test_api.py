"""API tests: what a caller of this service receives."""

from collections.abc import Callable
from typing import Any
from unittest.mock import MagicMock

import pytest
import requests
from flask.testing import FlaskClient

FakeGitHub = Callable[..., MagicMock]


def test_returns_gists_for_octocat(
    client: FlaskClient, fake_github: FakeGitHub, octocat_gist: dict[str, Any]
) -> None:
    fake_github(200, [octocat_gist])

    response = client.get("/octocat")

    expected = {**octocat_gist, "files": ["about.md", "hello.rb"]}
    del expected["node_id"]
    assert response.status_code == 200
    assert response.get_json() == [expected]


def test_user_without_gists_returns_empty_list(
    client: FlaskClient, fake_github: FakeGitHub
) -> None:
    fake_github(200, [])

    response = client.get("/octocat")

    assert response.status_code == 200
    assert response.get_json() == []


def test_unknown_user_returns_404(client: FlaskClient, fake_github: FakeGitHub) -> None:
    fake_github(404)

    response = client.get("/no-such-user")

    assert response.status_code == 404
    assert response.get_json() == {"error": "GitHub returned 404 Not Found for user 'no-such-user'"}


@pytest.mark.parametrize(
    "github_status, headers", [(429, {}), (403, {"X-RateLimit-Remaining": "0"})]
)
def test_rate_limit_returns_429(
    client: FlaskClient, fake_github: FakeGitHub, github_status: int, headers: dict[str, str]
) -> None:
    fake_github(github_status, headers=headers)

    response = client.get("/octocat")

    assert response.status_code == 429


@pytest.mark.parametrize("github_status", [401, 503])
def test_other_github_errors_keep_their_status(
    client: FlaskClient, fake_github: FakeGitHub, github_status: int
) -> None:
    fake_github(github_status)

    response = client.get("/octocat")

    assert response.status_code == github_status
    assert "error" in response.get_json()


@pytest.mark.parametrize(
    "failure, api_status", [(requests.ConnectionError, 502), (requests.Timeout, 504)]
)
def test_unreachable_github_returns_gateway_error(
    client: FlaskClient, fake_github: FakeGitHub, failure: type[Exception], api_status: int
) -> None:
    fake_github().side_effect = failure

    response = client.get("/octocat")

    assert response.status_code == api_status


@pytest.mark.parametrize("path", ["/bad_name", "/%2E%2E"])
def test_unsafe_username_returns_400_without_calling_github(
    client: FlaskClient, fake_github: FakeGitHub, path: str
) -> None:
    github = fake_github()

    response = client.get(path)

    assert response.status_code == 400
    github.assert_not_called()


def test_unknown_path_returns_404(client: FlaskClient) -> None:
    response = client.get("/octocat/extra")

    assert response.status_code == 404
    assert "error" in response.get_json()


def test_wrong_method_returns_405(client: FlaskClient) -> None:
    response = client.post("/octocat")

    assert response.status_code == 405
    assert "error" in response.get_json()


def test_health_returns_ok(client: FlaskClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}
