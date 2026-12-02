"""Tests for the request sent to GitHub and the handling of its reply."""

import logging
from collections.abc import Callable
from typing import Any
from unittest.mock import MagicMock

import pytest
import requests

from gist_api.github import fetch_gists

FakeGitHub = Callable[..., MagicMock]
MakeResponse = Callable[..., requests.Response]


def test_requests_user_gists_with_page_size_and_timeout(
    config: dict[str, Any], fake_github: FakeGitHub
) -> None:
    github = fake_github()

    fetch_gists(config, "octocat")

    assert github.call_args.args == ("https://api.github.test/users/octocat/gists",)
    assert github.call_args.kwargs["params"] == {"per_page": 100}
    assert github.call_args.kwargs["timeout"] == 1.0


@pytest.mark.parametrize("username", ["..", ".", "bad_name", "user?page=2", ""])
def test_rejects_invalid_username_without_calling_github(
    config: dict[str, Any], fake_github: FakeGitHub, username: str
) -> None:
    github = fake_github()

    body, status = fetch_gists(config, username)

    assert status == 400
    assert body == {"error": "Invalid GitHub username"}
    github.assert_not_called()


def test_sends_no_authorization_header_without_token(
    config: dict[str, Any], fake_github: FakeGitHub
) -> None:
    github = fake_github()

    fetch_gists(config, "octocat")

    assert github.call_args.kwargs["headers"] == {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def test_sends_token_when_configured(config: dict[str, Any], fake_github: FakeGitHub) -> None:
    github = fake_github()
    config["github_token"] = "test-token"

    fetch_gists(config, "octocat")

    assert github.call_args.kwargs["headers"]["Authorization"] == "Bearer test-token"


def test_fills_missing_gist_fields(config: dict[str, Any], fake_github: FakeGitHub) -> None:
    fake_github(200, [{"id": "abc123"}])

    gists, status = fetch_gists(config, "octocat")

    assert status == 200
    assert gists[0]["id"] == "abc123"
    assert gists[0]["description"] is None
    assert gists[0]["files"] == []


@pytest.mark.parametrize(
    "github_status, message",
    [
        (404, "GitHub returned 404 Not Found for user 'octocat'"),
        (401, "GitHub returned 401 Unauthorized for user 'octocat'"),
        (429, "GitHub rate limit reached, try again later"),
        (500, "GitHub returned 500 Internal Server Error for user 'octocat', try again later"),
        (503, "GitHub returned 503 Service Unavailable for user 'octocat', try again later"),
    ],
)
def test_failure_returns_github_status_and_message(
    config: dict[str, Any], fake_github: FakeGitHub, github_status: int, message: str
) -> None:
    fake_github(github_status)

    body, status = fetch_gists(config, "octocat")

    assert status == github_status
    assert body == {"error": message}


def test_rate_limit_is_detected_from_headers(
    config: dict[str, Any], fake_github: FakeGitHub
) -> None:
    fake_github(403, headers={"X-RateLimit-Remaining": "0"})

    body, status = fetch_gists(config, "octocat")

    assert status == 429
    assert body == {"error": "GitHub rate limit reached, try again later"}


def test_does_not_log_token_on_failure(
    config: dict[str, Any], fake_github: FakeGitHub, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.ERROR)
    fake_github(401)
    config["github_token"] = "test-token"

    body, _ = fetch_gists(config, "octocat")

    assert "GitHub request failed" in caplog.text
    assert "test-token" not in caplog.text
    assert "test-token" not in str(body)


def test_retries_until_github_recovers(
    config: dict[str, Any],
    fake_github: FakeGitHub,
    make_response: MakeResponse,
    octocat_gist: dict[str, Any],
) -> None:
    github = fake_github()
    github.side_effect = [
        requests.ConnectionError(),
        make_response(500),
        make_response(200, [octocat_gist]),
    ]

    gists, status = fetch_gists(config, "octocat")

    assert status == 200
    assert len(gists) == 1
    assert github.call_count == 3


@pytest.mark.parametrize(
    "failure, api_status, message",
    [
        (requests.ConnectionError, 502, "GitHub could not be reached, try again later"),
        (requests.Timeout, 504, "GitHub did not respond in time, try again later"),
    ],
)
def test_gives_up_after_three_retries_on_network_failure(
    config: dict[str, Any],
    fake_github: FakeGitHub,
    failure: type[Exception],
    api_status: int,
    message: str,
) -> None:
    github = fake_github()
    github.side_effect = failure

    body, status = fetch_gists(config, "octocat")

    assert status == api_status
    assert body == {"error": message}
    assert github.call_count == 4


@pytest.mark.parametrize("github_status", [401, 403, 404, 429])
def test_does_not_retry_client_errors(
    config: dict[str, Any], fake_github: FakeGitHub, github_status: int
) -> None:
    github = fake_github(github_status)

    fetch_gists(config, "octocat")

    assert github.call_count == 1


def test_waits_between_retries(
    config: dict[str, Any], fake_github: FakeGitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    waits: list[float] = []
    monkeypatch.setattr("gist_api.github.time.sleep", waits.append)
    config["retry_delay"] = 2.0
    github = fake_github(500)

    fetch_gists(config, "octocat")

    assert waits == [2.0, 2.0, 2.0]
    assert github.call_count == 4
